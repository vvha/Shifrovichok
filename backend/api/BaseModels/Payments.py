from typing import Optional

from pydantic import BaseModel


class PaymentCreateRequest(BaseModel):
    tg_id: Optional[int] = None
    client_id: Optional[int] = None
    transaction_id: str
    price: float
    operation_type: str
    payment_system: str = "platega"
    provider_payment_id: Optional[str] = None
    operation_data: dict = {}


class PaymentStatusUpdate(BaseModel):
    status: str
    provider_payment_id: Optional[str] = None
    payload: Optional[str] = None
    raw: Optional[dict] = None


class PaymentOperationPayload(BaseModel):
    tg_id: Optional[int] = None
    client_id: Optional[int] = None
    transaction_type: str
    plan: Optional[str] = None
    sum: float
    method: int
    promo_redemption: Optional[int] = None
