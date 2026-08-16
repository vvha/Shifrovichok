import logging
from datetime import datetime, timedelta, UTC
from typing import Dict, Any
from sqlalchemy import select, update, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import *
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from backend.services.database_control.models import Clients, VPNSubscriptions, Notifications
from backend.services.interfaces import IDBManager, SubscriptionPeriod
from backend.utils import GB_toBytes


class DBManager(IDBManager):
    """Менеджер базы данных для работы с клиентами и подписками"""

    def __init__(self, db_url: str):
        self.engine = create_async_engine(db_url, future=True)
        self.SessionLocal = async_sessionmaker(
            bind=self.engine,
            class_=AsyncSession,
            autoflush=False,
            expire_on_commit=False,
        )
        self.logger = logging.getLogger(f"DBManager")
        self.logger.setLevel(logging.INFO)

    async def add_client(self, tg_id: int) -> int:
        async with self.SessionLocal() as session:
            try:
                # Проверяем существование
                stmt = select(Clients).where(Clients.tg_id == tg_id)
                result = await session.execute(stmt)
                existing = result.scalar_one_or_none()

                if existing:
                    return existing.id

                client = Clients(tg_id=tg_id, created_at=datetime.now(UTC))
                session.add(client)
                await session.commit()
                await session.refresh(client)
                return client.id
            except IntegrityError:
                self.logger.error(f"Пользователь с telegram id: {tg_id} уже существует")
                return await self.get_client(tg_id=tg_id)

    async def get_client(self, tg_id: int = None, client_id: int = None) -> int:
        """
        Получить клиента по TG ID или внутреннему ID.

        Args:
            tg_id: Telegram ID пользователя
            client_id: Внутренний ID клиента

        Returns:
            Объект Clients или None если не найден
        """

        if tg_id is None and client_id is None:
            raise ValueError("Укажите либо tg_id, либо client_id")
        tg_id = int(tg_id)
        try:
            async with self.SessionLocal() as session:
                if tg_id:
                    client = await session.execute(
                        select(Clients).where(Clients.tg_id == tg_id)
                    )
                else:
                    client = await session.execute(
                        select(Clients).where(Clients.id == client_id)
                    )
                client = client.scalar_one()
                return client.id

        except Exception as e:
            self.logger.error(f"Ошибка получения клиента: {e}")
            return 0

    async def add_subscription(self, tg_id: int, sub_id: str, email: str, expires_at: datetime = None,
                               plan: SubscriptionPeriod = None, auto_renew: bool = False,
                               total_gb: int = 21474836480) -> int:

        # 1. Валидация входных данных
        if expires_at is None and plan is None:
            error_msg = "Either 'plan' or 'expires_at' must be provided"
            self.logger.error(f"add_subscription failed for tg_id={tg_id}: {error_msg}")
            raise TypeError(error_msg)

        # 2. Вычисление даты истечения
        if plan:
            expires_at_dt = datetime.now(UTC) + timedelta(days=plan.days)
            self.logger.debug(
                f"Calculated expiry from plan '{plan.name}' "
                f"(days={plan.days}) -> {expires_at_dt.isoformat()}"
            )
        else:
            expires_at_dt = expires_at
            self.logger.debug(f"Using provided expiry date: {expires_at_dt.isoformat()}")

        # 3. Основная логика с БД
        try:
            async with self.SessionLocal() as session:
                self.logger.debug(f"Fetching client_id for tg_id={tg_id}")
                client_id = await self.get_client(tg_id=tg_id)

                subscription = VPNSubscriptions(
                    uid=client_id,
                    sub_id=sub_id,
                    email=email,
                    expires_at=expires_at_dt,
                    is_active=True,
                    auto_renew=auto_renew,
                    total_gb=total_gb
                )

                session.add(subscription)
                await session.commit()
                await session.refresh(subscription)

                self.logger.info(
                    f"Subscription created successfully: "
                    f"id={subscription.id}, tg_id={tg_id}, "
                    f"sub_id={sub_id}, email={email}, "
                    f"expires_at={expires_at_dt.isoformat()}, "
                    f"auto_renew={auto_renew}, total_gb={total_gb}"
                )
                return subscription.id

        except IntegrityError as e:
            self.logger.warning(
                f"IntegrityError while creating subscription for tg_id={tg_id}, "
                f"sub_id={sub_id}: {e}. "
                f"User may already have an active subscription."
            )
            return 0

        except Exception as e:
            self.logger.error(
                f"Unexpected error creating subscription for tg_id={tg_id}: {e}",
                exc_info=True
            )
            raise

    async def get_subscription(self, tg_id: int = 0, sub_id="") -> Dict[str, datetime | str | int | bool] | None:
        try:
            async with self.SessionLocal() as session:
                async with session.begin():
                    stmt = (
                        select(VPNSubscriptions)
                        .join(Clients, VPNSubscriptions.uid == Clients.id)
                        .where(
                            or_(
                                Clients.tg_id == tg_id,
                                VPNSubscriptions.sub_id == sub_id
                            )
                        )
                    )
                    sub = (await session.execute(stmt)).scalar_one_or_none()

                    return {
                        "id": sub.id,
                        "user_id": sub.uid,
                        "sub_id": sub.sub_id,
                        "email": sub.email,
                        "issued_at": sub.issued_at,
                        "expires_at": sub.expires_at,
                        "is_active": sub.is_active,
                        "is_expired": sub.is_expired,
                        "updated_at": sub.updated_at,
                        "days_remaining": sub.days_remaining,
                        "auto_renew": sub.auto_renew,
                        "totalGB": sub.total_gb,
                        "extended_gb": sub.extended_gb
                    }
        except Exception as e:
            self.logger.error(f"{str(e)}")
            return {}

    async def renew_subscription(
            self,
            sub_id: str,
            total_gb: int,
            extended_gb: int,
            expires_at: datetime = None,
            plan: SubscriptionPeriod = None,
            auto_renew: bool = False
    ) -> tuple[datetime | None, bool]:
        """
        Продлить подписку пользователя.
        Если подписка уже истекла, новая дата отсчитывается от текущего времени.
        Если подписка активна, новая дата отсчитывается от даты окончания.
        """

        self.logger.info(
            f"Renewing subscription: sub_id={sub_id}, "
            f"total_gb={total_gb}, extended_gb={extended_gb}, "
            f"expires_at={expires_at}, plan={plan}, auto_renew={auto_renew}"
        )

        if expires_at is None and plan is None:
            self.logger.error(
                f"Renewal failed: sub_id={sub_id} - "
                f"neither expires_at nor plan was provided"
            )
            raise TypeError("plan or expiry_date is not defined")

        try:
            async with self.SessionLocal() as session:
                self.logger.debug(
                    f"Searching subscription: sub_id={sub_id}"
                )

                stmt_select = (
                    select(VPNSubscriptions)
                    .where(VPNSubscriptions.sub_id == sub_id)
                )

                subscription = (
                    await session.execute(stmt_select)
                ).scalar_one_or_none()

                if not subscription:
                    self.logger.warning(
                        f"Renewal failed: subscription not found, sub_id={sub_id}"
                    )
                    return None, False

                self.logger.debug(
                    f"Subscription found: sub_id={sub_id}, "
                    f"current_expires_at={subscription.expires_at}, "
                    f"is_expired={subscription.is_expired}, "
                    f"current_total_gb={subscription.total_gb}, "
                    f"current_extended_gb={subscription.extended_gb}"
                )

                new_expires_at: datetime | None = None

                now = datetime.now(UTC)

                if plan is None:
                    new_expires_at = expires_at

                    self.logger.debug(
                        f"Using explicitly provided expiration date: "
                        f"sub_id={sub_id}, new_expires_at={new_expires_at}"
                    )

                else:
                    if subscription.is_expired:
                        base_date = now

                        self.logger.debug(
                            f"Subscription expired, extending from now: "
                            f"sub_id={sub_id}, base_date={base_date}"
                        )
                    else:
                        expires = subscription.expires_at

                        if expires.tzinfo is None:
                            self.logger.debug(
                                f"Subscription expiration has no timezone, "
                                f"assuming UTC: sub_id={sub_id}"
                            )
                            expires = expires.replace(tzinfo=UTC)

                        base_date = expires

                        self.logger.debug(
                            f"Subscription active, extending from current "
                            f"expiration: sub_id={sub_id}, base_date={base_date}"
                        )

                    new_expires_at = base_date + timedelta(days=plan.days)

                    self.logger.debug(
                        f"Calculated new expiration: sub_id={sub_id}, "
                        f"plan={plan}, days={plan.days}, "
                        f"new_expires_at={new_expires_at}"
                    )

                self.logger.info(
                    f"Updating subscription: sub_id={sub_id}, "
                    f"expires_at={new_expires_at}, "
                    f"total_gb={total_gb}, "
                    f"extended_gb={extended_gb}, "
                    f"auto_renew={auto_renew}"
                )

                stmt = (
                    update(VPNSubscriptions)
                    .where(VPNSubscriptions.sub_id == sub_id)
                    .values(
                        expires_at=new_expires_at,
                        is_active=True,
                        updated_at=now,
                        auto_renew=auto_renew,
                        total_gb=total_gb,
                        extended_gb=extended_gb
                    )
                    .returning(VPNSubscriptions.id)
                )

                res = (
                    await session.execute(stmt)
                ).scalar_one_or_none()

                await session.commit()

                success = res is not None

                if success:
                    self.logger.info(
                        f"Subscription renewed successfully: "
                        f"sub_id={sub_id}, "
                        f"new_expires_at={new_expires_at}, "
                        f"total_gb={total_gb}, "
                        f"extended_gb={extended_gb}"
                    )
                else:
                    self.logger.warning(
                        f"Subscription update returned no ID: "
                        f"sub_id={sub_id}"
                    )

                return new_expires_at, success

        except Exception as e:
            self.logger.exception(
                f"Exception while renewing subscription: sub_id={sub_id}"
            )
            return None, False

    async def remove_subscription(self, uid: int) -> bool:
        try:
            async with self.SessionLocal() as session:
                self.logger.info(f"Removing {uid} subscription")
                stmt = select(VPNSubscriptions).where(VPNSubscriptions.uid == uid)
                result = await session.execute(stmt)
                subscription = result.scalar_one_or_none()
                self.logger.debug(subscription)
                if not subscription:
                    self.logger.warning("This user has no subscription")
                    return False
                await session.delete(subscription)
                await session.commit()
                return True

        except Exception as e:
            self.logger.error(f"{str(e)}")
            return False

    async def get_subscription_by_user_id(self, user_id: int) -> dict | None:
        async with self.SessionLocal() as session:
            stmt = (
                select(VPNSubscriptions, Clients.tg_id)
                .where(VPNSubscriptions.uid == user_id)
            )
            sub = (await session.execute(stmt)).scalar_one_or_none()

            return {
                "id": sub.id,
                "user_id": sub.uid,
                "sub_id": sub.sub_id,
                "email": sub.email,
                "issued_at": str(sub.issued_at),
                "expires_at": str(sub.expires_at),
                "is_active": sub.is_active,
                "is_expired": sub.is_expired,
                "updated_at": str(sub.updated_at),
                "days_remaining": str(sub.days_remaining)
            }

    async def get_expired_subscriptions(self, days: int = 3) -> list[Dict]:
        threshold = datetime.now(UTC) + timedelta(days=days)

        async with self.SessionLocal() as session:
            stmt = (
                select(VPNSubscriptions, Clients)
                .join(Clients, VPNSubscriptions.uid == Clients.id)
                .where(
                    VPNSubscriptions.expires_at <= threshold,
                    VPNSubscriptions.is_active.is_(True))
            )

            result = (await session.execute(stmt)).all()

            return [
                {
                    "subscription_id": sub.id,
                    "user_id": client.id,
                    "tg_id": client.tg_id,
                    "sub_id": sub.sub_id,
                    "expires_at": str(sub.expires_at),
                    "is_active": sub.is_active,
                    "is_expired": sub.is_expired,
                    "days_remaining": sub.days_remaining
                }
                for sub, client in result
            ]

    async def toggle_subscription(self, sub_id: str, toggle_aim: bool, uid: int = 0) -> bool:
        try:
            async with self.SessionLocal() as session:
                stmt = (
                    update(VPNSubscriptions)
                    .where(VPNSubscriptions.sub_id == sub_id)
                    .values(is_active=toggle_aim)
                )

                await session.execute(stmt)
                await session.commit()
            return True
        except Exception as e:
            self.logger.error(f"{str(e)}")
            return False

    async def get_all_clients_tg(self) -> list[int]:
        """
        Получить всех клиентов с пагинацией.
        Returns:
            Список клиентов
        """
        try:
            async with self.SessionLocal() as session:
                stmt = (
                    select(Clients.tg_id)
                    .order_by(Clients.created_at.desc())
                )
                clients = await session.execute(stmt)
                return [int(client) for client in clients.scalars().all()]

        except Exception as e:
            self.logger.error(f"Ошибка получения всех клиентов: {e}")
            return []

    async def zero_expires_at(self, user_id):
        async with self.SessionLocal() as session:

            stmt = (
                update(VPNSubscriptions).where(VPNSubscriptions.uid == user_id)
                .values(
                    expires_at=datetime.now(UTC) - timedelta(days=30),
                    is_active=True,
                    updated_at=datetime.now(UTC)  # Обновляем поле updated_at
                )
                .returning(VPNSubscriptions.id)
            )
            res = await session.execute(stmt)
            await session.commit()
        return res

    async def get_all_clients_subscriptions(self) -> list[dict[str, Any]] | None:
        async with self.SessionLocal() as session:

            stmt = (
                select(Clients.tg_id,
                    Clients.created_at,
                    VPNSubscriptions.email,
                    VPNSubscriptions.sub_id,
                    VPNSubscriptions.updated_at,
                    VPNSubscriptions.expires_at,
                    VPNSubscriptions.is_active)
                .join(Clients, VPNSubscriptions.uid == Clients.id)
                .order_by(VPNSubscriptions.is_active, VPNSubscriptions.expires_at)
            )

            rows = (await session.execute(stmt)).all()
            result = []
            for client in rows:
                result.append({
                    "tg_id": client.tg_id,
                    "created_at": client.created_at.strftime("%Y.%m.%d"),
                    "email": client.email,
                    "sub_id": client.sub_id,
                    "updated_at": client.updated_at.strftime("%Y.%m.%d"),
                    "expires_at": client.expires_at.strftime("%Y.%m.%d"),
                    "is_active": client.is_active
                })
            return result

    async def check_last_notify_date(self, sub_id: int) -> datetime:
        """

        :param sub_uid: str uuid
        :return:
        """
        async with self.SessionLocal() as session:

            stmt = (
                select(Notifications)
                .join(VPNSubscriptions, VPNSubscriptions.id == Notifications.sub_id)
                .where(VPNSubscriptions.id == sub_id)
            )
            result = (await session.execute(stmt)).scalar_one_or_none()
            return result.last_notify if result is not None else None

    async def is_autorenew(self, sub_id: int) -> bool:
        async with self.SessionLocal() as session:
            stmt = (
                select(VPNSubscriptions.auto_renew)
                .where(VPNSubscriptions.id == sub_id)
            )
            result = (await session.execute(stmt)).scalar_one_or_none()
            return bool(result)

    async def toggle_autorenew(self, sub_id: int, state: bool) -> bool:
        try:
            async with self.SessionLocal() as session:
                stmt = (
                    update(VPNSubscriptions)
                    .where(VPNSubscriptions.id == sub_id)
                    .values(auto_renew=state)
                )
                result = await session.execute(stmt)
                await session.commit()
            return True
        except Exception as e:
            self.logger.error(f"{str(e)}")
            return False

    async def add_or_update_notified(self, sub_id: int):
        """
        sub_id - PK
        Обновляет запись или добавляет её.
        Обазательна проверка существования подписки в таблице перед вызовом функции
        """
        async with self.SessionLocal() as session:
            # Получаем ID подписки
            stmt = select(VPNSubscriptions.id).where(VPNSubscriptions.id == sub_id)

            result = await session.execute(stmt)
            subscription_id = result.scalar_one()  # сразу int

            now = datetime.now(UTC)

            result = await session.execute(stmt)
            subscription_id = result.scalar_one()  # вернёт int

            # UPSERT в notifications
            stmt = insert(Notifications).values(
                sub_id=subscription_id,
                last_notify=datetime.now(UTC)
            )

            stmt = stmt.on_conflict_do_update(
                index_elements=[Notifications.sub_id],  # ⚠ конфликт по unique sub_id
                set_={
                    "last_notify": datetime.now(UTC)
                }
            )

            await session.execute(stmt)
            await session.commit()

    async def increaseTraffic(self, email: str, extended_gb: int) -> bool:
        """
        Обновить значение total_gb для подписки пользователя.

        Args:
            email (str): Email пользователя, чью подписку нужно обновить.
            extended_gb (int): Новое значение общего трафика в ГБ.

        Returns:
            bool:
                - True: если обновление прошло успешно
                - False: если пользователь не найден или произошла ошибка

        Note:
            Метод выполняет прямое обновление поля total_gb в базе данных
            без дополнительных проверок или каскадных изменений.
        """
        try:
            # Вариант 1: Используя SQLAlchemy ORM
            async with self.SessionLocal() as session:
                result = await session.execute(
                    update(VPNSubscriptions)
                    .where(VPNSubscriptions.email == email)
                    .values(extended_gb=extended_gb, updated_at=datetime.now(UTC))
                )
                await session.commit()

                if result.rowcount > 0:
                    self.logger.info(f"Successfully updated traffic for {email} to {extended_gb/(1024**3)}GB")
                    return True
                else:
                    self.logger.warning(f"Subscription with email {email} not found")
                    return False

        except Exception as e:
            self.logger.error(f"Error updating traffic for {email}: {str(e)}")
            await session.rollback()  # Откат в случае ошибки
            return False

    async def setTraffic(self, email: str, total_gb: int) -> bool:
        """
        Устноваить значение total_gb для подписки пользователя.
        :param total_gb:
        :param email:
        :return: bool
        """
        """
                

                Args:
                    email (str): Email пользователя, чью подписку нужно обновить.
                    extended_gb (int): Новое значение общего трафика в ГБ.

                Returns:
                    bool:
                        - True: если обновление прошло успешно
                        - False: если пользователь не найден или произошла ошибка

                Note:
                    Метод выполняет прямое обновление поля total_gb в базе данных
                    без дополнительных проверок или каскадных изменений.
                """
        try:
            # Вариант 1: Используя SQLAlchemy ORM
            async with self.SessionLocal() as session:
                result = await session.execute(
                    update(VPNSubscriptions)
                    .where(VPNSubscriptions.email == email)
                    .values(total_gb=total_gb, extended_gb=0, updated_at=datetime.now(UTC))
                )
                await session.commit()

                if result.rowcount > 0:
                    self.logger.info(f"Successfully updated traffic for {email} to {total_gb / (1024 ** 3)}GB")
                    return True
                else:
                    self.logger.warning(f"Subscription with email {email} not found")
                    return False

        except Exception as e:
            self.logger.error(f"Error updating traffic for {email}: {str(e)}")
            await session.rollback()  # Откат в случае ошибки
            return False


# # 3. Утилиты для работы с датами
# from datetime import timedelta
#
#
# async def add_days_to_now(days: int) -> datetime:
#     """Добавить дни к текущей дате"""
#     return datetime.utcnow() + timedelta(days=days)
#
# async def timestamp_to_datetime(timestamp: int) -> datetime:
#     """Конвертировать timestamp в datetime"""
#     return datetime.fromtimestamp(timestamp)
