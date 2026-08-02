# vpn_manager.py
from typing import Dict, Any, List
import logging
import httpx
import datetime
from backend.services.vpn_management.factories import ServiceFactory
from backend.services.interfaces import (
    ServerInfo, Subscription, IServerPool, ISubscriptionManager,
    IHealthChecker, IDBManager, SubscriptionPeriod, IVPNManager
)


class VPNManager(IVPNManager):
    """Главный класс для управления VPN серверами"""

    _instance: IVPNManager = None

    def __init__(self, config: list[dict], db_url: str, bot_url: str):
        self._services: Dict[str, Any] = {}
        self._config = config
        self._db_url = db_url
        self._bot_url = bot_url
        self.logger = logging.getLogger("VPNManager")
        self.logger.setLevel(logging.DEBUG)

        if VPNManager._instance is None:
            VPNManager._instance = self

    async def init(self):
        self._services = await ServiceFactory.create_all_services(config=self._config, db_url=self._db_url)
        self.logger.info("Pool created")

    @staticmethod
    def get_instance():
        return VPNManager._instance

    @property
    def server_pool(self) -> IServerPool:
        return self._services["server_pool"]

    @property
    def subscription_manager(self) -> ISubscriptionManager:
        return self._services["subscription_manager"]

    @property
    def db_manager(self) -> IDBManager:
        return self._services["db_manager"]

    @property
    def health_checker(self) -> IHealthChecker:
        return self._services["health_checker"]

    # ========== УПРАВЛЕНИЕ СЕРВЕРАМИ ==========

    async def add_server(self, name: str, config: Dict[str, Any]) -> bool:
        """Добавить сервер в систему"""
        try:
            await self.server_pool.add_server(name, config)
            return True
        except:
            return False

    async def remove_server(self, name: str):
        """Удалить сервер из системы"""
        await self.server_pool.remove_server(name)

    async def check_all_servers(self) -> Dict[str, ServerInfo]:
        """Опрос всех серверов"""
        return await self.health_checker.check_all_servers()

    async def start_monitoring(self, interval_seconds: int = 60):
        """Запустить мониторинг серверов"""
        await self.health_checker.start_monitoring(interval_seconds)

    # ========== УПРАВЛЕНИЕ ПОДПИСКАМИ ==========

    async def add_client(self, tg_id) -> tuple[int, bool]:
        client_id = await self.db_manager.get_client(tg_id=tg_id)
        is_created = False
        if client_id == 0:
            client_id = await self.db_manager.add_client(tg_id=tg_id)
            is_created = True
        return client_id, is_created

    async def get_client(self, tg_id: int) -> int:
        client_id = await self.db_manager.get_client(tg_id=tg_id)
        return client_id

    async def create_subscription(self, user_id: int, sub_id: str, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None, auto_renew: bool = False) -> Subscription:
        """Создать подписку для пользователя"""
        status: int = 0
        self.logger.debug(f"{expires_at} {plan}")
        if not (expires_at is None or plan is None):
            self.logger.error("plan or expiry_date is not defined")
            raise TypeError(Exception("plan or expiry_date is not defined"))

        subscription = await self.subscription_manager.create_subscription(user_id=str(user_id), sub_id=sub_id,
                                                                           plan=plan, expires_at=expires_at)
        if subscription:
            status = await self.db_manager.add_subscription(tg_id=subscription.tgId, sub_id=subscription.subId,
                                                            sub_uuid=subscription.subId,
                                                            plan=plan, expires_at=expires_at, auto_renew=auto_renew)
        if subscription is None:
            self.logger.warning(f"No subscription for client: {user_id}")
        return subscription

    async def get_subscription(self, tg_id: int = 0, sub_id:str = "") -> Subscription | None:
        """Геттер подписки со всех серверов
        :param sub_id:
        """
        sub = {}
        if tg_id == 0:
            sub = await self.db_manager.get_subscription(sub_id=sub_id)
        else:
            sub = await self.db_manager.get_subscription(tg_id=tg_id)
        if sub:
            sub_obj = Subscription(
                id=sub["id"],
                subId=sub["sub_id"],
                tgId=tg_id,
                created_at=sub["issued_at"],
                expiryTime=sub["expires_at"],
                enable=sub["is_active"],
                updated_at=sub["updated_at"],
                limitIp=0,
                reset=0,
                totalGB=0,
                email="",
                flow="",
                comment=""
            )
            return sub_obj
        else:
            return None

    async def renew_subscription(self, subscription_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None, auto_renew: bool = False) -> Subscription | None:
        """Продлить подписку"""
        db_status: bool = False
        if not (expires_at is None or plan is None):
            self.logger.error("plan or expiry_date is not defined")
            raise TypeError(Exception("plan or expiry_date is not defined"))
        subscription = await self.subscription_manager.renew_subscription(subscription_id=subscription_id,
                                                                          plan=plan, expires_at=expires_at)
        if subscription:
            expiry_date, db_status = await self.db_manager.renew_subscription(
                sub_id=subscription_id, plan=plan, expires_at=expires_at, auto_renew=auto_renew
            )
        return subscription if db_status and subscription else None

    async def delete_subscription(self, tg_id: int) -> bool:
        sub = await self.db_manager.get_subscription(tg_id=tg_id)

        self.logger.info(f"Got subscription: {sub}")

        db_status = await self.db_manager.remove_subscription(uid=sub["user_id"])
        vpn_status = await self.subscription_manager.remove_subscription(subscription_id=sub["sub_id"])

        self.logger.info(f"DB removing status: {db_status} |  Servers removing status: {vpn_status}")

        return all([db_status, vpn_status])

    async def disable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        db_status = await self.db_manager.toggle_subscription(sub_id=subscription_id, toggle_aim=False)
        sp_status = await self.subscription_manager.disable_subscription(subscription_id)
        return db_status and sp_status

    async def enable_subscription(self, subscription_id: str) -> bool:
        """Включить подписку"""
        db_status = await self.db_manager.toggle_subscription(sub_id=subscription_id, toggle_aim=True)
        sp_status = await self.subscription_manager.enable_subscription(subscription_id)
        return db_status and sp_status

    async def get_user_subscription(self, user_id: int) -> dict:
        """Получить все подписки пользователя со всех серверов"""
        return await self.db_manager.get_subscription_by_user_id(user_id=user_id)


    async def get_all_users_id(self) -> list[int]:
        return await self.db_manager.get_all_clients_tg()

    # ========== ДОПОЛНИТЕЛЬНЫЕ МЕТОДЫ ==========

    async def get_server_stats(self) -> Dict[str, Any]:
        """Получить статистику по всем серверам"""
        servers_info = await self.check_all_servers()

        stats = {
            "total_servers": len(servers_info),
            "online_servers": sum(1 for info in servers_info.values()
                                  if info.status.value == "online"),
            "total_clients": sum(info.clients_count for info in servers_info.values()),
            "average_load": sum(info.load for info in servers_info.values()) / len(servers_info),
            "servers": servers_info
        }

        return stats

    async def close(self):
        """Корректное закрытие всех соединений"""
        # TODO: Реализовать закрытие всех соединений
        self.logger.info("VPNManager закрыт")

    async def add_or_update_notified(self, sub_id: int):
        """
            Обновляет записть или добавляет её.
            Обазательна проверка существования подписки в таблице перед вызовом функции
        """
        await self.db_manager.add_or_update_notified(sub_id=sub_id)


    async def get_all_clients_subscriptions(self) -> dict[str, Any] | None:
        result = await self.db_manager.get_all_clients_subscriptions()
        return result if result else None

    async def get_expired_subscriptions(self, days_threshold=3) -> list[Dict]:
        expired = await self.db_manager.get_expired_subscriptions(days=days_threshold)
        return expired

    async def check_last_notify_date(self, sub_id: int) -> datetime:
        last_notify = await self.db_manager.check_last_notify_date(sub_id=sub_id)
        return last_notify if last_notify is not None else None

    async def is_autorenew(self, sub_id: int) -> bool:
        return await self.db_manager.is_autorenew(sub_id=sub_id)

    async def notify(self, data: list[dict]):
        """отсылает оповещение через api"""
        payload_expires = {"clients": list()}
        payload_expired = {"clients": list()}
        self.logger.info(f"data {data}")
        for client in data:
            client_payload = {
                "expires_at": client["expires_at"],
                "days_remaining": client["days_remaining"],
                "client_id": client["tg_id"]
            }
            if client["days_remaining"] == 0:
                payload_expired["clients"].append(client_payload)
            else:
                payload_expires["clients"].append(client_payload)
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url=f"{self._bot_url}/expires", json=payload_expires)
            response = await client.post(url=f"{self._bot_url}/expired", json=payload_expired)
        for expired in payload_expired["clients"]:
            self.logger.info(expired)
            sub = await self.get_subscription(tg_id=expired["client_id"])
            await self.disable_subscription(sub.subId)

    async def toggle_autorenew(self, sub_id: int, state: bool) -> bool:
        res = await self.db_manager.toggle_autorenew(sub_id=sub_id, state=state)
        return res