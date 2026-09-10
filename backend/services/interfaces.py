from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod



class ServerStatus(Enum):
    """Статус сервера"""
    ONLINE = "online"
    OFFLINE = "offline"
    ERROR = "error"


class SubscriptionStatus(Enum):
    """Статус подписки"""
    ACTIVE = "active"
    EXPIRED = "expired"
    DISABLED = "disabled"
    PENDING = "pending"


class SubscriptionPeriod(str, Enum):

    MONTH_1 = "MONTH_1"
    MONTH_3 = "MONTH_3"
    MONTH_6 = "MONTH_6"

    WEEKS_1 = "WEEKS_1"
    WEEKS_2 = "WEEKS_2"
    WEEKS_3 = "WEEKS_3"

    DAYS_3 = "DAYS_3"
    DAYS_2 = "DAYS_2"
    DAYS_1 = "DAYS_1"

    @property
    def days(self) -> int:
        config = {
            "MONTH_6": ("MONTH", 6),
            "MONTH_3": ("MONTH", 3),
            "MONTH_1": ("MONTH", 1),
            "WEEKS_3": ("WEEKS", 3),
            "WEEKS_2": ("WEEKS", 2),
            "WEEKS_1": ("WEEKS", 1),
            "DAYS_3": ("DAYS", 3),
            "DAYS_2": ("DAYS", 2),
            "DAYS_1": ("DAYS", 1),
        }

        unit, value = config[self.name]  # Используем self.name вместо self.value
        if unit == "MONTH":
            return value * 30
        elif unit == "WEEKS":
            return value * 7
        else:  # DAYS
            return value

@dataclass
class TrafficInfo:

    traffic_by_sub: int
    traffic_extended: int


@dataclass
class ServerInfo:
    """Информация о сервере"""
    name: str
    url: str
    status: ServerStatus
    uptime: float
    load: float
    clients_count: int
    last_check: datetime


def default_factory(param):
    pass


@dataclass
class Subscription:
    email: str
    id: int = 0
    subId: str = ""
    uuid: str = ""
    password: str = ""
    auth: str = ""
    flow: str = ""
    security: str = ""
    privateKey: str = ""
    publicKey: str = ""
    allowedIPs: list[str] = field(default_factory=list)
    preSharedKey: str = ""
    keepAlive: int = 0
    secret: str = ""
    adTag: str = ""
    limitIp: int = 0
    totalGB: int = 0
    expiryTime: int = 0
    enable: bool = True
    tgId: int = 0
    group: str = ""
    comment: str = ""
    reset: int = 0
    createdAt: int = 0
    updatedAt: int = 0
    reverse: Any = None

    externalLinks: list = None
    inboundIds: list[int] = None
    usedTraffic: int = 0

    def __post_init__(self):
        if self.externalLinks is None:
            self.externalLinks = []

        if self.inboundIds is None:
            self.inboundIds = []

    def to_xui(self) -> dict:
        return {
            "email": self.email,
            "subId": self.subId,
            "uuid": self.uuid,
            "password": self.password,
            "auth": self.auth,
            "flow": self.flow,
            "security": self.security,
            "privateKey": self.privateKey,
            "publicKey": self.publicKey,
            "allowedIPs": self.allowedIPs,
            "preSharedKey": self.preSharedKey,
            "keepAlive": self.keepAlive,
            "secret": self.secret,
            "adTag": self.adTag,
            "limitIp": self.limitIp,
            "totalGB": self.totalGB,
            "expiryTime": self.expiryTime,
            "enable": self.enable,
            "tgId": self.tgId,
            "group": self.group,
            "comment": self.comment,
            "reset": self.reset,
            "createdAt": self.createdAt,
            "updatedAt": self.updatedAt,
            "reverse": self.reverse,
        }

    @classmethod
    def from_xui(cls, data: dict) -> "Subscription":
        client = data["client"].copy()
        client.pop("id", None)
        res = cls(
            **client,
            externalLinks=data.get("externalLinks", []),
            inboundIds=data.get("inboundIds", []),
            usedTraffic=data.get("usedTraffic", 0),
        )
        allowedIPs = data.get("allowedIPs", [])
        res.allowedIPs = allowedIPs if allowedIPs else []
        return res


@dataclass
class SubscriptionUpdate:
    email: str
    subId: str | None = None
    uuid: str | None = None

    password: str | None = None
    auth: str | None = None
    flow: str | None = None
    security: str | None = None

    privateKey: str | None = None
    publicKey: str | None = None
    allowedIPs: list[str] | None = None
    preSharedKey: str | None = None

    keepAlive: int | None = None
    secret: str | None = None
    adTag: str | None = None
    limitIp: int | None = None

    totalGB: int | None = None
    expiryTime: int | None = None
    enable: bool | None = None
    tgId: int | None = None

    group: str | None = None
    comment: str | None = None
    reset: int | None = None

    reverse: Any = None

    externalLinks: list[Any] | None = None
    inboundIds: list[int] | None = None


    usedTraffic: int | None = None

# ========== ИНТЕРФЕЙСЫ ==========

class IServerClient(ABC):
    """Интерфейс клиента для работы с 3x-ui API"""


    @abstractmethod
    async def get_server_info(self) -> ServerInfo:
        """Получить информацию о сервере"""
        pass

    @abstractmethod
    async def create_subscription(self, uid: str, sub_id: str, expiry_time: int, totalGB: int, user_tg_id: str = "", protocol: str = "vless",
                                  remark: str = "") -> Subscription | None:
        """Создать подписку на сервере"""
        pass

    @abstractmethod
    async def get_subscription(self, subscription_id: str = "", tg_id=0) -> Subscription | None:
        """Получить подписку по ID"""
        pass

    @abstractmethod
    async def update_subscription(self, url: str, new_subscription: Subscription | SubscriptionUpdate, patch: bool = True) -> bool:
        """Обновить подписку"""
        pass

    @abstractmethod
    async def renew_subscription(self, subscription_id: str,  traffic_by_sub: int = 0, traffic_extended: int = 0,
                                 expires_at: datetime = None, plan: SubscriptionPeriod = None) -> TrafficInfo | bool:
        pass

    @abstractmethod
    async def disable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        pass

    @abstractmethod
    async def enable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        pass


    @abstractmethod
    async def delete_subscription(self, subscription_id: str) -> bool:
        pass

    @abstractmethod
    async def attach(self, uid: str, inbounds: list[int]) -> bool:
        pass

    @abstractmethod
    async def attach_bulk(self, uidAr: list[str], inbounds: list[int]) -> bool:
        pass

    @abstractmethod
    async def detach(self, uid: str, inbounds: list[int]) -> bool:
        pass

    @abstractmethod
    async def detach_bulk(self, uidAr: list[str], inbounds: list[int]) -> bool:
        pass

    @abstractmethod
    async def reset_traffic(self, email:str) -> bool:
        pass

    @abstractmethod
    async def increase_traffic(self, uid: str, amount: int) -> int | None:

        """

        :param uid:
        :param amount:
        :return: new_total traffic
        """
        pass

    @abstractmethod
    async def set_traffic(self, email: str, total_bytes: int) -> bool:
        """

        :param email:
        :param total_bytes:
        :return: is_success
        """
        pass


class IServerPool(ABC):
    """Интерфейс пула серверов"""


    @abstractmethod
    async def create_subscription(self, user_id: str, subId: str, expiry_time: int, totalGB: int) -> Subscription | None:
        pass

    @abstractmethod
    async def get_subscription(self, sub_id: str) -> Subscription:
        pass

    @abstractmethod
    async def renew_subscription(self, subId: str, traffic_by_sub: int, traffic_extended: int, expires_at: datetime | None = None,
                                 plan: SubscriptionPeriod | None = None) -> TrafficInfo:
        pass

    @abstractmethod
    async def remove_subscription(self, uid: str) -> bool:
        pass

    @abstractmethod
    async def disable_subscription(self, sub_id: str) -> bool:
        pass

    @abstractmethod
    async def enable_subscription(self, sub_id: str) -> bool:
        pass

    @abstractmethod
    async def add_server(self, name: str, clients_config: Dict[str, Any]) -> None:
        """Добавить сервер в пул"""
        pass

    @abstractmethod
    async def remove_server(self, name: str) -> None:
        """Удалить сервер из пула"""
        pass

    @abstractmethod
    def get_server(self, name: str) -> IServerClient:
        """Получить конкретный сервер"""
        pass

    @abstractmethod
    async def get_all_servers(self) -> List[IServerClient]:
        """Получить все серверы"""
        pass

    @abstractmethod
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
        pass

    @abstractmethod
    async def set_traffic(self, email: str, total_bytes: int):
        pass

    @abstractmethod
    async def get_used_traffic(self, email: str) -> int:
        pass


class ISubscriptionManager(ABC):
    """Интерфейс менеджера подписок"""

    @abstractmethod
    async def create_subscription(self, user_id: str, sub_id: str, totalGB: int, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None) ->  tuple[Subscription, int] | None:
        """Создать подписку на оптимальном сервере"""
        pass

    @abstractmethod
    async def renew_subscription(self, subscription_id: str, traffic_by_sub: int, traffic_extended: int, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> TrafficInfo | bool:
        """Продлить подписку"""
        pass

    @abstractmethod
    async def remove_subscription(self, subscription_id: str) -> bool:
        """Удалить подписку"""
        pass

    @abstractmethod
    async def disable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        pass

    @abstractmethod
    async def enable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        pass

    @abstractmethod
    async def get_user_subscriptions(self, user_id: int) -> List[Subscription]:
        """Получить все подписки пользователя со всех серверов"""
        pass

    @abstractmethod
    async def get_subscription(self, subscription_id: str) -> Subscription:
        """Получить подписку по ID (ищет на всех серверах)"""
        pass

    @abstractmethod
    async def change_traffic(self, uid: str, add_gb: int) -> bool:
        pass


    @abstractmethod
    async def attach(self, uid: str, inbounds: list[int], server_name:str) -> bool:
        pass

    @abstractmethod
    async def attach_bulk(self, uidAr: list[str], inbounds: list[int], server_name:str) -> bool:
        pass

    @abstractmethod
    async def detach(self, uid: str, inbounds: list[int], server_name:str) -> bool:
        pass

    @abstractmethod
    async def detach_bulk(self, uidAr: list[str], inbounds: list[int], server_name:str) -> bool:
        pass

    @abstractmethod
    async def increase_traffic(self, email: str, total: int) -> int | None:
        """
        increasing traffic limit on total bytes
        :param email:
        :param total:
        :return: int(new totalGB) (in bytes)
        """
        pass

    @abstractmethod
    async def set_traffic(self, email: str, total: int) -> bool:
        """
        set traffic limit on total bytes
        :param email:
        :param total:
        :return: int(new totalGB) (in bytes)
        """
        pass

    @abstractmethod
    async def get_used_traffic(self, email: str) -> int:
        pass

class IHealthChecker(ABC):
    """Интерфейс для проверки здоровья серверов"""

    @abstractmethod
    async def check_all_servers(self) -> Dict[str, ServerInfo]:
        """Проверить все серверы в пуле"""
        pass

    @abstractmethod
    async def check_server(self, name: str) -> ServerInfo:
        """Проверить конкретный сервер"""
        pass

    @abstractmethod
    async def start_monitoring(self, interval_seconds: int) -> None:
        """Запустить мониторинг серверов"""
        pass


class IDBManager(ABC):

    @abstractmethod
    async def add_client(self, tg_id: int) -> int:
        """Добавляет нового клиента по tg_id, возвращает client.id"""
        pass

    @abstractmethod
    async def get_client(self, tg_id: int = None, client_id: int = None) -> int:
        """Получить клиента по TG ID или внутреннему ID."""
        pass

    @abstractmethod
    async def add_subscription(self, tg_id: int, sub_id: str, email: str, expires_at: datetime = None,
                               plan: SubscriptionPeriod = None, auto_renew: bool = False, total_gb: int = 21474836480) -> int:
        """Добавляет подписку и возвращает subscription.id"""
        pass

    @abstractmethod
    async def get_subscription(self, tg_id: int = 0, sub_id: str = "") -> Dict[str, datetime | str | int | bool] | None:
        """Вытаскиевает subscription подписки по тг id
        :param tg_id:
        :param sub_id:
        """
        pass

    @abstractmethod
    async def renew_subscription(
            self, sub_id: str, total_gb: int, extended_gb: int, expires_at: datetime = None,
            plan: SubscriptionPeriod = None, auto_renew: bool = False
    ) -> tuple[datetime | None, bool]:
        """Продлевает все подписки пользователя"""
        pass

    @abstractmethod
    async def remove_subscription(self, uid: int) -> bool:
        """Удаляет все подписки пользователя"""
        pass

    @abstractmethod
    async def get_subscription_by_user_id(self, user_id: int) -> dict | None:
        """Возвращает данные подписки пользователя"""
        pass

    @abstractmethod
    async def get_expired_subscriptions(self, days: int = 3) -> List[Dict]:
        """
        Возвращает подписки, которые:
        - уже истекли
        - или истекают в ближайшие N дней
        """
        pass

    @abstractmethod
    async def toggle_subscription(self, sub_id: str, toggle_aim: bool,uid: int = 0) -> bool:
        pass

    @abstractmethod
    async def get_all_clients_tg(self) -> list[int]:
        pass

    @abstractmethod
    async def get_all_clients_subscriptions(self) -> list[dict[str, Any]] | None:
        """ For summary in general """
        pass

    @abstractmethod
    async def check_last_notify_date(self, sub_id: int) -> datetime:
        """

        :param sub_uid:
        :return:
        """
        pass

    @abstractmethod
    async def is_autorenew(self, sub_id: int) -> bool:
        pass

    @abstractmethod
    async def toggle_autorenew(self, sub_id: int, state: bool) -> bool:
        pass

    @abstractmethod
    async def add_or_update_notified(self, sub_id: int):
        """
        Обновляет записть или добавляет её.
        Обазательна проверка существования подписки в таблице перед вызовом функции
        """
        pass

    @abstractmethod
    async def increaseTraffic(self, email: str, extended_gb: int) -> bool:
        """

        :param email:
        :param extended_gb:
        :return: bool
        """
        pass

    @abstractmethod
    async def setTraffic(self, email: str, total_gb: int) -> bool:
        """

        :param email:
        :param total_gb:
        :return: bool
        """
        pass

class IVPNManager(ABC):

    @abstractmethod
    async def add_server(self, name: str, config: Dict[str, Any]) -> bool:
        pass

    @abstractmethod
    async def remove_server(self, name: str):
        """Удалить сервер из системы"""
        pass

    @abstractmethod
    async def add_client(self, tg_id: int) -> tuple[int, bool]:
        """ Возвращает id клиента в БД"""
        pass

    @abstractmethod
    async def get_client(self, tg_id) -> int:
        pass

    @abstractmethod
    async def create_subscription(self, user_id: int, sub_id: str, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None,
                                  auto_renew: bool = False) -> Subscription | None:
        """ Создаёт подписку прикрепляя её к пользователю\n
            :return:
            Subscription: - data struct
        """
        pass

    @abstractmethod
    async def renew_subscription(self, subscription_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None,
                                 auto_renew: bool = False) -> bool:
        """ Обновляет время подписки\n

            :returns \
            expires_at - datetime
        """
        pass

    @abstractmethod
    async def delete_subscription(self, tg_id: int) -> bool:
        """ Удаляет подписку

        :param tg_id:
        :return:
        """
        pass

    @abstractmethod
    async def disable_subscription(self, subscription_id: str) -> bool:
        pass


    @abstractmethod
    async def enable_subscription(self, subscription_id: str) -> bool:
        pass

    @abstractmethod
    async def get_user_subscription(self, user_id: int) -> dict:
        pass

    @abstractmethod
    async def get_subscription(self, tg_id: int = 0, sub_id: str = "") -> Subscription:
        """

        :param sub_id:
        :param tg_id: int
        :returns: id: sub.id,
        user_id: sub.uid,
        subId,
        email,
        issued_at: datetime,
        expires_at: datetime,
        is_active,
        is_expired,
        updated_at
        days_remaining
        """
        pass

    @abstractmethod
    async def get_all_users_id(self) -> list[int]:
        pass

    @abstractmethod
    async def get_all_clients_subscriptions(self) -> dict[str, Any] | None:
        pass

    @abstractmethod
    async def get_expired_subscriptions(self, days_threshold: int) -> list[dict[str, Any]]:
        """
        Возвращает подписки, которые:
        - уже истекли
        - или истекают в ближайшие N дней
        :returns all expired subscriptions"""
        pass

    @abstractmethod
    async def check_last_notify_date(self, sub_id: int) -> datetime:
        pass

    @abstractmethod
    async def toggle_autorenew(self, sub_id: int, state: bool) -> bool:
        pass

    @abstractmethod
    async def is_autorenew(self, sub_id: int) -> bool:
        pass

    @abstractmethod
    async def add_or_update_notified(self, sub_id: int):
        pass

    @abstractmethod
    async def notify(self, data: list[dict]):
        """отсылает оповещение через api"""
        pass

    @abstractmethod
    async def increase_trafficLimit(self, tg_id: int, extended_GB: int) -> int | None:
        """
        increasing current limit
        :param tg_id:
        :param extended_GB: in GB
        :return:
        """
        pass

    @abstractmethod
    async def set_trafficLimit(self, tg_id: int, totalGB: int) -> bool:
        """
        updating current limit
        :param tg_id:
        :param totalGB: in GB
        :return:
        """
        pass



    
