import logging
from datetime import datetime, timedelta, UTC
from typing import Dict, Any
from sqlalchemy import select, update, and_, or_, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import *
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from backend.services.database_control.models import Clients, VPNSubscriptions, Notifications, Payment, Tariffs, ReferralReward
from backend.services.interfaces import IDBManager, SubscriptionPeriod, SubscriptionStatus, ExpiringSubscriptionDto
from backend.services.interfaces import SubscriptionDto, PaymentDto, TariffDto, AccountDto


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

                client = Clients(tg_id=tg_id, panel_username=str(tg_id), created_at=datetime.now(UTC))
                session.add(client)
                await session.commit()
                await session.refresh(client)
                return client.id
            except IntegrityError:
                self.logger.error(f"Пользователь с telegram id: {tg_id} уже существует")
                return await self.get_client(tg_id=tg_id)

    async def get_client(
            self,
            tg_id: int | None = None,
            client_id: int | None = None,
    ) -> int | None:

        if (tg_id is None) == (client_id is None):
            raise ValueError("Provide exactly one of tg_id or client_id")

        async with self.SessionLocal() as session:
            stmt = (
                select(Clients).where(Clients.tg_id == tg_id)
                if tg_id is not None
                else select(Clients).where(Clients.id == client_id)
            )
            result = await session.execute(stmt)
            client = result.scalar_one_or_none()
            return client.id if client is not None else None

    @staticmethod
    def _username(panel_username: str | None, tg_id: int | None, client_id: int) -> str:
        # panel_username пуст только у записей, созданных старым кодом
        return panel_username or (str(tg_id) if tg_id is not None else f"web_{client_id}")

    async def get_account(self, client_id: int | None = None, tg_id: int | None = None) -> AccountDto | None:
        if (tg_id is None) == (client_id is None):
            raise ValueError("Provide exactly one of tg_id or client_id")
        async with self.SessionLocal() as session:
            where = Clients.id == client_id if client_id is not None else Clients.tg_id == tg_id
            c = (await session.execute(select(Clients).where(where))).scalar_one_or_none()
            if c is None:
                return None
            return AccountDto(
                clientId=c.id, tgId=c.tg_id, email=c.email,
                panelUsername=self._username(c.panel_username, c.tg_id, c.id),
                trialUsed=c.trial_used_at is not None,
            )

    async def add_subscription(self, client_id: int, sub_id: str, email: str, expires_at: datetime = None,
                               plan: SubscriptionPeriod = None, auto_renew: bool = False,
                               total_gb: int = 21474836480, sub_url: str | None = None) -> SubscriptionDto | None:

        # 1. Валидация входных данных
        if expires_at is None and plan is None:
            error_msg = "Either 'plan' or 'expires_at' must be provided"
            self.logger.error(f"add_subscription failed for client_id={client_id}: {error_msg}")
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
                account = await self.get_account(client_id=client_id)

                subscription: VPNSubscriptions = VPNSubscriptions(
                    uid=client_id,
                    sub_id=sub_id,
                    sub_url=sub_url,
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
                    f"id={subscription.id}, client_id={client_id}, "
                    f"sub_id={sub_id}, email={email}, "
                    f"expires_at={expires_at_dt.isoformat()}, "
                    f"auto_renew={auto_renew}, total_gb={total_gb}"
                )
                return SubscriptionDto(
                    clientId=client_id,
                    tgId=account.tgId,
                    username=account.panelUsername,
                    subId=subscription.id,
                    uuid=subscription.sub_id,
                    url=subscription.sub_url,
                    expireAt=subscription.expires_at,
                    autoRenew=subscription.auto_renew
                )

        except IntegrityError as e:
            self.logger.warning(
                f"IntegrityError while creating subscription for client_id={client_id}, "
                f"sub_id={sub_id}: {e}. "
                f"User may already have an active subscription."
            )
            return None

        except Exception as e:
            self.logger.error(
                f"Unexpected error creating subscription for client_id={client_id}: {e}",
                exc_info=True
            )
            raise

    async def get_subscription(
            self, client_id: int | None = None, tg_id: int | None = None, sub_id: str | None = None,
    ) -> SubscriptionDto | None:
        """Подписка по клиенту, его tg_id или uuid подписки. Задаётся ровно один параметр."""
        if sum(v is not None for v in (client_id, tg_id, sub_id)) != 1:
            raise ValueError("Provide exactly one of client_id, tg_id or sub_id")
        if client_id is not None:
            where = Clients.id == client_id
        elif tg_id is not None:
            where = Clients.tg_id == tg_id
        else:
            where = VPNSubscriptions.sub_id == sub_id
        try:
            async with self.SessionLocal() as session:
                row = (await session.execute(
                    select(VPNSubscriptions, Clients)
                    .join(Clients, VPNSubscriptions.uid == Clients.id)
                    .where(where)
                )).one_or_none()
                if row is None:
                    return None
                sub, client = row
                return SubscriptionDto(
                    subId=sub.id,
                    clientId=client.id,
                    tgId=client.tg_id,
                    username=self._username(client.panel_username, client.tg_id, client.id),
                    uuid=sub.sub_id,
                    url=sub.sub_url,
                    expireAt=sub.expires_at,
                    autoRenew=sub.auto_renew,
                    isActive=sub.is_active
                )
        except Exception as e:
            self.logger.error(f"{str(e)}")
            return None

    async def renew_subscription(
            self, row_id: int, expires_at: datetime = None,
            auto_renew: bool = False, total_gb: int = 0, extended_gb: int = 0
    ) -> tuple[datetime | None, bool]:
        """
        Продлить подписку пользователя.
        Если подписка уже истекла, новая дата отсчитывается от текущего времени.
        Если подписка активна, новая дата отсчитывается от даты окончания.
        """

        self.logger.info(
            f"Renewing subscription: id={row_id}, "
            f"total_gb={total_gb}, extended_gb={extended_gb}, "
            f"expires_at={expires_at} auto_renew={auto_renew}"
        )

        if expires_at is None:
            self.logger.error(
                f"Renewal failed: id={row_id} - neither expires_at  was provided"
            )
            raise TypeError("plan or expiry_date is not defined")

        try:
            async with self.SessionLocal() as session:
                self.logger.debug(
                    f"Searching subscription: id={row_id}"
                )

                stmt_select = (
                    select(VPNSubscriptions)
                    .where(VPNSubscriptions.id == row_id)
                )

                subscription = (
                    await session.execute(stmt_select)
                ).scalar_one_or_none()

                if not subscription:
                    self.logger.warning(
                        f"Renewal failed: subscription not found, id={row_id}"
                    )
                    return None, False

                self.logger.debug(
                    f"Subscription found: id={row_id}, "
                    f"current_expires_at={subscription.expires_at}, "
                    f"is_expired={subscription.is_expired}, "
                    f"current_total_gb={subscription.total_gb}, "
                    f"current_extended_gb={subscription.extended_gb}"
                )

                self.logger.debug(
                    f"Using explicitly provided expiration date: "
                    f"id={row_id}, new_expires_at={expires_at}"
                )

                self.logger.info(
                    f"Updating subscription: id={row_id}, "
                    f"expires_at={expires_at}, "
                    f"total_gb={total_gb}, "
                    f"extended_gb={extended_gb}, "
                    f"auto_renew={auto_renew}"
                )

                now = datetime.now(UTC)

                stmt = (
                    update(VPNSubscriptions)
                    .where(VPNSubscriptions.id == row_id)
                    .values(
                        expires_at=expires_at,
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
                        f"id={row_id}, "
                        f"expires_at={expires_at}, "
                        f"total_gb={total_gb}, "
                        f"extended_gb={extended_gb}"
                    )
                else:
                    self.logger.warning(
                        f"Subscription update returned no ID: "
                        f"id={row_id}"
                    )

                return expires_at, success

        except Exception as e:
            self.logger.exception(
                f"Exception while renewing subscription: id={row_id}"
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

    async def get_expired_subscriptions(self, days: int = 3) -> List[ExpiringSubscriptionDto]:
        now = datetime.now(UTC)
        threshold = now + timedelta(days=days)

        async with self.SessionLocal() as session:
            stmt = (
                select(VPNSubscriptions, Clients)
                .join(Clients, VPNSubscriptions.uid == Clients.id)
                .where(
                    VPNSubscriptions.expires_at >= now,
                    VPNSubscriptions.expires_at <= threshold,
                    VPNSubscriptions.is_active.is_(True),
                )
            )

            result = (await session.execute(stmt)).all()

            return [
                ExpiringSubscriptionDto(
                        subId=sub.id,
                        clientId=client.id,
                        tgId=client.tg_id,
                        username=self._username(client.panel_username, client.tg_id, client.id),
                        uuid=sub.sub_id,
                        expireAt=sub.expires_at,
                        autoRenew=sub.auto_renew,
                        isActive=sub.is_active,
                        lastNotify=sub.last_expire_notify
                )
                for sub, client in result
            ]

    async def set_subscription_link(self, row_id: int, sub_id: str, sub_url: str) -> None:
        # email у подписки всегда совпадает с short UUID, меняем вместе
        async with self.SessionLocal() as session:
            await session.execute(
                update(VPNSubscriptions)
                .where(VPNSubscriptions.id == row_id)
                .values(sub_id=sub_id, email=sub_id, sub_url=sub_url, updated_at=datetime.now(UTC))
            )
            await session.commit()

    async def get_subscription_by_username(self, username: str) -> SubscriptionDto | None:
        match = Clients.panel_username == username
        if username.isascii() and username.isdigit() and len(username) <= 18:
            # У записей старого кода имя в панели не заполнено: это tg_id
            match = or_(match, and_(Clients.panel_username.is_(None), Clients.tg_id == int(username)))
        async with self.SessionLocal() as session:
            client_id = (await session.execute(select(Clients.id).where(match))).scalar_one_or_none()
        return None if client_id is None else await self.get_subscription(client_id=client_id)

    async def toggle_subscription(self, row_id: int, toggle_aim: bool, uid: int = 0) -> bool:
        try:
            async with self.SessionLocal() as session:
                stmt = (
                    update(VPNSubscriptions)
                    .where(VPNSubscriptions.id == row_id)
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
                    .where(Clients.tg_id.is_not(None))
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
                select(
                    Clients.id.label("client_id"),
                    Clients.tg_id,
                    Clients.panel_username,
                    Clients.created_at,
                    VPNSubscriptions.uid.label("vpn_subscription_id"),
                    VPNSubscriptions.sub_id.label("uuid"),
                    VPNSubscriptions.updated_at,
                    VPNSubscriptions.expires_at,
                    VPNSubscriptions.is_active,
                    VPNSubscriptions.auto_renew
               ).join(
                    Clients, VPNSubscriptions.uid == Clients.id
                ).order_by(VPNSubscriptions.is_active, VPNSubscriptions.expires_at)
            )

            rows = (await session.execute(stmt)).all()
            result = []
            for client in rows:
                result.append(
                    SubscriptionDto(
                        clientId=client.client_id,
                        subId=client.vpn_subscription_id,
                        tgId=client.tg_id,
                        username=self._username(client.panel_username, client.tg_id, client.client_id),
                        uuid=client.uuid,
                        expireAt=client.expires_at,
                        status=client.is_active,
                        autoRenew=client.auto_renew,
                        isActive=client.is_active
                    )
                )
            return result

    async def check_last_notify_date(self, sub_id: int) -> datetime:
        """

        :param sub_id: int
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

    async def mark_notified(self, sub_id: int) -> bool:
        async with self.SessionLocal() as session:
            now = datetime.now(UTC)

            stmt = (
                update(VPNSubscriptions)
                .where(VPNSubscriptions.id == sub_id)
                .values(last_expire_notify=now)
            )
            result = await session.execute(stmt)
            await session.commit()
            return result.rowcount > 0

    async def mark_notified_many(self, sub_ids: list[int], when: datetime) -> int:
        if not sub_ids:
            return 0

        async with self.SessionLocal() as session:
            stmt = (
                update(VPNSubscriptions)
                .where(VPNSubscriptions.id.in_(sub_ids))
                .values(last_expire_notify=when)
            )
            result = await session.execute(stmt)
            await session.commit()
            return result.rowcount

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

    @staticmethod
    def _payment_dto(payment: Payment, tg_id: int) -> PaymentDto:
        return PaymentDto(
            id=payment.id,
            clientId=payment.client_id,
            tgId=tg_id,
            paymentSystem=payment.payment_system,
            transactionId=payment.transaction_id,
            providerPaymentId=payment.provider_payment_id,
            price=payment.price,
            operationType=payment.operation_type,
            operationData=payment.operation_data,
            status=payment.status,
            issuedAt=payment.issued_at,
            updatedAt=payment.updated_at,
            completedAt=payment.completed_at,
            isReturned=payment.is_returned,
            returnedAt=payment.returned_at,
        )

    async def add_payment(
            self, client_id: int, payment_system: str, transaction_id: str,
            price: float, operation_type: str, operation_data: dict,
            provider_payment_id: str | None = None, status: str = "pending",
    ) -> PaymentDto | None:
        now = datetime.now(UTC)
        status = status.lower()

        async with self.SessionLocal() as session:
            stmt = (
                insert(Payment)
                .values(
                    client_id=client_id,
                    payment_system=payment_system,
                    transaction_id=transaction_id,
                    provider_payment_id=provider_payment_id,
                    price=price,
                    operation_type=operation_type,
                    operation_data=operation_data,
                    status=status,
                    issued_at=now,
                    updated_at=now,
                    completed_at=now if status == "confirmed" else None,
                    is_returned=status == "chargebacked",
                    returned_at=now if status == "chargebacked" else None,
                )
                .on_conflict_do_nothing(index_elements=["transaction_id"])
                .returning(Payment.id)
            )
            result = await session.execute(stmt)
            await session.commit()

            if result.scalar_one_or_none() is None:
                self.logger.info(f"Payment already registered: transaction_id={transaction_id}")

        return await self.get_payment_by_transaction(transaction_id)

    async def get_payment_by_transaction(self, transaction_id: str) -> PaymentDto | None:
        async with self.SessionLocal() as session:
            stmt = (
                select(Payment, Clients.tg_id)
                .join(Clients, Payment.client_id == Clients.id)
                .where(Payment.transaction_id == transaction_id)
            )
            row = (await session.execute(stmt)).one_or_none()
            if row is None:
                return None
            payment, tg_id = row
            return self._payment_dto(payment, tg_id)

    async def update_payment_status(
            self, transaction_id: str, status: str,
            provider_payment_id: str | None = None,
            raw_callback: dict | None = None,
    ) -> tuple[PaymentDto | None, bool]:
        status = status.lower()

        async with self.SessionLocal() as session:
            stmt = (
                select(Payment, Clients.tg_id)
                .join(Clients, Payment.client_id == Clients.id)
                .where(Payment.transaction_id == transaction_id)
                .with_for_update(of=Payment)
            )
            row = (await session.execute(stmt)).one_or_none()
            if row is None:
                return None, False

            payment, tg_id = row

            if payment.status == status or payment.status == "chargebacked":
                return self._payment_dto(payment, tg_id), False

            now = datetime.now(UTC)
            payment.status = status
            payment.updated_at = now
            if provider_payment_id is not None:
                payment.provider_payment_id = provider_payment_id
            if raw_callback is not None:
                payment.operation_data = {**(payment.operation_data or {}), "callback": raw_callback}
            if status == "confirmed":
                payment.completed_at = now
            elif status == "chargebacked":
                payment.is_returned = True
                payment.returned_at = now

            await session.commit()
            self.logger.info(
                f"Payment status updated: transaction_id={transaction_id}, "
                f"status={status}"
            )
            return self._payment_dto(payment, tg_id), True

    async def mark_payment_fulfilled(self, transaction_id: str) -> bool:
        async with self.SessionLocal() as session:
            stmt = (
                select(Payment)
                .where(Payment.transaction_id == transaction_id)
                .with_for_update()
            )
            payment = (await session.execute(stmt)).scalar_one_or_none()
            if payment is None:
                return False

            payment.operation_data = {**(payment.operation_data or {}), "fulfilled": True}
            payment.updated_at = datetime.now(UTC)
            await session.commit()
            self.logger.info(f"Payment fulfilled: transaction_id={transaction_id}")
            return True

    @staticmethod
    def _tariff_dto(tariff: Tariffs) -> TariffDto:
        return TariffDto(
            id=tariff.id,
            plan=tariff.plan,
            price=tariff.price,
            name=tariff.name,
            commission=tariff.commission,
        )

    async def get_tariffs(self) -> list[TariffDto]:
        async with self.SessionLocal() as session:
            stmt = select(Tariffs)
            tariffs = (await session.execute(stmt)).scalars().all()
            return [
                self._tariff_dto(t)
                for t in sorted(tariffs, key=lambda t: SubscriptionPeriod(t.plan).days)
            ]

    async def add_tariff(self, plan: str, price: float, name: str, commission: float = 0) -> TariffDto | None:
        async with self.SessionLocal() as session:
            tariff = Tariffs(plan=plan, price=price, name=name, commission=commission)
            session.add(tariff)
            try:
                await session.commit()
            except IntegrityError:
                await session.rollback()
                self.logger.warning(f"Tariff conflict: plan={plan}, name={name}")
                return None
            await session.refresh(tariff)
            return self._tariff_dto(tariff)

    async def update_tariff(
            self, tariff_id: int, plan: str | None = None, price: float | None = None,
            name: str | None = None, commission: float | None = None,
    ) -> TariffDto | None:
        async with self.SessionLocal() as session:
            stmt = select(Tariffs).where(Tariffs.id == tariff_id)
            tariff = (await session.execute(stmt)).scalar_one_or_none()
            if tariff is None:
                return None

            if plan is not None:
                tariff.plan = plan
            if price is not None:
                tariff.price = price
            if name is not None:
                tariff.name = name
            if commission is not None:
                tariff.commission = commission

            await session.commit()
            await session.refresh(tariff)
            return self._tariff_dto(tariff)

    async def delete_tariff(self, tariff_id: int) -> bool | None:
        """None - тарифа нет, False - он последний: без тарифов купить подписку нельзя."""
        async with self.SessionLocal() as session:
            # Блокируем все строки, чтобы два удаления сразу не убрали оба последних тарифа
            tariffs = (await session.execute(select(Tariffs).with_for_update())).scalars().all()
            tariff = next((t for t in tariffs if t.id == tariff_id), None)
            if tariff is None:
                return None
            if len(tariffs) == 1:
                return False
            await session.delete(tariff)
            await session.commit()
            return True

    # ============================ История платежей ============================

    async def get_client_payments(self, client_id: int, page: int, per_page: int) -> tuple[list[PaymentDto], int, int]:
        """
        Страница платежей клиента, новые сверху. Неоплаченные ссылки (pending) не показываем.
        Возвращает (платежи, номер страницы с нуля, всего страниц).
        """
        conditions = (Payment.client_id == client_id, Payment.status != "pending")
        async with self.SessionLocal() as session:
            total = (await session.execute(
                select(func.count(Payment.id)).where(*conditions)
            )).scalar_one()

            pages = max(1, -(-total // per_page))
            page = min(max(page, 0), pages - 1)

            payments = (await session.execute(
                select(Payment, Clients.tg_id)
                .join(Clients, Payment.client_id == Clients.id)
                .where(*conditions)
                .order_by(Payment.issued_at.desc(), Payment.id.desc())
                .offset(page * per_page)
                .limit(per_page)
            )).all()

            return [self._payment_dto(p, tg_id) for p, tg_id in payments], page, pages

    async def get_client_payment(self, client_id: int, payment_id: int) -> PaymentDto | None:
        """Платёж по id, только если он принадлежит клиенту."""
        async with self.SessionLocal() as session:
            row = (await session.execute(
                select(Payment, Clients.tg_id)
                .join(Clients, Payment.client_id == Clients.id)
                .where(Payment.id == payment_id, Payment.client_id == client_id)
            )).one_or_none()
            return self._payment_dto(*row) if row else None

    # ============================ Рефералы ============================

    async def add_referred_client(self, tg_id: int, referrer_tg_id: int) -> int:
        """
        Создаёт клиента с пригласившим. Уже существующему клиенту пригласивший не назначается.
        """
        async with self.SessionLocal() as session:
            referrer_id = None
            if referrer_tg_id != tg_id:
                referrer_id = (await session.execute(
                    select(Clients.id).where(Clients.tg_id == referrer_tg_id)
                )).scalar_one_or_none()

            await session.execute(
                insert(Clients)
                .values(tg_id=tg_id, panel_username=str(tg_id), referrer_id=referrer_id, created_at=datetime.now(UTC))
                .on_conflict_do_nothing(index_elements=["tg_id"])
            )
            await session.commit()
        return await self.get_client(tg_id=tg_id)

    async def has_referral_discount(self, client_id: int) -> bool:
        """Пришёл по реферальной ссылке и ещё ни разу не оплачивал подписку."""
        async with self.SessionLocal() as session:
            invited = (await session.execute(
                select(Clients.id).where(Clients.id == client_id, Clients.referrer_id.is_not(None))
            )).scalar_one_or_none()
            if invited is None:
                return False
            paid = (await session.execute(
                select(Payment.id).where(
                    Payment.client_id == client_id,
                    Payment.operation_type == "subscription",
                    # Оплата считается и после возврата: вернул деньги - скидка не появляется снова
                    or_(Payment.completed_at.is_not(None), Payment.is_returned.is_(True)),
                    # Подарок оплатил не он сам
                    func.coalesce(Payment.operation_data["type"].as_string(), "") != "gift",
                ).limit(1)
            )).scalar_one_or_none()
            return paid is None

    async def add_referral_reward(self, transaction_id: str, days_per_month: int) -> int | None:
        """
        Записывает бонус за выданную подписку. Повторный вызов по тому же платежу ничего не делает.
        Возвращает id пригласившего, если бонус записан сейчас.
        """
        async with self.SessionLocal() as session:
            row = (await session.execute(
                select(Payment, Clients.referrer_id)
                .join(Clients, Payment.client_id == Clients.id)
                .where(Payment.transaction_id == transaction_id)
            )).one_or_none()
            if row is None:
                return None

            payment, referrer_id = row
            if referrer_id is None or payment.status != "confirmed" or payment.operation_type != "subscription":
                return None
            # Подарок: неизвестно, платил ли сам реферал, поэтому бонуса нет
            if (payment.operation_data or {}).get("type") == "gift":
                return None

            # Бонус даём только за месяцы. Тарифы в днях/неделях засчитывают реферала с 0 дней.
            unit, _, num = str((payment.operation_data or {}).get("plan", "")).partition("_")
            days = int(num) * days_per_month if unit == "MONTH" and num.isdigit() else 0

            created = (await session.execute(
                insert(ReferralReward)
                .values(
                    referrer_id=referrer_id,
                    referred_id=payment.client_id,
                    payment_id=payment.id,
                    days=days,
                    status="pending" if days else "applied",
                    created_at=datetime.now(UTC),
                )
                .on_conflict_do_nothing(index_elements=["payment_id"])
                .returning(ReferralReward.id)
            )).scalar_one_or_none()
            await session.commit()
            if created is None:
                return None

            return referrer_id

    async def claim_pending_rewards(self, referrer_id: int) -> tuple[list[int], int]:
        """Атомарно забирает ожидающие бонусы, чтобы не начислить их дважды. Возвращает (id, дней всего)."""
        async with self.SessionLocal() as session:
            rows = (await session.execute(
                update(ReferralReward)
                .where(
                    ReferralReward.status == "pending",
                    ReferralReward.referrer_id == referrer_id,
                    ReferralReward.payment_id.in_(select(Payment.id).where(Payment.is_returned.is_(False))),
                )
                .values(status="applied", applied_at=datetime.now(UTC))
                .returning(ReferralReward.id, ReferralReward.days)
            )).all()
            await session.commit()
            return [r.id for r in rows], sum(r.days for r in rows)

    async def release_rewards(self, reward_ids: list[int]) -> None:
        """Возвращает бонусы в ожидание, если начислить дни не получилось."""
        async with self.SessionLocal() as session:
            await session.execute(
                update(ReferralReward)
                .where(ReferralReward.id.in_(reward_ids))
                .values(status="pending", applied_at=None)
            )
            await session.commit()

    async def set_subscription_expiry(self, row_id: int, expires_at: datetime) -> None:
        """Меняет только дату окончания, не трогая трафик и автопродление."""
        async with self.SessionLocal() as session:
            await session.execute(
                update(VPNSubscriptions)
                .where(VPNSubscriptions.id == row_id)
                .values(expires_at=expires_at, updated_at=datetime.now(UTC))
            )
            await session.commit()

    async def get_referral_stats(self, client_id: int) -> dict:
        async with self.SessionLocal() as session:
            invited = (await session.execute(
                select(func.count(Clients.id)).where(Clients.referrer_id == client_id)
            )).scalar_one()

            # Оплаты с чарджбеком не учитываются
            valid = (ReferralReward.referrer_id == client_id, Payment.is_returned.is_(False))
            paid_ids = select(ReferralReward.referred_id).join(Payment, Payment.id == ReferralReward.payment_id).where(*valid)

            paid = (await session.execute(
                select(func.count(Clients.id)).where(Clients.id.in_(paid_ids))
            )).scalar_one()
            active = (await session.execute(
                select(func.count(func.distinct(VPNSubscriptions.uid))).where(
                    VPNSubscriptions.uid.in_(paid_ids),
                    VPNSubscriptions.is_active.is_(True),
                    VPNSubscriptions.expires_at > datetime.now(UTC),
                )
            )).scalar_one()
            days = dict((await session.execute(
                select(ReferralReward.status, func.sum(ReferralReward.days))
                .join(Payment, Payment.id == ReferralReward.payment_id)
                .where(*valid)
                .group_by(ReferralReward.status)
            )).all())

            return {
                "invited": invited,
                "paid": paid,
                "active": active,
                "earned_days": int(days.get("applied", 0)),
                "pending_days": int(days.get("pending", 0)),
            }
