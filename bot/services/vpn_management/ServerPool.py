from typing import Dict, List, Optional, Any
import logging
from bot.services.vpn_management.interfaces import IServerPool, IServerClient, ServerInfo
from bot.services.vpn_management.XUIServerClient import XUIServerClient, SubscriptionPeriod, Subscription


def create_url(domain: str, port: str, route: str):
    return f"https://{domain}:{port}/{route}"


class ServerPool(IServerPool):
    """Пул серверов с балансировкой нагрузки"""
    _instance: IServerPool | None = None


    def __init__(self):
        self.servers: Dict[str, IServerClient] = {}
        self.server_stats: Dict[str, ServerInfo] = {}
        self.logger = logging.getLogger("ServerPool")

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = ServerPool()
        return cls._instance

    async def add_server(self, name: str,  config: Dict[str, Any]) -> bool:
        """Добавить сервер в пул"""
        try:
            if name in self.servers:
                raise ValueError(f"Server {name} already exists")
            url = create_url(domain=config["domain"], port=config["port"], route=config["route"])
            client = XUIServerClient(name=name, url=url, password=config["password"], login=config["login"],
                                     inbound_ids=config["inbound_ids"])
            await client.connect()

            self.servers[name] = client
            self.logger.info(f"Added server: {name}")
        except Exception as e:
            self.logger.error(str(e))
        return True

    async def remove_server(self, name: str) -> bool:
        """Удалить сервер из пула"""
        try:
            if name in self.servers:
                await self.servers[name].disconnect()
                del self.servers[name]
                self.logger.info(f"Removed server: {name}")
                return True
            else:
                return False
        except Exception as e:
            self.logger.error(str(e))
            return False

    async def create_subscription(self, user_id: str, subId: str, plan: SubscriptionPeriod) -> Subscription | None:
        Subscriptions_array: list[Subscription] = []
        try:
            for name, server in self.servers.items():
                Subscriptions_array.extend(await server.create_subscription(uid=user_id, sub_id=subId, plan=plan))
            return Subscriptions_array[0]
        except Exception as e:
            print(e)
            return None

    async def renew_subscription(self, subId: str, plan: SubscriptionPeriod) -> bool:
        status: list[bool] = []
        for name, server in self.servers.items():
             status.append(await server.renew_subscription(subscription_id=subId, period=plan))
        return all(status)


    async def remove_subscription(self, uid: str) -> bool:
        status: list[bool] = []
        for name, server in self.servers.items():
            status.append(await server.delete_subscription(uid=uid))
        return all(status)

    async def get_subscription(self, sub_id: str) -> list[Subscription]:
        Subscription_list: list[Subscription] = list()
        for name, server in self.servers.items():
            Subscription_list.extend(await server.get_subscription(sub_id))
        if not Subscription_list:
            self.logger.error(f"Подписка {sub_id} не найдена")
            raise Exception("Ошибка поиска подписки")
        return Subscription_list

    async def get_server(self, name: str) -> Optional[IServerClient]:
        """Получить конкретный сервер"""
        return self.servers.get(name)

    async def get_all_servers(self) -> List[IServerClient]:
        """Получить все серверы"""
        return list(self.servers.values())

    async def _update_stats_if_needed(self):
        """Обновить статистику серверов если нужно"""
        # TODO: Реализовать кэширование и обновление статистики
        pass
