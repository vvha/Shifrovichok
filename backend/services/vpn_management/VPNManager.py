# vpn_manager.py
from typing import Dict, Any, List
import logging
import datetime
from backend.services.vpn_management.factories import ServiceFactory
from backend.services.interfaces import (
    ServerInfo, Subscription, IServerPool, ISubscriptionManager,
    IHealthChecker, IDBManager, SubscriptionPeriod, IVPNManager
)

class VPNManager(IVPNManager):
    """Главный класс для управления VPN серверами"""

    def __init__(self, config: list[dict], db_url: str):
        self._services: Dict[str, Any] = {}
        self._config = config
        self._db_url = db_url
        self.logger = logging.getLogger("VPNManager")
        self.logger.setLevel(logging.DEBUG)

    async def init(self):
        self._services = await ServiceFactory.create_all_services(config=self._config, db_url=self._db_url)
        self.logger.info("Pool created")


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

    async def add_client(self, tg_id):
        client_id = await self.db_manager.add_client(tg_id=tg_id)
        return client_id

    async def get_client(self, tg_id: int) -> int:
        client_id = await self.db_manager.get_client(tg_id=tg_id)
        return client_id

    async def create_subscription(self, user_id: int, sub_id: str, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None) -> dict:
        """Создать подписку для пользователя"""
        subscription: dict = {}
        status: int = 0
        self.logger.debug(f"{expires_at} {plan}")
        if not (expires_at is None or plan is None):
            self.logger.error("plan or expiry_date is not defined")
            raise TypeError(Exception("plan or expiry_date is not defined"))

        subscription = await self.subscription_manager.create_subscription(user_id=str(user_id), sub_id=sub_id,
                                                                           plan=plan, expires_at=expires_at)
        if subscription:
            status = await self.db_manager.add_subscription(tg_id=user_id, sub_id=sub_id, sub_uuid=sub_id,
                                                            plan=plan, expires_at=expires_at)

        if subscription is None:
            self.logger.warning(f"No subscription for client: {user_id} ")
        return subscription

    async def renew_subscription(self, subscription_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> datetime:
        """Продлить подписку"""

        if not (expires_at is None or plan is None):
            self.logger.error("plan or expiry_date is not defined")
            raise TypeError(Exception("plan or expiry_date is not defined"))
        sub_status = await self.subscription_manager.renew_subscription(subscription_id=subscription_id,
                                                                        plan=plan, expires_at=expires_at)
        expiry_date, db_status = await self.db_manager.renew_subscription(sub_id=subscription_id,
                                                                          plan=plan, expires_at=expires_at)
        return expiry_date if (db_status and sub_status) else None

    async def delete_subscription(self, tg_id: int) -> bool:
        sub = await self.db_manager.get_subscription(tg_id=tg_id)
        self.logger.info(f"Got subscription: {sub}")
        db_status = await self.db_manager.remove_subscription(uid=sub["user_id"])
        vpn_status = await self.subscription_manager.remove_subscription(subscription_id=sub["sub_id"])
        self.logger.info(f"DB removing status: {db_status} |  Servers removing status: {vpn_status}")
        return all([db_status, vpn_status])

    async def disable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        return await self.subscription_manager.disable_subscription(subscription_id)

    async def get_user_subscription(self, user_id: int) -> dict:
        """Получить все подписки пользователя со всех серверов"""
        return await self.db_manager.get_subscription_by_user_id(user_id=user_id)

    async def get_subscription(self, tg_id: int) -> Dict[str, Any] | None:
        """Геттер подписки со всех серверов"""
        subscription = await self.db_manager.get_subscription(tg_id=tg_id)
        return subscription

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

    async def get_all_clients_subscriptions(self) -> dict[str, Any] | None:
        result = await self.db_manager.get_all_clients_subscriptions()
        return result if result else None
