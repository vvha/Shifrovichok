from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class ServerStatus(Enum):
    """Статус сервера"""
    ONLINE = "online"
    OFFLINE = "offline"
    ERROR = "error"

class TrafficLimitStrategy(str, Enum):
    MONTH_ROLLING = "MONTH_ROLLING"
    MONTH="MONTH"
    WEEK="WEEK"
    DAY="DAY"
    NO_RESET="NO_RESET"

class SubscriptionStatus(str, Enum):
    """Статус подписки"""
    ACTIVE = "ACTIVE"
    LIMITED = "LIMITED"
    DISABLED = "DISABLED"
    EXPIRED = "EXPIRED"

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
    ...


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


class InternalSquadDto(BaseModel):
    uuid: str
    name: str

class UserTrafficDto(BaseModel):
    usedTrafficBytes: int
    lifetimeUsedTrafficBytes: int
    onlineAt: Optional[datetime] = None
    firstConnectedAt: Optional[datetime] = None
    lastConnectedNodeUuid: Optional[str] = None


class RemnawaveUserRequestDto(BaseModel):
    username: str
    expireAt: datetime | None = None
    telegramId: int | None = None
    hwidDeviceLimit: int | None = None
    trafficLimitStrategy: str = TrafficLimitStrategy.MONTH_ROLLING
    status: str = SubscriptionStatus.ACTIVE
    trafficLimitBytes: int | None = None
    externalSquadUuid: UUID | None = None
    activeInternalSquads: list[UUID] | None = None

class RemnawaveUserResponseDto(BaseModel):
    id: int
    shortUuid: str
    username: str
    status: str
    trafficLimitBytes: int
    trafficLimitStrategy: str
    expireAt: datetime
    telegramId: Optional[int] = None
    email: Optional[str] = None
    description: Optional[str] = None
    tag: Optional[str] = None
    hwidDeviceLimit: Optional[int] = None
    externalSquadUuid: Optional[str] = None
    trojanPassword: str
    vlessUuid: str
    ssPassword: str
    lastTriggeredThreshold: int
    subRevokedAt: Optional[datetime] = None
    lastTrafficResetAt: Optional[datetime] = None
    createdAt: datetime
    updatedAt: datetime
    subscriptionUrl: str
    activeInternalSquads: list[InternalSquadDto] = Field(default_factory=list)
    userTraffic: UserTrafficDto

class DeviceDto(BaseModel):
    """Элемент списка устройств."""

    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
    )

    hwid: str = Field(..., description="HWID устройства")
    user_id: int = Field(..., alias="userId", description="ID пользователя")
    platform: Optional[str] = Field(..., description="Платформа")
    os_version: Optional[str] = Field(..., alias="osVersion", description="Версия ОС")
    device_model: Optional[str] = Field(..., alias="deviceModel", description="Модель устройства")
    user_agent: Optional[str] = Field(..., alias="userAgent", description="User-Agent")
    request_ip: Optional[str] = Field(..., alias="requestIp", description="IP запроса")
    created_at: datetime = Field(..., alias="createdAt", description="Дата создания (RFC 3339)")
    updated_at: datetime = Field(..., alias="updatedAt", description="Дата обновления (RFC 3339)")

class DevicesListDto(BaseModel):
    """DTO ответа со списком устройств."""

    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
    )

    total: float = Field(..., description="Общее количество устройств")
    devices: list[DeviceDto] = Field(..., description="Список устройств")

class DeleteUserHwidDeviceBodyDto(BaseModel):
    userId: int
    hwid: str


@dataclass
class SubscriptionDto:
    subId: int # id объекта модели VPNSubscriptions
    clientId: int
    tgId: int | None
    username: str
    uuid: str
    expireAt: datetime
    status: str = "NONE"
    autoRenew: bool = False
    isActive: bool = True
    url: str | None = None  # ссылка, которую видит клиент



@dataclass
class ExpiringSubscriptionDto(SubscriptionDto):
    lastNotify: datetime | None = None


@dataclass
class AccountDto:
    clientId: int
    tgId: int | None
    email: str | None
    panelUsername: str
    trialUsed: bool = False


@dataclass
class PaymentDto:
    id: int
    clientId: int
    tgId: int | None
    paymentSystem: str
    transactionId: str
    price: float
    operationType: str
    operationData: dict
    status: str
    issuedAt: datetime
    updatedAt: datetime
    providerPaymentId: str | None = None
    completedAt: datetime | None = None
    isReturned: bool = False
    returnedAt: datetime | None = None


@dataclass
class TariffDto:
    id: int
    plan: str
    price: float
    name: str
    commission: float = 0

# ========== ИНТЕРФЕЙСЫ ==========

class IServerClient(ABC):
    """Интерфейс клиента для работы с 3x-ui API"""


    @abstractmethod
    async def get_server_info(self) -> ServerInfo:
        """Получить информацию о сервере"""
        ...

    @abstractmethod
    async def create_subscription(self, **params) -> Subscription | None:
        """Создать подписку на сервере"""
        ...

    @abstractmethod
    async def get_subscription(self, **params) -> Subscription | None:
        """Получить подписку по ID"""
        ...

    @abstractmethod
    async def update_subscription(self, **params) -> bool:
        """Обновить подписку"""
        ...

    @abstractmethod
    async def renew_subscription(self, **params) -> TrafficInfo | bool:
        ...

    @abstractmethod
    async def disable_subscription(self, **params) -> bool:
        """Отключить подписку"""
        ...

    @abstractmethod
    async def enable_subscription(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        ...


    @abstractmethod
    async def delete_subscription(self, subscription_id: str) -> bool:
        ...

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
    async def detach_bulk(self, uidAr: list[str], inbounds: list[int]) -> bool | None:
        pass

    @abstractmethod
    async def reset_traffic(self, email:str) -> bool:
        ...

    @abstractmethod
    async def increase_traffic(self, uid: str, amount: int) -> int | None:

        """

        :param uid:
        :param amount:
        :return: new_total traffic
        """
        pass

    @abstractmethod
    async def set_traffic(self, email: str, total_bytes: int) -> bool | None:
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
        ...

    @abstractmethod
    async def get_subscription(self, sub_id: str) -> Subscription:
        ...

    @abstractmethod
    async def renew_subscription(self, subId: str, traffic_by_sub: int, traffic_extended: int, expires_at: datetime | None = None,
                                 plan: SubscriptionPeriod | None = None) -> TrafficInfo:
        ...

    @abstractmethod
    async def remove_subscription(self, uid: str) -> bool:
        ...

    @abstractmethod
    async def disable_subscription(self, sub_id: str) -> bool:
        ...

    @abstractmethod
    async def enable_subscription(self, sub_id: str) -> bool:
        ...

    @abstractmethod
    async def add_server(self, name: str, clients_config: Dict[str, Any]) -> None:
        """Добавить сервер в пул"""
        ...

    @abstractmethod
    async def remove_server(self, name: str) -> None:
        """Удалить сервер из пула"""
        ...

    @abstractmethod
    def get_server(self, name: str) -> IServerClient:
        """Получить конкретный сервер"""
        ...

    @abstractmethod
    async def get_all_servers(self) -> List[IServerClient]:
        """Получить все серверы"""
        ...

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
        ...

    @abstractmethod
    async def set_traffic(self, email: str, total_bytes: int):
        ...

    @abstractmethod
    async def get_used_traffic(self, email: str) -> int:
        ...


class ISubscriptionManager(ABC):
    """Интерфейс менеджера подписок"""

    @abstractmethod
    async def create(self, user_id: str, sub_id: str, expires_at: datetime = None,
                                  plan: SubscriptionPeriod = None, totalGB: int = 0) ->  tuple[Subscription, int] | None:
        """Создать подписку на оптимальном сервере"""
        ...

    @abstractmethod
    async def renew(self, username: str, expires_at: datetime, **params) -> TrafficInfo | SubscriptionDto | bool:
        """Продлить подписку"""
        ...

    @abstractmethod
    async def update(self, username: str, **params) -> bool:
        '''

        :param username:
        :param params: use UpdateUserRequestDto
        :return:
        '''
        ...

    @abstractmethod
    async def remove(self, username: str) -> bool:
        """Удалить подписку"""
        ...

    @abstractmethod
    async def disable(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        ...

    @abstractmethod
    async def enable(self, subscription_id: str) -> bool:
        """Отключить подписку"""
        ...

    @abstractmethod
    async def get_user_subscriptions(self, user_id: int) -> List[Subscription]:
        """Получить все подписки пользователя со всех серверов"""
        ...

    @abstractmethod
    async def get(self, subscription_id: str) -> Subscription:
        """Получить подписку по ID (ищет на всех серверах)"""
        ...

    @abstractmethod
    async def change_traffic(self, uid: str, add_gb: int) -> bool:
        ...


    @abstractmethod
    async def attach(self, **params) -> bool:
        ...

    @abstractmethod
    async def attach_bulk(self, **params) -> bool:
        ...

    @abstractmethod
    async def detach(self, **params) -> bool:
        ...

    @abstractmethod
    async def detach_bulk(self, **params) -> bool:
        ...

    @abstractmethod
    async def increase_traffic(self, email: str, total: int) -> int | None:
        """
        increasing traffic limit on total bytes
        :param email:
        :param total:
        :return: int(new totalGB) (in bytes)
        """
        ...

    @abstractmethod
    async def set_traffic(self, email: str, total: int) -> bool:
        """
        set traffic limit on total bytes
        :param email:
        :param total:
        :return: int(new totalGB) (in bytes)
        """
        ...

    @abstractmethod
    async def get_used_traffic(self, email: str) -> int:
        ...

class IHealthChecker(ABC):
    """Интерфейс для проверки здоровья серверов"""

    @abstractmethod
    async def check_all_servers(self) -> Dict[str, ServerInfo]:
        """Проверить все серверы в пуле"""
        ...

    @abstractmethod
    async def check_server(self, name: str) -> ServerInfo:
        """Проверить конкретный сервер"""
        ...

    @abstractmethod
    async def start_monitoring(self, interval_seconds: int) -> None:
        """Запустить мониторинг серверов"""
        ...

class IDBManager(ABC):

    @abstractmethod
    async def add_client(self, tg_id: int) -> int:
        """Добавляет нового клиента по tg_id, возвращает client.id"""
        raise NotImplementedError

    @abstractmethod
    async def get_client(
            self,
            tg_id: int | None = None,
            client_id: int | None = None,
    ) -> int | None:
        """Получить клиента по TG ID или внутреннему ID."""
        raise NotImplementedError

    @abstractmethod
    async def add_subscription(
            self, client_id: int, sub_id: str, email: str, expires_at: datetime = None,
            plan: SubscriptionPeriod = None, auto_renew: bool = False, total_gb: int = 21474836480,
            sub_url: str | None = None,
    ) -> SubscriptionDto | None:
        """Добавляет подписку и возвращает subscription.id"""
        raise NotImplementedError

    @abstractmethod
    async def set_subscription_link(self, row_id: int, sub_id: str, sub_url: str) -> None:
        """Записывает новые uuid и ссылку подписки."""
        raise NotImplementedError

    @abstractmethod
    async def get_subscription_by_username(self, username: str) -> SubscriptionDto | None:
        """Подписка по имени пользователя в панели."""
        raise NotImplementedError

    @abstractmethod
    async def get_account(self, client_id: int | None = None, tg_id: int | None = None) -> AccountDto | None:
        raise NotImplementedError

    @abstractmethod
    async def get_subscription(
            self, client_id: int | None = None, tg_id: int | None = None, sub_id: str | None = None,
    ) -> SubscriptionDto | None:
        """Подписка по клиенту, tg_id или uuid. Задаётся ровно один параметр."""
        raise NotImplementedError

    @abstractmethod
    async def renew_subscription(
            self, row_id: int, expires_at: datetime = None,
            auto_renew: bool = False, total_gb: int = 0, extended_gb: int = 0
    ) -> tuple[datetime | None, bool]:
        """Продлевает все подписки пользователя"""
        raise NotImplementedError

    @abstractmethod
    async def remove_subscription(self, uid: int) -> bool:
        """Удаляет все подписки пользователя"""
        raise NotImplementedError

    @abstractmethod
    async def get_subscription_by_user_id(self, user_id: int) -> dict | None:
        """Возвращает данные подписки пользователя"""
        raise NotImplementedError

    @abstractmethod
    async def get_expired_subscriptions(self, days: int = 3) -> List[ExpiringSubscriptionDto]:
        """
        Возвращает подписки, которые:
        - уже истекли
        - или истекают в ближайшие N дней
        """
        raise NotImplementedError

    @abstractmethod
    async def toggle_subscription(self, row_id: int, toggle_aim: bool,uid: int = 0) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def get_all_clients_tg(self) -> list[int]:
        raise NotImplementedError

    @abstractmethod
    async def get_all_clients_subscriptions(self) -> list[dict[str, Any]] | None:
        """ For summary in general """
        raise NotImplementedError

    @abstractmethod
    async def check_last_notify_date(self, sub_id: int) -> datetime:
        """

        :param sub_id:
        :return:
        """
        raise NotImplementedError

    @abstractmethod
    async def is_autorenew(self, sub_id: int) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def toggle_autorenew(self, sub_id: int, state: bool) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def mark_notified(self, sub_id: int) -> bool:
        """
        Обновляет записть или добавляет её.
        Обазательна проверка существования подписки в таблице перед вызовом функции
        """
        raise NotImplementedError

    @abstractmethod
    async def mark_notified_many(self, sub_ids: list[int], when: datetime) -> int:
        raise NotImplementedError

    @abstractmethod
    async def increaseTraffic(self, email: str, extended_gb: int) -> bool:
        """

        :param email:
        :param extended_gb:
        :return: bool
        """
        raise NotImplementedError

    @abstractmethod
    async def setTraffic(self, email: str, total_gb: int) -> bool:
        """

        :param email:
        :param total_gb:
        :return: bool
        """
        raise NotImplementedError

    @abstractmethod
    async def add_payment(
            self, client_id: int, payment_system: str, transaction_id: str,
            price: float, operation_type: str, operation_data: dict,
            provider_payment_id: str | None = None, status: str = "pending",
    ) -> PaymentDto | None:
        """Регистрирует платёж (get-or-create клиента). При дубле transaction_id возвращает существующую запись."""
        raise NotImplementedError

    @abstractmethod
    async def get_payment_by_transaction(self, transaction_id: str) -> PaymentDto | None:
        """Возвращает платёж по идентификатору транзакции провайдера."""
        raise NotImplementedError

    @abstractmethod
    async def update_payment_status(
            self, transaction_id: str, status: str,
            provider_payment_id: str | None = None,
            raw_callback: dict | None = None,
    ) -> tuple[PaymentDto | None, bool]:
        """
        Обновляет статус платежа.
        Возвращает (платёж, changed): changed=False для повторного того же статуса
        и после терминального chargebacked.
        """
        raise NotImplementedError

    @abstractmethod
    async def mark_payment_fulfilled(self, transaction_id: str) -> bool:
        """Отмечает, что услуга по платежу выдана. Повторные CONFIRMED больше не должны её выдавать."""
        raise NotImplementedError

    @abstractmethod
    async def has_referral_discount(self, client_id: int) -> bool:
        """Пришёл по реферальной ссылке и ещё не оплачивал подписку."""
        raise NotImplementedError

    @abstractmethod
    async def get_tariffs(self) -> list[TariffDto]:
        """Возвращает тарифы, отсортированные по длительности периода."""
        raise NotImplementedError

    @abstractmethod
    async def add_tariff(self, plan: str, price: float, name: str) -> TariffDto | None:
        """Добавляет тариф. None, если plan или name уже занят."""
        raise NotImplementedError

    @abstractmethod
    async def update_tariff(
            self, tariff_id: int, plan: str | None = None, price: float | None = None,
            name: str | None = None,
    ) -> TariffDto | None:
        """Обновляет тариф. None, если не найден; IntegrityError при конфликте unique."""
        raise NotImplementedError

    @abstractmethod
    async def get_client_payments(self, client_id: int, page: int, per_page: int) -> tuple[list[PaymentDto], int, int]:
        raise NotImplementedError

    @abstractmethod
    async def get_client_payment(self, client_id: int, payment_id: int) -> PaymentDto | None:
        raise NotImplementedError

    @abstractmethod
    async def add_referred_client(self, tg_id: int, referrer_tg_id: int) -> int:
        raise NotImplementedError

    @abstractmethod
    async def add_referral_reward(self, transaction_id: str, days_per_month: int) -> int | None:
        raise NotImplementedError

    @abstractmethod
    async def claim_pending_rewards(self, referrer_id: int) -> tuple[list[int], int]:
        raise NotImplementedError

    @abstractmethod
    async def release_rewards(self, reward_ids: list[int]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def set_subscription_expiry(self, row_id: int, expires_at: datetime) -> None:
        raise NotImplementedError

    @abstractmethod
    async def get_referral_stats(self, client_id: int) -> dict:
        raise NotImplementedError


class IVPNManager(ABC):

    @abstractmethod
    async def add_server(self, name: str, config: Dict[str, Any]) -> bool:
        ...

    @abstractmethod
    async def remove_server(self, name: str):
        """Удалить сервер из системы"""
        ...

    @abstractmethod
    async def add_client(self, tg_id: int) -> tuple[int, bool]:
        """ Возвращает id клиента в БД"""
        ...

    @abstractmethod
    async def get_client(self, tg_id) -> int:
        ...

    @abstractmethod
    async def create_subscription(self, **params) -> Subscription | SubscriptionDto:
        """ Создаёт подписку прикрепляя её к пользователю\n
            :return:
            Subscription: - data struct
        """
        ...

    @abstractmethod
    async def renew_subscription(self, subscription_id: str, expires_at: datetime = None,
                                 plan: SubscriptionPeriod = None,
                                 auto_renew: bool = False) -> bool:
        """ Обновляет время подписки\n

            :returns \
            expires_at - datetime
        """
        ...

    @abstractmethod
    async def delete_subscription(self, tg_id: int) -> bool:
        """ Удаляет подписку

        :param tg_id:
        :return:
        """
        ...

    @abstractmethod
    async def disable_subscription(self, subscription_id: str) -> bool:
        ...


    @abstractmethod
    async def enable_subscription(self, subscription_id: str) -> bool:
        ...

    @abstractmethod
    async def get_user_subscription(self, user_id: int) -> dict:
        ...

    @abstractmethod
    async def get_subscription(self, username: int | str) -> Subscription | SubscriptionDto:
        ...

    @abstractmethod
    async def get_all_users_id(self) -> list[int]:
        ...

    @abstractmethod
    async def get_all_clients_subscriptions(self) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def get_expired_subscriptions(self, days_threshold: int) -> list[dict[str, Any]]:
        """
        Возвращает подписки, которые:
        - уже истекли
        - или истекают в ближайшие N дней
        :returns all expired subscriptions"""
        ...

    @abstractmethod
    async def check_last_notify_date(self, sub_id: int) -> datetime:
        ...

    @abstractmethod
    async def toggle_autorenew(self, sub_id: int, state: bool) -> bool:
        ...

    @abstractmethod
    async def is_autorenew(self, sub_id: int) -> bool:
        ...

    @abstractmethod
    async def add_or_update_notified(self, sub_id: int):
        ...

    @abstractmethod
    async def notify(self, data: list[dict]):
        """отсылает оповещение через api"""
        ...

    @abstractmethod
    async def increase_trafficLimit(self, tg_id: int, extended_GB: int) -> int | None:
        """
        increasing current limit
        :param tg_id:
        :param extended_GB: in GB
        :return:
        """
        ...

    @abstractmethod
    async def set_trafficLimit(self, tg_id: int, totalGB: int) -> bool:
        """
        updating current limit
        :param tg_id:
        :param totalGB: in GB
        :return:
        """
        ...



    
