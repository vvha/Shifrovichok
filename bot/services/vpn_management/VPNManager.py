# vpn_manager.py
from typing import Dict, Any, List
import logging
import datetime
from bot.services.vpn_management.factories import ServiceFactory
from bot.services.vpn_management.interfaces import (
    ServerInfo, Subscription, IServerPool, ISubscriptionManager,
    IHealthChecker, IDBManager, SubscriptionPeriod, IVPNManager
)


class VPNManager(IVPNManager):
    """Главный класс для управления VPN серверами"""

    def __init__(self, config: dict, db_url: str):
        self._services: Dict[str, Any] = {}
        self._config = config
        self._db_url = db_url
        self.logger = logging.getLogger("VPNManager")

    async def init(self):
        self._services = await ServiceFactory.create_all_services(config=self._config, db_url=self._db_url)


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

    async def create_subscription(self, user_id: int, sub_id: str, plan: SubscriptionPeriod) -> dict:
        """Создать подписку для пользователя"""
        subscription = await self.subscription_manager.create_subscription(user_id=str(user_id), sub_id=sub_id, plan=plan)
        status = await self.db_manager.add_subscription(tg_id=user_id, sub_id=sub_id, sub_uuid=sub_id, expires_at=plan)
        return subscription

    async def renew_subscription(self, subscription_id: str, plan: SubscriptionPeriod) -> datetime:
        """Продлить подписку"""
        sub_status = await self.subscription_manager.renew_subscription(subscription_id=subscription_id, plan=plan)
        expiry_date, db_status = await self.db_manager.renew_subscription(sub_id=subscription_id, expires_at=plan)
        return expiry_date if (db_status and sub_status) else None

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
