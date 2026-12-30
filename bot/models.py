from pydantic import BaseModel
from datetime import datetime

class SubscriptionRequest(BaseModel):
    tg_id: int

class SubscriptionResponse(BaseModel):
    clientId: int
    tgId: int
    username: str
    subId: int
    uuid: str
    url: str  # ссылку собирает backend
    expireAt: datetime
    autoRenew: bool
    isActive: bool

class Tariff(BaseModel):
    id: int
    plan: str
    price: float
    name: str
    commission: float = 0  # комиссия платёжной системы в %, приходит только админу
    # Есть только когда клиенту положена скидка
    discountPrice: float | None = None
    discountPercent: int | None = None
    discountSource: str | None = None  # referral | promo
    promoCode: str | None = None


class Payment(BaseModel):
    id: int
    transactionId: str
    price: float
    operationType: str
    operationData: dict
    status: str
    issuedAt: datetime
    completedAt: datetime | None = None


class PaymentsPage(BaseModel):
    items: list[Payment]
    page: int
    pages: int


class ReferralStats(BaseModel):
    invited: int
    paid: int
    active: int
    earned_days: int
    pending_days: int
    days_per_month: int
    discount_percent: int
    my_discount: int
