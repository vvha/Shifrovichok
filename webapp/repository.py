"""Слой данных админ-панели.

Страницы работают только через интерфейс Repository. Сейчас подключена заглушка
с демо-данными. Когда будет подключён backend, достаточно написать реализацию
с теми же методами и вернуть её из get_repository().

Поля UserCard и Subscription пока условные: заменим на реальные из SF-31 и моделей.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Protocol, Any

from httpx import AsyncClient

from .HTTPClient import AsyncHTTPClient
from .config import BACKEND_URL, BACKEND_SECRET

STATUS_RU = {"active": "Активна", "trial": "Пробная", "expired": "Истекла", "disabled": "Отключена"}
SOON_DAYS = 7  # «скоро истекает»: осталось не больше стольких дней

# Из чего состоит операция над подпиской: запись подписки, доступ в личном кабинете, ключ пользователя
OP_PARTS = ("subscription", "cabinet", "key")


@dataclass(frozen=True)
class SubscriptionDTO:
    email: str
    id: int
    subId: str
    uuid: str
    limitIp: int
    totalGB: int
    expiryTime: str
    enable: bool
    tgId: int
    createdAt: str
    updatedAt: str
    usedTraffic: int

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> "SubscriptionDTO":
        return cls(
            email=data["email"],
            id=data["id"],
            subId=data["subId"],
            uuid=data.get("uuid", ""),
            limitIp=data.get("limitIp", 0),
            totalGB=data.get("totalGB", 0),
            expiryTime=data.get("expiryTime", ""),
            enable=bool(data.get("enable", True)),
            tgId=data.get("tgId", 0),
            createdAt=data.get("createdAt", ""),
            updatedAt=data.get("updatedAt", ""),
            usedTraffic=data.get("usedTraffic", 0),
        )

@dataclass(frozen=True)
class Subscription:
    status: str  # "active" | "trial" | "expired" | "disabled"
    plan: str
    expires_at: datetime
    traffic_used_gb: float
    traffic_limit_gb: float | None  # None: безлимит
    devices: int
    sub_id: str = ""  # ключ подписки: из него собирается ссылка для подключения

    @property
    def days_left(self) -> int:
        """Дней до окончания, округление вверх. 0 и меньше: срок уже вышел."""
        now = datetime.now(self.expires_at.tzinfo)
        return math.ceil((self.expires_at - now).total_seconds() / 86400)

    @property
    def expiring_soon(self) -> bool:
        return self.status in ("active", "trial") and 0 < self.days_left <= SOON_DAYS

    @property
    def can_extend(self) -> bool:
        """Продлить можно активную и истёкшую подписку. Отключённую нельзя."""
        return self.status in ("active", "trial", "expired")

    @property
    def can_disable(self) -> bool:
        """Отключить можно только активную подписку."""
        return self.status in ("active", "trial")

    @property
    def can_grant_traffic(self) -> bool:
        """Трафик выдают активной подписке с лимитом. У безлимитной выдавать нечего."""
        return self.status in ("active", "trial") and self.traffic_limit_gb is not None

    @property
    def can_enable(self) -> bool:
        """Включить можно только отключённую подписку."""
        return self.status == "disabled"

    @property
    def traffic_left_gb(self) -> float | None:
        """Остаток трафика; None для безлимита."""
        if self.traffic_limit_gb is None:
            return None
        return max(0.0, self.traffic_limit_gb - self.traffic_used_gb)

    @property
    def traffic_left_percent(self) -> int | None:
        if self.traffic_limit_gb is None:
            return None
        if self.traffic_limit_gb == 0:
            return 0
        return max(0, min(100, round(self.traffic_left_gb / self.traffic_limit_gb * 100)))


@dataclass(frozen=True)
class UserCard:
    telegram_id: int
    first_name: str
    username: str | None
    registered_at: datetime
    subscription: Subscription | None


@dataclass(frozen=True)
class OpResult:
    """Итог операции над подпиской (продление или отключение)."""

    ok: bool
    new_expires_at: datetime | None = None
    failed: tuple[str, ...] = ()  # какие части из OP_PARTS не обновились
    error: bool = False  # сбой при вызове: что успело примениться, неизвестно
    stale: bool = False  # данные изменились после подтверждения, ничего не выполнялось
    new_limit_gb: float | None = None  # новый лимит трафика после выдачи
    reason: str | None = None  # причина сбоя: blocked | not_found | busy | None


# Сегменты для рассылки: код и подпись
SEGMENTS = (
    ("all", "Все пользователи"),
    ("active", "С активной подпиской"),
    ("soon", "Скоро истекает подписка"),
    ("expired", "С истёкшей подпиской"),
    ("disabled", "С отключённой подпиской"),
    ("nosub", "Без подписки"),
)
SEGMENT_LABELS = dict(SEGMENTS)


def segments_of(user: "UserCard") -> set[str]:
    """В какие сегменты попадает пользователь."""
    result = {"all"}
    sub = user.subscription
    if sub is None:
        result.add("nosub")
        return result
    if sub.status in ("active", "trial"):
        result.add("active")
    if sub.expiring_soon:
        result.add("soon")
    if sub.status == "expired":
        result.add("expired")
    if sub.status == "disabled":
        result.add("disabled")
    return result


def new_expiry(sub: Subscription, days: int, now: datetime | None = None) -> datetime:
    """Новая дата окончания.

    Активная подписка: срок добавляется к текущей дате окончания.
    Истёкшая: срок отсчитывается от текущей даты.
    """
    if sub.status == "expired":
        base = now or datetime.now(sub.expires_at.tzinfo)
    else:
        base = sub.expires_at
    return base + timedelta(days=days)


class Repository(Protocol):
    is_demo: bool

    async def get_user(self, telegram_id: int) -> UserCard | None:
        """Пользователь по Telegram ID или None, если его нет в базе."""


    async def list_subscriptions(
        self, page: int, per_page: int, status: str
    ) -> tuple[list[UserCard], int]:
        """Страница подписок и общее число записей. status: all | active | soon | expired | disabled."""

    async def all_subscriptions(self) -> list[UserCard]:
        """Все подписки для выгрузки."""

    async def extend_subscription(self, telegram_id: int, days: int, op_id: str) -> OpResult:
        """Продлить подписку, срок в личном кабинете и ключ пользователя.

        op_id это ключ идемпотентности: повторный вызов с тем же op_id не продлевает срок
        второй раз, а лишь доделывает то, что не применилось. Истёкшая подписка становится активной.
        """

    async def disable_subscription(self, telegram_id: int, op_id: str) -> OpResult:
        """Отключить подписку, ключ и доступ в личном кабинете. Дата окончания сохраняется.

        Повторный вызов (тот же op_id или уже отключённая подписка) не даёт ошибки.
        """

    async def find_user(self, kind: str, value: str | int) -> UserCard | None:
        """Поиск: kind = id | username | key (ключ подписки). None, если никого нет."""

    async def grant_traffic(self, telegram_id: int, gb: float, op_id: str) -> OpResult:
        """Добавить трафик к лимиту подписки, в подписке, личном кабинете и ключе. Повтор с тем же op_id
        не добавляет трафик второй раз."""

    async def list_recipients(self, segment: str) -> list[int]:
        """Telegram ID получателей рассылки для сегмента из SEGMENTS."""

    async def segment_counts(self) -> dict[str, int]:
        """Сколько получателей в каждом сегменте."""

    async def enable_subscription(self, telegram_id: int, op_id: str) -> OpResult:
        """Включить отключённую подписку, ключ и доступ в личном кабинете.

        Дата окончания не меняется. Если она уже прошла, подписка становится истёкшей, и её нужно продлить.
        Повторный вызов (тот же op_id или уже включённая подписка) не даёт ошибки.
        """


class DemoRepository:
    """Демо-данные: 57 пользователей, ID 100000001 ... 100000057. Изменения живут до перезапуска панели."""

    is_demo = True
    BROKEN_ID = 999  # на этом ID имитируется сбой базы при поиске
    FAIL_ID = 100_000_056  # продление и отключение всегда падают целиком
    PARTIAL_ID = 100_000_057  # с первой попытки не обновляется доступ в ЛК, повтор проходит
    FAIL_ENABLE_ID = 100_000_051  # отключённая подписка, включение которой всегда падает
    EXPIRED_DISABLED_ID = 100_000_034  # отключённая подписка с уже прошедшей датой окончания
    FAIL_TRAFFIC_ID = 100_000_011  # выдача трафика этому пользователю всегда падает

    def __init__(self) -> None:
        now = datetime.now().replace(microsecond=0)
        self._users: dict[int, UserCard] = {}
        self._applied: dict[str, set[str]] = {}  # op_id -> какие части операции уже применены
        self._partial_seen: set[str] = set()
        for i in range(1, 58):
            if i % 9 == 0:
                sub = None  # пользователь без подписки
            else:
                status = (
                    "disabled" if i % 17 == 0
                    else "expired" if i % 4 == 0
                    else "trial" if i % 5 == 0
                    else "active"
                )
                days = -i if status == "expired" else 3 if status == "trial" else i * 2
                if i == 34:
                    days = -10  # отключённая, срок уже вышел
                sub = Subscription(
                    status=status,
                    plan="Пробная" if status == "trial" else "Месяц" if i % 2 else "3 месяца",
                    expires_at=now + timedelta(days=days),
                    traffic_used_gb=round((i * 1.7) % 48, 1),
                    traffic_limit_gb=None if i % 7 == 0 else 50.0,
                    devices=1 + i % 4,
                    sub_id=str(uuid.uuid5(uuid.NAMESPACE_URL, f"shifrovichok-demo/{100_000_000 + i}")),
                )
            tg_id = 100_000_000 + i
            self._users[tg_id] = UserCard(
                telegram_id=tg_id,
                first_name=f"Пользователь {i}",
                username=None if i % 6 == 0 else f"user_{i}",
                registered_at=now - timedelta(days=i * 5),
                subscription=sub,
            )

    def _with_subscription(self, status: str) -> list[UserCard]:
        rows = [u for u in self._users.values() if u.subscription]
        if status == "active":
            rows = [u for u in rows if u.subscription.status in ("active", "trial")]
        elif status == "soon":
            rows = [u for u in rows if u.subscription.expiring_soon]
        elif status == "expired":
            rows = [u for u in rows if u.subscription.status == "expired"]
        elif status == "disabled":
            rows = [u for u in rows if u.subscription.status == "disabled"]
        return rows

    async def get_user(self, telegram_id: int) -> UserCard | None:
        if telegram_id == self.BROKEN_ID:
            raise RuntimeError("демо: имитация сбоя базы данных")
        return self._users.get(telegram_id)

    async def list_subscriptions(
        self, page: int, per_page: int, status: str
    ) -> tuple[list[UserCard], int]:
        rows = self._with_subscription(status)
        start = (page - 1) * per_page
        return rows[start : start + per_page], len(rows)

    async def all_subscriptions(self) -> list[UserCard]:
        return self._with_subscription("all")

    # --- операции над подпиской ---------------------------------------------

    def _finish(self, telegram_id: int, op_id: str, done: set[str]) -> tuple[str, ...]:
        """Доводит до конца доступ в ЛК и ключ. Для PARTIAL_ID ЛК не обновляется с первой попытки."""
        if telegram_id == self.PARTIAL_ID and op_id not in self._partial_seen:
            self._partial_seen.add(op_id)
            done.add("key")
            return ("cabinet",)
        done.update(("cabinet", "key"))
        return ()

    def _subscribed_user(self, telegram_id: int) -> UserCard:
        user = self._users.get(telegram_id)
        if user is None or user.subscription is None:
            raise LookupError("у пользователя нет подписки")
        if telegram_id in (self.FAIL_ID, self.FAIL_ENABLE_ID):
            raise RuntimeError("демо: имитация сбоя при изменении подписки")
        return user

    async def extend_subscription(self, telegram_id: int, days: int, op_id: str) -> OpResult:
        user = self._subscribed_user(telegram_id)
        done = self._applied.setdefault(op_id, set())
        if "subscription" not in done:
            sub = user.subscription
            status = "active" if sub.status == "expired" else sub.status
            sub = replace(sub, status=status, expires_at=new_expiry(sub, days))
            self._users[telegram_id] = replace(user, subscription=sub)
            done.add("subscription")
        failed = self._finish(telegram_id, op_id, done)
        expires = self._users[telegram_id].subscription.expires_at
        return OpResult(ok=not failed, new_expires_at=expires, failed=failed)

    async def disable_subscription(self, telegram_id: int, op_id: str) -> OpResult:
        user = self._subscribed_user(telegram_id)
        done = self._applied.setdefault(op_id, set())
        if "subscription" not in done:
            if user.subscription.status != "disabled":
                sub = replace(user.subscription, status="disabled")
                self._users[telegram_id] = replace(user, subscription=sub)
            done.add("subscription")
        failed = self._finish(telegram_id, op_id, done)
        expires = self._users[telegram_id].subscription.expires_at
        return OpResult(ok=not failed, new_expires_at=expires, failed=failed)

    async def find_user(self, kind: str, value: str | int) -> UserCard | None:
        if kind == "id":
            return await self.get_user(int(value))
        needle = str(value).lower()
        for user in self._users.values():
            if kind == "username" and user.username and user.username.lower() == needle:
                return user
            if kind == "key" and user.subscription and user.subscription.sub_id.lower() == needle:
                return user
        return None

    async def grant_traffic(self, telegram_id: int, gb: float, op_id: str) -> OpResult:
        if telegram_id == self.FAIL_TRAFFIC_ID:
            raise RuntimeError("демо: имитация сбоя при выдаче трафика")
        user = self._subscribed_user(telegram_id)
        done = self._applied.setdefault(op_id, set())
        if "subscription" not in done:
            sub = user.subscription
            limit = (sub.traffic_limit_gb or 0.0) + gb
            self._users[telegram_id] = replace(user, subscription=replace(sub, traffic_limit_gb=limit))
            done.add("subscription")
        failed = self._finish(telegram_id, op_id, done)
        limit = self._users[telegram_id].subscription.traffic_limit_gb
        return OpResult(ok=not failed, failed=failed, new_limit_gb=limit)

    async def list_recipients(self, segment: str) -> list[int]:
        return sorted(u.telegram_id for u in self._users.values() if segment in segments_of(u))

    async def segment_counts(self) -> dict[str, int]:
        counts = {code: 0 for code, _ in SEGMENTS}
        for user in self._users.values():
            for code in segments_of(user):
                counts[code] += 1
        return counts

    async def enable_subscription(self, telegram_id: int, op_id: str) -> OpResult:
        user = self._subscribed_user(telegram_id)
        done = self._applied.setdefault(op_id, set())
        if "subscription" not in done:
            sub = user.subscription
            if sub.status == "disabled":
                alive = sub.expires_at > datetime.now(sub.expires_at.tzinfo)
                sub = replace(sub, status="active" if alive else "expired")
                self._users[telegram_id] = replace(user, subscription=sub)
            done.add("subscription")
        failed = self._finish(telegram_id, op_id, done)
        expires = self._users[telegram_id].subscription.expires_at
        return OpResult(ok=not failed, new_expires_at=expires, failed=failed)

class BackendRepository(Repository):


    def __init__(self):
        self.is_demo = False
        self.__backend_url=BACKEND_URL
        self.__backend_token=BACKEND_SECRET

    async def get_user(self, telegram_id: int) -> UserCard | None:
        """Пользователь по Telegram ID или None, если его нет в базе."""
        async with AsyncHTTPClient(base_url=self.__backend_url, secret_token=self.__backend_token) as api:
            payload = await api.get(f"/subscriptions/{telegram_id}")
            dto = SubscriptionDTO(payload)
            card = parsers.dto_to_user_card(
                dto,
            )
            print(user.json())


_repo: Repository = BackendRepository()


def get_repository() -> Repository:
    return _repo
