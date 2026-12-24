# application/subscription_service.py
import logging
from datetime import timedelta, datetime, timezone
from typing import Any, List, Optional

from backend.services.TgBot import TgBot, Client
from backend.services.interfaces import SubscriptionPeriod, SubscriptionDto, IDBManager, ExpiringSubscriptionDto, \
    DeviceDto, DevicesListDto, SubscriptionStatus
from backend.services.vpn_management.RemnawaveClient import RemnawaveClient
from backend.utils import dt


class SubscriptionService:
    def __init__(
        self,
        vpn_panel: RemnawaveClient,
        subscriptions: IDBManager,
        tg_bot: TgBot
    ) -> None:
        self._vpn_panel = vpn_panel
        self._subscriptions = subscriptions
        self._tg_bot = tg_bot
        self.logger = logging.getLogger(f"SubscriptionService")
        self.logger.setLevel(logging.DEBUG)
        self.logger.info("SubscriptionService Started")

    async def get(
        self, client_id: int | None = None, tg_id: int | None = None, sub_id: str | None = None,
    ) -> SubscriptionDto | None:
        return await self._subscriptions.get_subscription(client_id=client_id, tg_id=tg_id, sub_id=sub_id)

    async def create_or_renew(
        self,
        client_id: int,
        expires_at: str | None,
        period: SubscriptionPeriod | None,
        auto_renew: bool,
    ) -> SubscriptionDto:

        existing: SubscriptionDto = await self.get(client_id=client_id)

        if existing is None:
            return await self.create(client_id, expires_at, period, auto_renew, total_gb=536870912000)
        return await self.extend(existing, expires_at, period, auto_renew)

    async def extend(
        self,
        existing: SubscriptionDto,
        expires_at: str | None,
        period: SubscriptionPeriod | None,
        auto_renew: bool,
    ) -> SubscriptionDto:
        """Продлевает существующую подписку. Отключённая остаётся отключённой."""
        if existing.isActive:
            return await self.renew(existing, expires_at, period, auto_renew)
        return await self._extend_disabled(existing, expires_at, period)

    async def _extend_disabled(
        self,
        existing: SubscriptionDto,
        expires_at: str | None,
        period: SubscriptionPeriod | None,
    ) -> SubscriptionDto:
        """
        Продлевает срок заблокированной подписки, не снимая блокировку:
        оплаченное время не теряется, а разблокировать решает администратор.
        """
        new_expires = self._resolve_expiry(existing.expireAt, expires_at, period)
        await self._vpn_panel.update(
            username=existing.username,
            expireAt=new_expires,
            status=SubscriptionStatus.DISABLED,
        )
        await self._subscriptions.set_subscription_expiry(existing.uuid, new_expires)
        return await self._subscriptions.get_subscription(client_id=existing.clientId)

    async def renew(
        self,
        existing: SubscriptionDto,
        expires_at: str | None,
        period: SubscriptionPeriod | None,
        auto_renew: bool,
    ) -> SubscriptionDto:

        new_expires = self._resolve_expiry(existing.expireAt, expires_at, period)
        self.logger.debug(f"new_expires {new_expires}")
        await self._vpn_panel.renew(
            username=existing.username,
            expires_at=new_expires,
        )

        await self._subscriptions.renew_subscription(
            sub_id=existing.uuid,
            expires_at=new_expires,
            auto_renew=auto_renew
        )
        return await self._subscriptions.get_subscription(client_id=existing.clientId)

    async def create(
        self,
        client_id: int,
        expires_at: str | None,
        period: SubscriptionPeriod | None,
        auto_renew: bool,
        total_gb: int
    ) -> SubscriptionDto | None:
        new_expires = self._resolve_expiry(None, expires_at, period)
        account = await self._subscriptions.get_account(client_id=client_id)
        if account is None:
            raise ValueError(f"Клиент {client_id} не найден")
        # 1. Создаём в панели. Если не получилось, ничего не удаляем:
        # пользователь мог существовать там и до этого вызова.
        user = await self._vpn_panel.create(
            username=account.panelUsername,
            expire_at=new_expires,
            telegram_id=account.tgId,
            traffic_limit_bytes=total_gb
        )
        # 2. Пишем в БД. Если не записалось - компенсируем удалением только что созданного.
        try:
            dto = await self._subscriptions.add_subscription(
                client_id=client_id,
                sub_id=user.shortUuid,
                email=user.shortUuid,
                expires_at=user.expireAt,
                auto_renew=auto_renew,
                total_gb=total_gb
            )
            if dto is None:
                raise RuntimeError(f"Не удалось сохранить подписку client_id={client_id}")
            return dto
        except Exception:
            try:
                await self._vpn_panel.remove(username=account.panelUsername)
            except Exception:
                self.logger.critical(f"Ошибка добавления в БД. ПОЛЬЗОВАТЕЛЬ {account.panelUsername} НЕ УДАЛИЛСЯ С ПАНЕЛИ")
            raise

    async def set_panel_telegram(self, client_id: int) -> None:
        """После привязки Telegram сообщает его панели (для её уведомлений)."""
        sub = await self.get(client_id=client_id)
        if sub is None or sub.tgId is None:
            return
        try:
            await self._vpn_panel.update(username=sub.username, telegramId=sub.tgId)
        except Exception:
            self.logger.exception(f"Не удалось передать панели Telegram клиента {client_id}")

    async def grant_bonus_days(self, client_id: int, days: int) -> bool:
        """Начисляет бонусные дни. False - подписка заблокирована, бонус остаётся ждать."""
        existing: SubscriptionDto = await self.get(client_id=client_id)
        now = datetime.now(timezone.utc)

        if existing is None:
            # Подписки нет - создаём на бонусные дни
            await self.create(
                client_id, (now + timedelta(days=days)).isoformat(), None,
                auto_renew=False, total_gb=536870912000,
            )
            return True
        if not existing.isActive:
            return False

        expires_at = max(existing.expireAt, now) + timedelta(days=days)
        await self._vpn_panel.renew(username=existing.username, expires_at=expires_at)
        await self._subscriptions.set_subscription_expiry(existing.uuid, expires_at)
        return True

    async def delete(self, client_id: int) -> bool:
        user: SubscriptionDto = await self.get(client_id=client_id)
        await self._vpn_panel.remove(username=user.username)
        try:
            return await self._subscriptions.remove_subscription(client_id)
        except Exception:
            self.logger.error("Ошибка удаления подписки из БД")
            raise

    async def enable(self, client_id: int) -> bool:
        user: SubscriptionDto = await self.get(client_id=client_id)
        await self._vpn_panel.enable(username=user.username)
        try:
            return await self._subscriptions.toggle_subscription(user.uuid, toggle_aim=True)
        except Exception:
            self.logger.error("Ошибка активации подписки в БД")
            raise

    async def disable(self, client_id: int) -> bool:
        user: SubscriptionDto = await self.get(client_id=client_id)
        await self._vpn_panel.disable(username=user.username)
        try:
            return await self._subscriptions.toggle_subscription(user.uuid, toggle_aim=False)
        except Exception:
            self.logger.error("Ошибка блокировки подписки в БД")
            raise

    async def reset_traffic(self, client_id: int) -> None:
        user: SubscriptionDto = await self.get(client_id=client_id)
        await self._vpn_panel.reset_traffic(username=user.username)

    async def is_autorenew(self, client_id: int) -> bool:
        user: SubscriptionDto = await self.get(client_id=client_id)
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
        self.logger.debug(f"current expires_at: {current}"
                          f"\texpires_at: {expires_at}"
                          f"\tperiod: {period}")
        if expires_at is not None:
            return dt.str_iso_dt(str_datetime=expires_at)
        if period is not None:
            base = current if (current and current > datetime.now(timezone.utc)) else datetime.now(timezone.utc)
            return base + timedelta(days=period.days)
        raise ValueError("Either expires_at or period must be provided")


    async def get_or_create_client(self, tg_id):
        try:
            client_id = await self._subscriptions.get_client(tg_id=tg_id)
            if client_id is None:
                return await self._subscriptions.add_client(tg_id=tg_id)
            return client_id
        except Exception:
            self.logger.error("Error of creating\\getting client")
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
        except Exception as e:
            self.logger.error("Error of getting all clients subscriptions")

    async def get_expired_subscriptions(self, days_threshold: int) -> List[ExpiringSubscriptionDto]:
        try:
            subscriptions: List[ExpiringSubscriptionDto] = await self._subscriptions.get_expired_subscriptions(days_threshold)
            return subscriptions
        except Exception:
            self.logger.error("Error of getting expired subscriptions")
            raise Exception("Error of getting expired subscriptions")

    async def check_last_notify_date(self, sub_id: int):
        """
        :param sub_id: int
        :return: bool
        """
        try:
            notification = await self._subscriptions.check_last_notify_date(sub_id=sub_id)
            return notification
        except Exception as e:
            self.logger.error(f"Error of Getting last notify date: {e}")
            raise Exception("Error of Getting last notify date")

    async def mark_notified(self, sub_id: int):

        try:
            notification = await self._subscriptions.mark_notified(sub_id=sub_id)
            return notification
        except Exception as e:
            self.logger.error(f"Error of Updating last notify date: {e}")
            raise Exception("Error of Updating last notify date")

    async def mark_notified_many(self, sub_ids: list[int], when: datetime | None) -> int:
        try:
            return await self._subscriptions.mark_notified_many(sub_ids=sub_ids, when=when)
        except Exception as e:
            self.logger.error(f"Error of Updating last notify date: {e}")
            raise Exception("Error of Updating list last notify date")

# ========================================================================
# ==                         Для Работы с HWID                        ==
# ========================================================================

    async def get_devices(self, username: str) -> DevicesListDto:
        try:
            return await self._vpn_panel.get_devices(username=username)
        except Exception as e:
            self.logger.error(f"Error of Getting devices list : {e}")
            raise Exception("Error of Getting devices list")

    async def revoke_device(self, username: str, hwid: str) -> DevicesListDto:
        try:
            return await self._vpn_panel.revoke_device(username=username, hwid=hwid)
        except Exception as e:
            self.logger.error(f"Error of Revoking device : {e}")
            raise Exception("Error of Revoking device list")

# ========================================================================
# ==                             Уведомления                            ==
# ========================================================================

    async def updated_last_notified(self, sub: ExpiringSubscriptionDto):
        pass

# ========================================================================
# ==                         Для общения с ботом                        ==
# ========================================================================

    async def notify(self, sub: Optional[ExpiringSubscriptionDto, Client]) -> bool:
        try:
            if sub.tgId is None:  # вход только по email: писать в Telegram некуда
                return False
            client: list[Client] = []
            match sub:
                case ExpiringSubscriptionDto():
                    client: list[Client] = [Client(expireAt=sub.expireAt, tgId=sub.tgId)]

                case Client():
                    client: list[Client] = [Client(expireAt=sub.expireAt, tgId=sub.tgId)]

            return await self._tg_bot.send_expires(client)
        except Exception as e:
            return False

    async def notify_many(self, subs: list[ExpiringSubscriptionDto]) -> bool:
        try:
            clients: list[Client] = [Client(expireAt=sub.expireAt, tgId=sub.tgId) for sub in subs if sub.tgId is not None]
            return await self._tg_bot.send_expires(clients)
        except Exception as e:
            return False