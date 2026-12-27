"""
Приёмник webhook'ов Remnawave на FastAPI + Pydantic v2.
Документация: https://docs.rw/features/webhooks/

Запуск:
    pip install -r requirements.txt
    export WEBHOOK_SECRET_HEADER=your-secret-header   # то же значение, что в .env панели
    uvicorn main:app --host 0.0.0.0 --port 8000

Настройка панели Remnawave (.env):
    WEBHOOK_ENABLED=true
    WEBHOOK_URL=https://your-server.com/webhook
    WEBHOOK_SECRET_HEADER=your-secret-header
"""

import hashlib
import hmac
import json
import logging
from datetime import datetime
from enum import Enum
from functools import lru_cache
from typing import Annotated, Any, Literal, Union
from uuid import UUID

from fastapi import BackgroundTasks, Depends, Header, HTTPException, Request, status, APIRouter
from pydantic import (
    BaseModel,
    ConfigDict,
    Discriminator,
    SecretStr,
    Tag,
    TypeAdapter,
    ValidationError,
)
from pydantic.alias_generators import to_camel
from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.Config import Config
from backend.services.SubscriptionService import SubscriptionService

logger = logging.getLogger("remnawave.webhook")
logging.basicConfig(level=logging.INFO)


# --------------------------------------------------------------------------- #
# Настройки
# --------------------------------------------------------------------------- #
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Должен совпадать с WEBHOOK_SECRET_HEADER в .env панели Remnawave
    webhook_secret_header: SecretStr


@lru_cache
def get_settings() -> Settings:
    return Settings()


# --------------------------------------------------------------------------- #
# События (по scope)
# Тип поля event в моделях ниже — `<Enum> | str`: известные события приходят
# как члены Enum, а новые события будущих версий панели не ломают валидацию.
# --------------------------------------------------------------------------- #
class UserEvent(str, Enum):
    CREATED = "user.created"
    MODIFIED = "user.modified"
    DELETED = "user.deleted"
    REVOKED = "user.revoked"
    DISABLED = "user.disabled"
    ENABLED = "user.enabled"
    LIMITED = "user.limited"
    EXPIRED = "user.expired"
    TRAFFIC_RESET = "user.traffic_reset"
    FIRST_CONNECTED = "user.first_connected"
    BANDWIDTH_USAGE_THRESHOLD_REACHED = "user.bandwidth_usage_threshold_reached"
    NOT_CONNECTED = "user.not_connected"  # нужен NOT_CONNECTED_USERS_NOTIFICATIONS_ENABLED=true
    EXPIRATION = "user.expiration"  # нужен EXPIRATION_NOTIFICATIONS_ENABLED=true


class UserHwidDevicesEvent(str, Enum):
    ADDED = "user_hwid_devices.added"
    DELETED = "user_hwid_devices.deleted"


class NodeEvent(str, Enum):
    CREATED = "node.created"
    MODIFIED = "node.modified"
    DISABLED = "node.disabled"
    ENABLED = "node.enabled"
    DELETED = "node.deleted"
    CONNECTION_LOST = "node.connection_lost"
    CONNECTION_RESTORED = "node.connection_restored"
    TRAFFIC_NOTIFY = "node.traffic_notify"


class ServiceEvent(str, Enum):
    PANEL_STARTED = "service.panel_started"
    LOGIN_ATTEMPT_FAILED = "service.login_attempt_failed"
    LOGIN_ATTEMPT_SUCCESS = "service.login_attempt_success"
    SUBPAGE_CONFIG_CHANGED = "service.subpage_config_changed"


class CrmEvent(str, Enum):
    NODE_PAYMENT_IN_7_DAYS = "crm.infra_billing_node_payment_in_7_days"
    NODE_PAYMENT_IN_48HRS = "crm.infra_billing_node_payment_in_48hrs"
    NODE_PAYMENT_IN_24HRS = "crm.infra_billing_node_payment_in_24hrs"
    NODE_PAYMENT_DUE_TODAY = "crm.infra_billing_node_payment_due_today"
    NODE_PAYMENT_OVERDUE_24HRS = "crm.infra_billing_node_payment_overdue_24hrs"
    NODE_PAYMENT_OVERDUE_48HRS = "crm.infra_billing_node_payment_overdue_48hrs"
    NODE_PAYMENT_OVERDUE_7_DAYS = "crm.infra_billing_node_payment_overdue_7_days"


class TorrentBlockerEvent(str, Enum):
    REPORT = "torrent_blocker.report"


class ErrorsEvent(str, Enum):
    BANDWIDTH_USAGE_THRESHOLD_REACHED_MAX_NOTIFICATIONS = (
        "errors.bandwidth_usage_threshold_reached_max_notifications"
    )


# --------------------------------------------------------------------------- #
# Модели данных (data / meta)
# Поля, которых нет в статье, не отбрасываются: extra="allow" сохраняет их.
# Точные схемы каждого scope — в OpenAPI панели (https://docs.rw/api/).
# --------------------------------------------------------------------------- #
class CamelModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        extra="allow",
    )


class InternalSquadDto(BaseModel):
    uuid: str
    name: str

class UserTrafficDto(BaseModel):
    usedTrafficBytes: int
    lifetimeUsedTrafficBytes: int
    onlineAt: datetime | None = None
    firstConnectedAt: datetime | None = None
    lastConnectedNodeUuid: str | None = None

class UserData(CamelModel):
    id: int
    shortUuid: str
    username: str
    status: str
    trafficLimitBytes: int
    trafficLimitStrategy: str
    expireAt: datetime
    telegramId: int | None = None
    email: str | None = None
    description: str | None = None
    tag: str | None = None
    hwidDeviceLimit: int | None = None
    externalSquadUuid: str | None = None
    trojanPassword: str
    vlessUuid: str
    ssPassword: str
    lastTriggeredThreshold: int
    subRevokedAt: datetime | None = None
    lastTrafficResetAt: datetime | None = None
    createdAt: datetime
    updatedAt: datetime
    subscriptionUrl: str
    activeInternalSquads: list[InternalSquadDto] = []
    userTraffic: UserTrafficDto


class NodeData(CamelModel):
    uuid: UUID
    name: str | None = None
    is_connected: bool | None = None


class ServiceData(CamelModel):
    panel_version: str | None = None  # service.panel_started


class GenericData(CamelModel):
    """Данные scope, для которых в статье нет описания полей."""


class UserMeta(CamelModel):
    """Заполняется только для user.not_connected и user.expiration."""

    not_connected_after_hours: int | None = None
    # Со знаком, в часах относительно expireAt:
    #   -72 -> истекает через 72 часа, 24 -> истекла 24 часа назад
    expiration: int | None = None


# --------------------------------------------------------------------------- #
# Конверты webhook'а: scope / event / timestamp / data
# --------------------------------------------------------------------------- #
class _WebhookBase(BaseModel):
    model_config = ConfigDict(extra="allow")

    timestamp: datetime  # ISO 8601


class UserWebhook(_WebhookBase):
    scope: Literal["user"]
    event: UserEvent | str
    data: UserData
    meta: UserMeta | None = None


class UserHwidDevicesWebhook(_WebhookBase):
    scope: Literal["user_hwid_devices"]
    event: UserHwidDevicesEvent | str
    data: GenericData


class NodeWebhook(_WebhookBase):
    scope: Literal["node"]
    event: NodeEvent | str
    data: NodeData


class ServiceWebhook(_WebhookBase):
    scope: Literal["service"]
    event: ServiceEvent | str
    data: ServiceData


class CrmWebhook(_WebhookBase):
    scope: Literal["crm"]
    event: CrmEvent | str
    data: GenericData


class TorrentBlockerWebhook(_WebhookBase):
    scope: Literal["torrent_blocker"]
    event: TorrentBlockerEvent | str
    data: GenericData


class ErrorsWebhook(_WebhookBase):
    scope: Literal["errors"]
    event: ErrorsEvent | str
    data: GenericData


class UnknownWebhook(_WebhookBase):
    """Scope из будущих версий панели: принимаем и логируем, а не отвечаем 422."""

    scope: str
    event: str
    data: dict[str, Any] | None = None


_KNOWN_SCOPES = {
    "user",
    "user_hwid_devices",
    "node",
    "service",
    "crm",
    "torrent_blocker",
    "errors",
}


def _scope_discriminator(value: Any) -> str:
    scope = value.get("scope") if isinstance(value, dict) else getattr(value, "scope", None)
    return scope if scope in _KNOWN_SCOPES else "unknown"


WebhookPayload = Annotated[
    Union[
        Annotated[UserWebhook, Tag("user")],
        Annotated[UserHwidDevicesWebhook, Tag("user_hwid_devices")],
        Annotated[NodeWebhook, Tag("node")],
        Annotated[ServiceWebhook, Tag("service")],
        Annotated[CrmWebhook, Tag("crm")],
        Annotated[TorrentBlockerWebhook, Tag("torrent_blocker")],
        Annotated[ErrorsWebhook, Tag("errors")],
        Annotated[UnknownWebhook, Tag("unknown")],
    ],
    Discriminator(_scope_discriminator),
]
payload_adapter: TypeAdapter[WebhookPayload] = TypeAdapter(WebhookPayload)


class WebhookAck(BaseModel):
    status: Literal["ok"] = "ok"


# --------------------------------------------------------------------------- #
# Проверка подписи
# Remnawave считает HMAC-SHA256(secret, JSON-тело) и кладёт hex в
# X-Remnawave-Signature. Сначала сверяем с сырыми байтами тела, затем — с
# компактной пересериализацией (аналог JSON.stringify из примера в документации).
# --------------------------------------------------------------------------- #
def verify_signature(raw_body: bytes, signature: str, secret: str) -> bool:
    candidates = [raw_body]
    try:
        candidates.append(
            json.dumps(
                json.loads(raw_body), separators=(",", ":"), ensure_ascii=False
            ).encode("utf-8")
        )
    except ValueError:
        pass

    received = signature.strip().lower().encode("utf-8")
    for body in candidates:
        expected = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        if hmac.compare_digest(expected.encode("utf-8"), received):
            return True
    return False


# --------------------------------------------------------------------------- #
# Обработчики событий — сюда добавляйте свою логику
# --------------------------------------------------------------------------- #
async def on_user_event(p: UserWebhook, sub_service: "SubscriptionService") -> None:
    logger.info("user event %s: %s (%s)", p.event, p.data.username, p.data.shortUuid)

    if p.event == UserEvent.CREATED:
        ...  # например, отправить приветствие
    elif p.event == UserEvent.REVOKED:
        # Ссылку перевыпустили (в том числе вручную в панели): берём новую из панели
        await sub_service.sync_link(p.data.username)
    elif p.event == UserEvent.EXPIRED:
        await sub_service.notify_user("expired", p.data.username, p.data.expireAt, p.data.telegramId)
    elif p.event == UserEvent.EXPIRATION and p.meta and p.meta.expiration is not None:
        hours = p.meta.expiration
        if hours < 0:
            logger.info("подписка истекает через %d ч.", -hours)
            await sub_service.notify_user("expires", p.data.username, p.data.expireAt, p.data.telegramId)
        else:
            logger.info("подписка истекла %d ч назад.", hours)
    elif p.event == UserEvent.LIMITED:
        await sub_service.notify_user("limited", p.data.username, p.data.expireAt, p.data.telegramId)
    elif p.event == UserEvent.NOT_CONNECTED and p.meta:
        logger.info("не подключался %s ч", p.meta.not_connected_after_hours)


async def on_node_event(p: NodeWebhook) -> None:
    logger.info("node event %s: %s (%s)", p.event, p.data.name, p.data.uuid)

    if p.event == NodeEvent.CONNECTION_LOST:
        ...  # например, алерт в Telegram
    elif p.event == NodeEvent.CONNECTION_RESTORED:
        ...


async def on_service_event(p: ServiceWebhook) -> None:
    logger.info("service event %s (panelVersion=%s)", p.event, p.data.panel_version)


async def on_other_event(p: _WebhookBase) -> None:
    logger.info("event %s/%s: %s", getattr(p, "scope", "?"), getattr(p, "event", "?"), p.model_dump(mode="json"))


async def process_event(payload: _WebhookBase, sub_service: "SubscriptionService") -> None:
    """Выполняется в фоне, чтобы быстро ответить панели 200 OK."""
    try:
        match payload:
            case UserWebhook():
                await on_user_event(payload, sub_service)
            case NodeWebhook():
                await on_node_event(payload)
            case ServiceWebhook():
                await on_service_event(payload)
            case _:
                await on_other_event(payload)
    except Exception:
        logger.exception("ошибка обработки webhook'а")


# --------------------------------------------------------------------------- #
# Приложение
# --------------------------------------------------------------------------- #
router = APIRouter(prefix="/webhooks", tags=["Webhooks"])

@router.post(
    "/remnawave",
    response_model=WebhookAck,
    status_code=status.HTTP_200_OK,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": {"type": "object"},
                    "example": {
                        "scope": "user",
                        "event": "user.limited",
                        "timestamp": "2026-10-15T07:54:30.221Z",
                        "data": {
                            "uuid": "123e4567-e89b-12d3-a456-426614174000",
                            "username": "test_user",
                            "status": "LIMITED",
                            "usedTrafficBytes": "107374182400",
                        },
                        "meta": None,
                    },
                }
            },
        }
    },
)
async def receive_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    settings: Annotated[Settings, Depends(get_settings)],
    x_remnawave_signature: Annotated[str, Header()],
    x_remnawave_timestamp: Annotated[str | None, Header()] = None,
) -> WebhookAck:
    config: Config = request.app.state.config
    raw_body = await request.body()
    if not verify_signature(
        raw_body, x_remnawave_signature, config.WEBHOOK_SECRET_HEADER
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid signature")

    sub_service = request.app.state.sub_service
    try:
        payload = payload_adapter.validate_json(raw_body)
    except ValidationError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            json.loads(exc.json(include_url=False, include_input=False)),
        )

    logger.debug("webhook timestamp header: %s", x_remnawave_timestamp)
    background_tasks.add_task(process_event, payload, sub_service)
    return WebhookAck()