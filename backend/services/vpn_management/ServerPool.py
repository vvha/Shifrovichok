import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from backend.services.interfaces import IServerPool, IServerClient, ServerInfo
from backend.services.vpn_management.XUIServerClient import XUIServerClient, SubscriptionPeriod, Subscription


def create_url(domain: str, port: str, route: str):
    return f"https://{domain}:{port}/{route}"


class ServerPool(IServerPool):
    """Пул серверов с балансировкой нагрузки"""
    _instance: IServerPool | None = None


    def __init__(self):
        self.servers: Dict[str, IServerClient] = {}
        self.server_stats: Dict[str, ServerInfo] = {}
        self.logger = logging.getLogger("ServerPool")
        self.logger.setLevel(logging.INFO)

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
            # url = create_url(domain=config["domain"], port=config["port"], route=config["route"])
            client = XUIServerClient(name=name, url=config["url"], bearer=config["api_token"])
            # await client.connect()

            self.servers[name] = client
            self.logger.info(f"Added server: {name}")
        except Exception as e:
            self.logger.error(str(e))
        return True

    async def remove_server(self, name: str) -> bool:
        """Удалить сервер из пула"""
        try:
            if name in self.servers:
                del self.servers[name]
                self.logger.info(f"Removed server: {name}")
                return True
            else:
                return False
        except Exception as e:
            self.logger.error(str(e))
            return False

    async def create_subscription(self, user_id: str, subId: str, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None) -> Subscription | None:
        Subscriptions_array: list[Subscription] = []
        try:
            for name, server in self.servers.items():
                try:
                    Subscriptions_array.append(await server.create_subscription(
                        uid=subId, sub_id=subId, expires_at=expires_at,
                        plan=plan,user_tg_id=user_id
                    ))

                    self.logger.info(f"{name} - key created")
                except Exception as e:
                    self.logger.error(f"{str(e)}")
                    return None
            self.logger.info(f"Subscription created: {Subscriptions_array[0]}")
            return Subscriptions_array[0]
        except Exception as e:
            self.logger.error(str(e))
            return None

    async def renew_subscription(self, subId: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> bool:
        status_array: list[bool] = []
        cur_serv_name: str = ""
        try:
            for name, server in self.servers.items():
                cur_serv_name = name
                status_array.append(await server.renew_subscription(subscription_id=subId, plan=plan, expires_at=expires_at))
            self.logger.info(f"Subscription renewed: {subId}")

            return all(status_array) if status_array else False

        except Exception as e:
            self.logger.error(f"Error renewing on {cur_serv_name}: {str(e)}")
            return False

    async def remove_subscription(self, uid: str) -> bool:
        status: list[bool] = []
        for name, server in self.servers.items():
            try:
                status.append(await server.delete_subscription(subscription_id=uid))
            except Exception as e:
                self.logger.error(f"Error removing from {name}: {str(e)}")
        return all(status)

    async def enable_subscription(self, sub_id: str) -> bool:
        status: list[bool] = []
        for name, server in self.servers.items():
            try:
                status.append(await server.enable_subscription(subscription_id=sub_id))
            except Exception as e:
                self.logger.error(f"Error enabling from {name}: {str(e)}")
        return all(status)

    async def disable_subscription(self, sub_id: str) -> bool:
        status: list[bool] = []
        for name, server in self.servers.items():
            try:
                status.append(await server.disable_subscription(subscription_id=sub_id))
            except Exception as e:
                self.logger.error(f"Error disabling from {name}: {str(e)}")
        return all(status)

    # переработать
    async def get_subscription(self, sub_id: str) -> Subscription:
        Subscription_list: list[Subscription] = list()
        for name, server in self.servers.items():
            Subscription_list.append(await server.get_subscription(sub_id))
        if not Subscription_list:
            self.logger.error(f"Подписка {sub_id} не найдена")
            raise Exception("Ошибка поиска подписки")
        return Subscription_list[0]

    def get_server(self, name: str) -> Optional[IServerClient]:
        """Получить конкретный сервер"""
        try:
            server = self.servers.get(name)
            if server is None:
                raise KeyError(f"No server with name {name}")
        except KeyError as e:
            self.logger.error(str(e))
            return None

    async def get_all_servers(self) -> List[IServerClient]:
        """Получить все серверы"""
        return list(self.servers.values())

    async def _update_stats_if_needed(self):
        """Обновить статистику серверов если нужно"""
        # TODO: Реализовать кэширование и обновление статистики
        pass

