"""Слой данных админ-панели.

Страницы работают только через интерфейс Repository. Сейчас подключена заглушка
с демо-данными. Когда будут модели БД, достаточно написать SqlRepository
с теми же тремя методами и вернуть его из get_repository().

Поля UserCard и Subscription пока условные: заменим на реальные из SF-31 и моделей.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

STATUS_RU = {"active": "Активна", "trial": "Пробная", "expired": "Истекла"}
SOON_DAYS = 7  # «скоро истекает»: осталось не больше стольких дней


@dataclass(frozen=True)
class Subscription:
    status: str  # "active" | "trial" | "expired"
    plan: str
    expires_at: datetime
    traffic_used_gb: float
    traffic_limit_gb: float | None  # None: безлимит
    devices: int

    @property
    def days_left(self) -> int:
        """Дней до окончания, округление вверх. 0 и меньше: срок уже вышел."""
        now = datetime.now(self.expires_at.tzinfo)
        return math.ceil((self.expires_at - now).total_seconds() / 86400)

    @property
    def expiring_soon(self) -> bool:
        return self.status in ("active", "trial") and 0 < self.days_left <= SOON_DAYS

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


class Repository(Protocol):
    is_demo: bool

    async def get_user(self, telegram_id: int) -> UserCard | None:
        """Пользователь по Telegram ID или None, если его нет в базе."""

    async def list_subscriptions(
        self, page: int, per_page: int, status: str
    ) -> tuple[list[UserCard], int]:
        """Страница подписок и общее число записей. status: all | active | soon | expired."""

    async def all_subscriptions(self) -> list[UserCard]:
        """Все подписки для выгрузки."""


class DemoRepository:
    """Демо-данные: 57 пользователей, ID 100000001 ... 100000057."""

    is_demo = True
    BROKEN_ID = 999  # на этом ID имитируется сбой базы, чтобы проверить экран ошибки

    def __init__(self) -> None:
        now = datetime.now().replace(microsecond=0)
        self._users: dict[int, UserCard] = {}
        for i in range(1, 58):
            if i % 9 == 0:
                sub = None  # пользователь без подписки
            else:
                status = "expired" if i % 4 == 0 else "trial" if i % 5 == 0 else "active"
                days = -i if status == "expired" else 3 if status == "trial" else i * 2
                sub = Subscription(
                    status=status,
                    plan="Пробная" if status == "trial" else "Месяц" if i % 2 else "3 месяца",
                    expires_at=now + timedelta(days=days),
                    traffic_used_gb=round((i * 1.7) % 48, 1),
                    traffic_limit_gb=None if i % 7 == 0 else 50.0,
                    devices=1 + i % 4,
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


_repo: Repository = DemoRepository()


def get_repository() -> Repository:
    return _repo
