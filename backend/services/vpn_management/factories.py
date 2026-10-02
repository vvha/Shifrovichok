# factories.py
from typing import Dict, Any
from backend.services.vpn_management.ServerPool import ServerPool
from backend.services.vpn_management.SubscriptionManager import SubscriptionManager
from backend.services.vpn_management.HealthChecker import HealthChecker
from backend.services.interfaces import IServerPool, ISubscriptionManager, IHealthChecker
from backend.services.database_control.DBManager import DBManager
from backend.services.database_control.models import Base


class ServiceFactory:
    """Фабрика для создания сервисов"""

    @staticmethod
    async def create_server_pool(config: list[dict]) -> IServerPool:
        """Создать пул серверов"""
        server_pool = ServerPool.get_instance()
        for server in config:
            await server_pool.add_server(name=server["name"], clients_config=server)
        return server_pool

    @staticmethod
    async def create_db_manager(db_url: str):
        db_manager = DBManager(db_url=db_url)
        async with db_manager.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        return db_manager

    @staticmethod
    def create_subscription_manager(server_pool: IServerPool) -> ISubscriptionManager:
        """Создать менеджер подписок"""
        return SubscriptionManager(server_pool)

    @staticmethod
    def create_health_checker(server_pool: IServerPool) -> IHealthChecker:
        """Создать проверяльщик здоровья"""
        return HealthChecker(server_pool)


    @staticmethod
    async def create_all_services(config: list[dict], db_url: str) -> Dict[str, Any]:
        """Создать все сервисы с зависимостями"""
        server_pool = await ServiceFactory.create_server_pool(config)
        subscription_manager = ServiceFactory.create_subscription_manager(server_pool)
        health_checker = ServiceFactory.create_health_checker(server_pool)
        db_manager = await ServiceFactory.create_db_manager(db_url)
        return {
            "server_pool": server_pool,
            "subscription_manager": subscription_manager,
            "health_checker": health_checker,
            "db_manager": db_manager
        }
