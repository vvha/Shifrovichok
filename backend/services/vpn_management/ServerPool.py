import logging
from datetime import datetime
from typing import Dict, List, Optional, Any

from backend.Config import Config
from backend.services.interfaces import IServerPool, IServerClient, ServerInfo, TrafficInfo
from backend.services.vpn_management.XUIServerClient import XUIServerClient, SubscriptionPeriod, Subscription


def create_url(domain: str, port: str, route: str):
    return f"https://{domain}:{port}/{route}"

config: Config = Config()

class ServerPool(IServerPool):
    """Пул серверов с балансировкой нагрузки"""
    _instance: IServerPool | None = None


    def __init__(self):
        self.servers: Dict[str, IServerClient] = {}
        self.server_stats: Dict[str, ServerInfo] = {}
        self.logger = logging.getLogger("ServerPool")
        self.logger.setLevel(logging.INFO)
        self.servers_with_traffic_limit = config.SERVERS_WITH_LIMIT_LIST

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = ServerPool()
        return cls._instance

    async def add_server(self, name: str, clients_config: Dict[str, Any]) -> bool:
        """Добавить сервер в пул"""
        try:
            if name in self.servers:
                raise ValueError(f"Server {name} already exists")
            client = XUIServerClient(name=name, url=clients_config["url"], bearer=clients_config["api_token"])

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

    async def create_subscription(self, user_id: str, subId: str, expiry_time: int, totalGB: int) -> Subscription | None:
        Subscriptions_array: list[Subscription] = []
        try:
            for name, server in self.servers.items():
                try:
                    sub = await server.create_subscription(
                        uid=subId, sub_id=subId, expiry_time=expiry_time, user_tg_id=user_id,
                        totalGB=totalGB
                    )
                    Subscriptions_array.append(sub)

                    self.logger.info(f"{name} - key created")
                except Exception as e:
                    self.logger.error(f"{str(e)}")
                    return Subscriptions_array[0]
            self.logger.info(f"Subscription created: {Subscriptions_array[0]}")
            return Subscriptions_array[0]
        except Exception as e:
            self.logger.error(str(e))
            return None

    async def renew_subscription(self, subId: str, traffic_by_sub: int, traffic_extended: int, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> TrafficInfo:
        status_array: list[bool] = []
        cur_serv_name: str = ""
        traffic_info = TrafficInfo(0, 0)
        try:
            for name, server in self.servers.items():
                cur_serv_name = name
                kwargs = {
                    "subscription_id": subId,
                    "plan": plan,
                    "expires_at": expires_at
                }
                if name in self.servers_with_traffic_limit:
                    kwargs["traffic_extended"] = traffic_extended
                    kwargs["traffic_by_sub"] = traffic_by_sub
                response = await server.renew_subscription(**kwargs)
                if isinstance(response, TrafficInfo):
                    traffic_info = response
                else:
                    status_array.append(response)
            self.logger.info(f"Subscription renewed: {subId}")
            return traffic_info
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

    async def increase_traffic(self, email: str, total_bytes: int) -> int | None:
        """
        Увеличить трафик пользователя на всех серверах, где это поддерживается.

        Метод проходит по всем доступным серверам, проверяет, есть ли у них
        поддержка изменения лимита трафика, и применяет новые значения.

        Args:
            email (str): Email пользователя, которому нужно увеличить трафик.
            total_bytes (int): Новое общее значение трафика в гигабайтах,
                которое будет установлено для пользователя.

        Returns:
            int | None:
                - Успех: новое значение трафика (в ГБ) на первом успешно обновлённом сервере
                - Ошибка: None, если не удалось обновить трафик ни на одном сервере

        Raises:
            Exception: В случае критической ошибки (логируется, но не пробрасывается наружу)

        Note:
            - Метод обновляет только серверы из списка `self.servers_with_traffic_limit`
            - Обновление считается успешным, если хотя бы один сервер вернул новое значение
            - Возвращается значение с первого успешно обновлённого сервера
            - В случае ошибки на одном из серверов, остальные продолжают обрабатываться


        Logging:
            - Warning: Если не удалось обновить трафик на конкретном сервере
            - Error: Если не удалось обновить трафик ни на одном сервере
        """
        try:
            total_list: list[int] = []
            for name, server in self.servers.items():
                if name in self.servers_with_traffic_limit:
                    total = await server.increase_traffic(email, total_bytes)
                    if total:
                        total_list.append(total)
                    else:
                        self.logger.warning(f"Error traffic increasing on {name} with user {email}")

            if not total_list:
                raise Exception(f"Error traffic increasing on all servers with user {email}")
            return total_list[0]

        except Exception as e:
            self.logger.error(str(e))
            return None

    async def set_traffic(self, email: str, total_bytes: int) -> bool:
        try:
            status_list: list[int] = []
            for name, server in self.servers.items():
                if name in self.servers_with_traffic_limit:
                    status = await server.set_traffic(email, total_bytes)
                    if status:
                        status_list.append(status)
                    else:
                        self.logger.warning(f"Error traffic increasing on {name} with user {email}")

            if not status_list:
                raise Exception(f"Error traffic increasing on all servers with user {email}")
            return True

        except Exception as e:
            self.logger.error(str(e))
            return False

    async def get_used_traffic(self, email: str) -> int:
        try:
            used_traffic = 0
            for name, server in self.servers.items():
                if name in self.servers_with_traffic_limit:
                    sub = await server.get_subscription(subscription_id=email)
                    if sub:
                        used_traffic = used_traffic + sub.usedTraffic

            return used_traffic
        except Exception as e:
            self.logger.error(str(e))
            return 0