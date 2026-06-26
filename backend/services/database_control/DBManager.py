import logging
from datetime import datetime, timedelta, UTC
from typing import Dict, Any
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import *
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from backend.services.database_control.models import Clients, VPNSubscriptions, Notifications
from backend.services.interfaces import IDBManager, SubscriptionPeriod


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
        self.logger.setLevel(logging.DEBUG)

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

    async def add_subscription(self, tg_id: int, sub_id: str, sub_uuid: str, expires_at: datetime = None,
                               plan: SubscriptionPeriod = None, auto_renew: bool = False) -> int:

        if expires_at is None and plan is None:
            self.logger.error("plan or expiry_date is not defined")
            raise TypeError(Exception("plan or expiry_date is not defined"))

        expires_at_dt: datetime | None = None

        if plan:
            expires_at_dt = datetime.now(UTC) + timedelta(days=plan.days)
        else:
            expires_at_dt = expires_at
        try:
            async with self.SessionLocal() as session:
                client_id = await self.get_client(tg_id=tg_id)
                subscription = VPNSubscriptions(
                    uid=client_id, sub_id=sub_id, sub_uuid=sub_uuid,
                    expires_at=expires_at_dt, is_active=True, auto_renew=auto_renew
                    )
                session.add(subscription)
                await session.commit()
                await session.refresh(subscription)
                self.logger.info(f"subscription was created: {subscription}")
                return subscription.id
        except IntegrityError as e:
            self.logger.warning(f"У данного пользователя уже есть подписка {e}")
            return 0

    async def get_subscription(self, tg_id: int) -> Dict[str, datetime | str | int | bool] | None:
        try:
            async with self.SessionLocal() as session:
                async with session.begin():
                    stmt = (
                        select(VPNSubscriptions)
                        .join(Clients, VPNSubscriptions.uid == Clients.id)
                        .where(Clients.tg_id == tg_id)
                    )
                    sub = (await session.execute(stmt)).scalar_one_or_none()
                    return {
                        "id": sub.id,
                        "user_id": sub.uid,
                        "sub_id": sub.sub_id,
                        "sub_uuid": sub.sub_uuid,
                        "issued_at": sub.issued_at,
                        "expires_at": sub.expires_at,
                        "is_active": sub.is_active,
                        "is_expired": sub.is_expired,
                        "updated_at": sub.updated_at,
                        "days_remaining": sub.days_remaining,
                        "auto_renew": sub.auto_renew
                    }
        except Exception as e:
            self.logger.error(f"{str(e)}")
            return {}

    async def renew_subscription(self, sub_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None, auto_renew: bool= False) -> tuple[datetime | None, bool] | bool:
        """
        Продлить подписку пользователя.
        Если подписка уже истекла, новая дата отсчитывается от текущего времени.
        Если подписка активна, новая дата отсчитывается от даты окончания.
        """

        if expires_at is None and plan is None:
            raise TypeError(Exception("plan or expiry_date is not defined"))
        try:
            async with self.SessionLocal() as session:
                # Получаем подписку
                stmt_select = select(VPNSubscriptions).where(VPNSubscriptions.sub_id == sub_id)
                subscription = (await session.execute(stmt_select)).scalar_one_or_none()
                # Если подписка не найдена, возвращаем False
                if not subscription:
                    return False

                new_expires_at: datetime | None = None

                # Текущее время в UTC
                now = datetime.now(UTC)

                if plan is None:
                    new_expires_at = expires_at
                else:
                    # Определяем базовую дату для продления
                    if subscription.is_expired:
                        # Если подписка истекла, отсчитываем от текущего времени
                        base_date = now
                    else:
                        # Если подписка активна, отсчитываем от даты окончания
                        # Приводим expires_at к UTC если нужно

                        expires = subscription.expires_at
                        if expires.tzinfo is None:
                            expires = expires.replace(tzinfo=UTC)
                        base_date = expires

                    # Добавляем дни продления
                    new_expires_at = base_date + timedelta(days=plan.days)

                # Обновляем подписку
                stmt = (
                    update(VPNSubscriptions)
                    .where(VPNSubscriptions.sub_id == sub_id)
                    .values(
                        expires_at=new_expires_at,
                        is_active=True,
                        updated_at=now,  # Обновляем поле updated_at
                        auto_renew=auto_renew
                    )
                    .returning(VPNSubscriptions.id)
                )
                res = (await session.execute(stmt)).scalar_one_or_none()
                await session.commit()
                # Проверяем, была ли обновлена хотя бы одна запись
                return new_expires_at, res > 0
        except Exception as e:
            self.logger.error(f"exception {e}")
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
                "sub_uuid": sub.sub_uuid,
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
                    VPNSubscriptions.sub_uuid,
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
                    "sub_uuid": client.sub_uuid,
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
            return True if result is not None else False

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

    # async def create_subscription(
    #         self,
    #         tg_id: int,
    #         sub_uuid: str,
    #         sub_id: str,
    #         expires_at: datetime,
    #         is_active: bool = True
    # ) -> Optional[VPNSubscriptions]:
    #     """
    #     Создать VPN подписку для клиента.
    #
    #     Args:
    #         tg_id: Telegram ID пользователя
    #         sub_uuid: UUID подписки
    #         sub_id: ID подписки
    #         expires_at: Дата истечения
    #         is_active: Активна ли подписка
    #
    #     Returns:
    #         Объект VPNSubscriptions или None при ошибке
    #     """
    #     try:
    #         async with self.get_session() as session:
    #             # Получаем или создаем клиента
    #             client = session.query(Clients).filter(Clients.tg_id == tg_id).first()
    #             if not client:
    #                 client = Clients(tg_id=tg_id)
    #                 session.add(client)
    #                 session.flush()
    #                 self.logger.info(f"Создан новый клиент для подписки: tg_id={tg_id}")
    #
    #             # Проверяем, нет ли уже активной подписки
    #             existing = session.query(VPNSubscriptions) \
    #                 .filter(VPNSubscriptions.uid == client.id) \
    #                 .first()
    #
    #             if existing:
    #                 # Обновляем существующую подписку
    #                 existing.sub_uuid = sub_uuid
    #                 existing.sub_id = sub_id
    #                 existing.issued_at = datetime.utcnow()
    #                 existing.expires_at = expires_at
    #                 existing.is_active = is_active
    #
    #                 subscription = existing
    #                 self.logger.info(f"Обновлена подписка: id={subscription.id}, client_id={client.id}")
    #             else:
    #                 # Создаем новую подписку
    #                 subscription = VPNSubscriptions(
    #                     uid=client.id,
    #                     sub_uuid=sub_uuid,
    #                     sub_id=sub_id,
    #                     expires_at=expires_at,
    #                     is_active=is_active
    #                 )
    #                 session.add(subscription)
    #                 session.flush()
    #
    #                 self.logger.info(f"Создана новая подписка: id={subscription.id}, client_id={client.id}")
    #
    #             return subscription
    #
    #     except IntegrityError as e:
    #         self.logger.error(f"Ошибка целостности при создании подписки: {e}")
    #         # Проверяем, какое уникальное ограничение нарушено
    #         if "sub_uuid" in str(e):
    #             self.logger.error(f"Подписка с sub_uuid={sub_uuid} уже существует")
    #         elif "sub_id" in str(e):
    #             self.logger.error(f"Подписка с sub_id={sub_id} уже существует")
    #         return None
    #     except Exception as e:
    #         self.logger.error(f"Неизвестная ошибка при создании подписки: {e}")
    #         return None

    # async def get_subscriptions_with_clients(
    #         self,
    #         active_only: bool = True,
    #         limit: int = 100,
    #         offset: int = 0
    # ) -> List[VPNSubscriptions]:
    #     """
    #     Получить все подписки с клиентами (LEFT JOIN).
    #
    #     Args:
    #         active_only: Только активные подписки
    #         limit: Максимальное количество записей
    #         offset: Смещение
    #
    #     Returns:
    #         Список подписок с загруженными клиентами
    #     """
    #     try:
    #         async with self.get_session() as session:
    #             query = session.query(VPNSubscriptions) \
    #                 .options(joinedload(VPNSubscriptions.client)) \
    #                 .order_by(VPNSubscriptions.expires_at.desc())
    #
    #             if active_only:
    #                 query = query.filter(VPNSubscriptions.is_active == True)
    #
    #             subscriptions = query.offset(offset).limit(limit).all()
    #             return subscriptions
    #
    #     except Exception as e:
    #         self.logger.error(f"Ошибка получения подписок с клиентами: {e}")
    #         return []
    #
    # async def update_subscription(
    #         self,
    #         subscription_id: int,
    #         **kwargs
    # ) -> bool:
    #     """
    #     Обновить данные подписки.
    #
    #     Args:
    #         subscription_id: ID подписки
    #         **kwargs: Поля для обновления
    #
    #     Returns:
    #         True если успешно, False если ошибка
    #     """
    #     allowed_fields = {'sub_uuid', 'sub_id', 'expires_at', 'is_active'}
    #
    #     # Фильтруем только разрешенные поля
    #     update_data = {k: v for k, v in kwargs.items() if k in allowed_fields}
    #
    #     if not update_data:
    #         self.logger.warning("Нет полей для обновления")
    #         return False
    #
    #     try:
    #         async with self.get_session() as session:
    #             subscription = session.query(VPNSubscriptions) \
    #                 .filter(VPNSubscriptions.id == subscription_id) \
    #                 .first()
    #
    #             if not subscription:
    #                 self.logger.error(f"Подписка с id={subscription_id} не найдена")
    #                 return False
    #
    #             # Обновляем поля
    #             for field, value in update_data.items():
    #                 setattr(subscription, field, value)
    #
    #             session.add(subscription)
    #             self.logger.info(f"Обновлена подписка id={subscription_id}: {update_data}")
    #             return True
    #
    #     except IntegrityError as e:
    #         self.logger.error(f"Ошибка целостности при обновлении подписки: {e}")
    #         return False
    #     except Exception as e:
    #         self.logger.error(f"Неизвестная ошибка при обновлении подписки: {e}")
    #         return False
    #
    # async def deactivate_subscription(self, subscription_id: int) -> bool:
    #     """
    #     Деактивировать подписку.
    #
    #     Args:
    #         subscription_id: ID подписки
    #
    #     Returns:
    #         True если успешно
    #     """
    #     return self.update_subscription(
    #         subscription_id=subscription_id,
    #         is_active=False
    #     )
    #
    # async def remove_subscription(self, subscription_id: int) -> bool:
    #     """
    #     Удалить подписку.
    #
    #     Args:
    #         subscription_id: ID подписки
    #
    #     Returns:
    #         True если успешно
    #     """
    #     try:
    #         async with self.get_session() as session:
    #             subscription = session.query(VPNSubscriptions) \
    #                 .filter(VPNSubscriptions.id == subscription_id) \
    #                 .first()
    #
    #             if not subscription:
    #                 self.logger.warning(f"Подписка с id={subscription_id} не найдена")
    #                 return False
    #
    #             session.delete(subscription)
    #             self.logger.info(f"Удалена подписка id={subscription_id}")
    #             return True
    #
    #     except Exception as e:
    #         self.logger.error(f"Ошибка удаления подписки: {e}")
    #         return False
    #

    #
    # async def get_active_subscriptions_count(self) -> int:
    #     """
    #     Получить количество активных подписок.
    #
    #     Returns:
    #         Количество активных подписок
    #     """
    #     try:
    #         async with self.get_session() as session:
    #             count = session.query(VPNSubscriptions) \
    #                 .filter(VPNSubscriptions.is_active == True) \
    #                 .count()
    #             return count
    #
    #     except Exception as e:
    #         self.logger.error(f"Ошибка получения количества подписок: {e}")
    #         return 0
    #
    # async def get_client_with_subscriptions(self, tg_id: int) -> Optional[Dict[str, Any]]:
    #     """
    #     Получить клиента со всеми его подписками.
    #
    #     Args:
    #         tg_id: Telegram ID пользователя
    #
    #     Returns:
    #         Словарь с данными клиента и подписками
    #     """
    #     try:
    #         async with self.get_session() as session:
    #             client = session.query(Clients) \
    #                 .options(joinedload(Clients.subscriptions)) \
    #                 .filter(Clients.tg_id == tg_id) \
    #                 .first()
    #
    #             if not client:
    #                 return None
    #
    #             result = {
    #                 'client': {
    #                     'id': client.id,
    #                     'tg_id': client.tg_id,
    #                     'created_at': client.created_at
    #                 },
    #                 'subscriptions': [
    #                     {
    #                         'id': sub.id,
    #                         'sub_uuid': sub.sub_uuid,
    #                         'sub_id': sub.sub_id,
    #                         'issued_at': sub.issued_at,
    #                         'expires_at': sub.expires_at,
    #                         'is_active': sub.is_active,
    #                         'is_expired': sub.is_expired,
    #                         'days_remaining': sub.days_remaining
    #                     }
    #                     for sub in client.subscriptions
    #                 ]
    #             }
    #
    #             return result
    #
    #     except Exception as e:
    #         self.logger.error(f"Ошибка получения клиента с подписками: {e}")
    #         return None

    # async def execute_raw_sql(self, sql: str, params: dict = None) -> List[Dict[str, Any]]:
    #     """
    #     Выполнить сырой SQL запрос.
    #
    #     Args:
    #         sql: SQL запрос
    #         params: Параметры запроса
    #
    #     Returns:
    #         Список словарей с результатами
    #     """
    #     try:
    #         async with self.SessionLocal() as session:
    #             result = session.execute(str(sql), params or {})
    #
    #             # Если это SELECT, возвращаем результаты
    #             if sql.strip().upper().startswith('SELECT'):
    #                 columns = result.keys()
    #                 return [dict(zip(columns, row)) for row in result.fetchall()]
    #             else:
    #                 return []
    #
    #     except Exception as e:
    #         self.logger.error(f"Ошибка выполнения SQL: {e}")
    #         return []
    #
    # async def health_check(self) -> bool:
    #     """
    #     Проверить доступность БД.
    #
    #     Returns:
    #         True если БД доступна
    #     """
    #     try:
    #         async with self.get_session() as session:
    #             # Простой запрос для проверки
    #             session.execute(text("SELECT 1"))
    #             return True
    #     except Exception as e:
    #         self.logger.error(f"Ошибка health check: {e}")
    #       return False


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
