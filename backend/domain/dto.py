from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True, frozen=True)
class SubscriptionDto:
    sub_id: str          # UUID подписки (внешний)
    tg_id: int
    email: str
    expires_at: datetime
    auto_renew: bool
    is_active: bool
    total_gb: float


@dataclass(slots=True, frozen=True)
class SubscriptionCreateDto:
    tg_id: int
    sub_id: str
    email: str
    expires_at: datetime
    auto_renew: bool = False
    total_gb: float = 20 * 1024**3


@dataclass(slots=True, frozen=True)
class SubscriptionRenewDto:
    sub_id: str
    expires_at: datetime | None = None
    auto_renew: bool | None = None
    total_gb: float | None = None