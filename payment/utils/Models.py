from pydantic import BaseModel
from pydantic import BaseModel, field_validator, ValidationInfo
from typing import Literal, Optional
from payment.utils import SubscriptionPeriod
from platega.platega import Platega

class CreatePaymentRequest(BaseModel):
    tg_id: int
    transaction_type: Literal["subscription", "traffic"]
    plan: Optional[SubscriptionPeriod] = None
    totalGB: Optional[int] = None
    sum: float
    method: int = Platega.METHOD_SBP_QR | Platega.METHOD_CARDS_RUB | Platega.METHOD_CRYPTO

    @field_validator('plan')
    @classmethod
    def validate_plan(cls, v: Optional[str], info: ValidationInfo) -> Optional[str]:
        transaction_type = info.data.get('transaction_type')
        if transaction_type == 'subscription' and v is None:
            raise ValueError('plan is required for subscription type')
        return v

    @field_validator('totalGB')
    @classmethod
    def validate_total_gb(cls, v: Optional[int], info: ValidationInfo) -> Optional[int]:
        transaction_type = info.data.get('transaction_type')
        if transaction_type == 'traffic' and v is None:
            raise ValueError('totalGB is required for traffic type')
        return v