from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass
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

    WEEKS_2 = "WEEKS_2"
    WEEKS_3 = "WEEKS_3"

    DAYS_3 = "DAYS_3"

    @property
    def days(self) -> int:
        config = {
            "MONTH_1": ("MONTH", 1),
            "MONTH_3": ("MONTH", 3),
            "MONTH_6": ("MONTH", 6),
            "WEEKS_2": ("WEEKS", 2),
            "WEEKS_3": ("WEEKS", 3),
            "DAYS_3": ("DAYS", 3),
        }

        unit, value = config[self.name]  # Используем self.name вместо self.value
        if unit == "MONTH":
            return value * 30
        elif unit == "WEEKS":
            return value * 7
        else:  # DAYS
            return value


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


@dataclass
class Subscription:
    """Подписка пользователя
        created_at: datetime.datetime
        expiryTime: datetime.datetime
        updated_at: str
    """

    created_at: str
    expiryTime: str | datetime
    id: str
    subId: str
    tgId: int
    password: str = ""
    auth: str = ""
    limitIp: int = 0
    reset: int = 0
    email: str = ""
    enable: bool = True
    flow: str = ""
    totalGB: float = 0
    updated_at: int = 0
    comment: str = ""

# ========== ИНТЕРФЕЙСЫ ==========

class IServerClient(ABC):
    """Интерфейс клиента для работы с 3x-ui API"""

    @abstractmethod
    async def connect(self) -> bool:
        pass

    @abstractmethod
    async def disconnect(self):
        pass

    @abstractmethod
    async def get_server_info(self) -> ServerInfo:
        """Получить информацию о сервере"""
        pass

    @abstractmethod
    async def create_subscription(self, uid: str, sub_id: str, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None, user_tg_id: str = "", protocol: str = "vless",
                                  remark: str = "") -> Subscription | None:
        """Создать подписку на сервере"""
        pass

    @abstractmethod
    async def get_subscription(self, subscription_id: str) -> Subscription | None:
        """Получить подписку по ID"""
        pass

    @abstractmethod
    async def update_subscription(self, payload: dict, url: str, client: Subscription = None) -> bool:
        """Обновить подписку"""
        pass

    @abstractmethod
    async def renew_subscription(self, subscription_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> bool:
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
    async def delete_subscription(self, uid: str) -> bool:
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


class IServerPool(ABC):
    """Интерфейс пула серверов"""


    @abstractmethod
    async def create_subscription(self, user_id: str, subId: str, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None) -> Subscription | None:
        pass

    @abstractmethod
    async def get_subscription(self, sub_id: str) -> Subscription:
        pass

    @abstractmethod
    async def renew_subscription(self, subId: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> Subscription | None:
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
    async def add_server(self, name: str, config: Dict[str, Any]) -> None:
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


class ISubscriptionManager(ABC):
    """Интерфейс менеджера подписок"""

    @abstractmethod
    async def create_subscription(self, user_id: str, sub_id: str, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None) -> Subscription | None:
        """Создать подписку на оптимальном сервере"""
        pass

    @abstractmethod
    async def renew_subscription(self, subscription_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None) -> bool:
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
    async def add_subscription(self, tg_id: int, sub_id: str, sub_uuid: str, expires_at: datetime = None,
                               plan: SubscriptionPeriod = None, auto_renew: bool = False) -> int:
        """Добавляет подписку и возвращает subscription.id"""
        pass

    @abstractmethod
    async def get_subscription(self, tg_id: int = 0, sub_id: str = "") -> Dict[str, datetime | str | int | bool] | None:
        """Вытаскиевает subscription подписки по тг id
        :param sub_id:
        """
        pass

    @abstractmethod
    async def renew_subscription(self, sub_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None,
                                 auto_renew: bool = False) -> tuple[datetime | None, bool]:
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

    @staticmethod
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
        sub_id,
        sub_uuid,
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

    
