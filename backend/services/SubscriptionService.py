# application/subscription_service.py
import logging
import uuid
from datetime import timedelta, datetime
from typing import Any
import uuid

import shortuuid
from remnawave.models import CreateUserResponseDto

from backend.services.interfaces import SubscriptionPeriod, SubscriptionDto, IDBManager
from backend.services.vpn_management.RemnawaveClient import RemnawaveClient
from backend.utils import dt


class SubscriptionService:
    def __init__(
        self,
        vpn_panel: RemnawaveClient,
        subscriptions: IDBManager,
    ) -> None:
        self._vpn_panel = vpn_panel
        self._subscriptions = subscriptions
        self.logger = logging.getLogger(f"SubscriptionService")
        self.logger.setLevel(logging.DEBUG)
        self.logger.info("SubscriptionService Started")

    async def get(self, tg_id: int) -> SubscriptionDto:
        return await self._subscriptions.get_subscription(tg_id=tg_id)

    async def create_or_renew(
        self,
        tg_id: int,
        expires_at: str | None,
        period: SubscriptionPeriod | None,
        auto_renew: bool,
    ) -> SubscriptionDto:

        self.logger.debug("Here1")
        existing: SubscriptionDto = await self._subscriptions.get_subscription(tg_id=tg_id)

        self.logger.debug("existing")
        self.logger.debug(existing)

        if existing is not None and existing.isActive:
            return await self.renew(existing, expires_at, period, auto_renew)
        self.logger.debug("creating..")
        return await self.create(tg_id, expires_at, period, auto_renew)

    async def renew(
        self,
        existing: SubscriptionDto,
        expires_at: str | None,
        period: SubscriptionPeriod | None,
        auto_renew: bool,
    ) -> SubscriptionDto:

        new_expires = self._resolve_expiry(existing.expireAt, expires_at, period)

        await self._vpn_panel.renew(
            username=str(existing.tgId),
            expires_at=new_expires,
        )
        await self._subscriptions.renew_subscription(
            sub_id=existing.uuid,
            expires_at=new_expires,
            auto_renew=auto_renew
        )
        return await self._subscriptions.get_subscription(existing.tgId)

    async def create(
        self,
        tg_id: int,
        expires_at: str | None,
        period: SubscriptionPeriod | None,
        auto_renew: bool,
    ) -> SubscriptionDto:
        new_expires = self._resolve_expiry(None, expires_at, period)
        # 1. Создаём в панели
        try:
            self.logger.debug("tryoing to create more..")
            user: CreateUserResponseDto = await self._vpn_panel.create(
                username=str(tg_id),
                expire_at=new_expires,
                telegram_id=tg_id
            )
            # 2. Пишем в БД. Если упадёт — компенсируем удалением из панели.
            try:
                dto = await self._subscriptions.add_subscription(
                    tg_id=tg_id,
                    sub_id=user.short_uuid,
                    email=user.email,
                    expires_at=new_expires,
                    auto_renew=auto_renew,
                    total_gb=int(user.traffic_limit_bytes)
                )
                return dto
            except Exception:
                print("error")
                response: bool = await self._vpn_panel.remove(username=str(tg_id))
                if response:
                    raise
                else:
                    self.logger.critical("Ошибка добавления пользователя в БД. ПОЛЬЗОВАТЕЛЬ НЕ УДАЛИЛСЯ С ПАНЕЛИ")
                    raise
        except Exception:
            response: bool = await self._vpn_panel.remove(username=str(tg_id))


    async def delete(self, tg_id:int) -> bool:
        user: SubscriptionDto = await self._subscriptions.get_subscription(tg_id=tg_id)
        await self._vpn_panel.remove(username=str(tg_id))
        try:
            return await self._subscriptions.remove_subscription(user.clientId)
        except Exception:
            self.logger.error("Ошибка удаления погдписки из БД")
            raise

    async def enable(self, tg_id:int) -> bool:
        user: SubscriptionDto = await self._subscriptions.get_subscription(tg_id=tg_id)
        await self._vpn_panel.remove(username=str(tg_id))
        try:
            return await self._subscriptions.toggle_subscription(user.uuid, toggle_aim=True)
        except Exception:
            self.logger.error("Ошибка удаления погдписки из БД")
            raise

    async def disable(self, tg_id: int) -> bool:
        user: SubscriptionDto = await self._subscriptions.get_subscription(tg_id=tg_id)
        await self._vpn_panel.remove(username=str(tg_id))
        try:
            return await self._subscriptions.toggle_subscription(user.uuid, toggle_aim=False)
        except Exception:
            self.logger.error("Ошибка удаления погдписки из БД")
            raise

    async def reset_traffic(self, tg_id: int) -> None:
        try:
            await self._vpn_panel.reset_traffic(username=str(tg_id))
        except Exception:
            raise

    async def is_autorenew(self, tg_id:int) -> bool:
        user: SubscriptionDto = await self._subscriptions.get_subscription(tg_id=tg_id)
        return user.autoRenew

    async def get_expiring_subscriptions(self):
        pass

    def _resolve_expiry(
        self,
        current: datetime | None,
        expires_at: str | None,
        period: SubscriptionPeriod | None,
    ) -> datetime:
        """Единая точка вычисления даты окончания."""
        if expires_at is not None:
            return dt.str_iso_dt(str_datetime=expires_at)
        if period is not None:
            base = current if (current and current > datetime.now()) else datetime.now()
            return base + timedelta(days=period.days)
        raise ValueError("Either expires_at or period must be provided")


    async def get_or_create_client(self, tg_id):
        try:
            client_id = await self._subscriptions.get_client(tg_id=tg_id)
            if client_id is None:
                return await self._subscriptions.add_client(tg_id=tg_id)
            return client_id
        except Exception:
            self.logger.error("Error of creating\getting client")
            raise

    async def get_all_users(self):
        try:
            return await self._subscriptions.get_all_clients_tg()
        except Exception:
            self.logger.error("Error of getting all clients")
            raise

    async def get_all_clients_subscriptions(self) -> dict[str, Any] | None:
        try:
            return await self._subscriptions.get_all_clients_subscriptions()
        except Exception:
            self.logger.error("Error of getting all clients subscriptions")
            raise