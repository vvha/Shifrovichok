from pydantic import BaseModel
from pydantic import BaseModel, field_validator, model_validator, ValidationInfo
from typing import Literal, Optional
from payment.utils import SubscriptionPeriod
from platega.platega import Platega

class CreatePaymentRequest(BaseModel):
    # Ровно один из двух: бот знает tg_id, личный кабинет - client_id
    tg_id: Optional[int] = None
    client_id: Optional[int] = None
    source: Literal["bot", "web"] = "bot"
    transaction_type: Literal["subscription", "reset-traffic"]
    plan: Optional[SubscriptionPeriod] = None
    sum: Optional[float] = None  # заполняет сервер, присланное значение игнорируется
    promo_redemption: Optional[int] = None  # тоже заполняет сервер: активация промокода на скидку
    method: int = Platega.METHOD_SBP_QR | Platega.METHOD_CARDS_RUB | Platega.METHOD_CRYPTO

    @field_validator('plan')
    @classmethod
    def validate_plan(cls, v: Optional[str], info: ValidationInfo) -> Optional[str]:
        transaction_type = info.data.get('transaction_type')
        if transaction_type == 'subscription' and v is None:
            raise ValueError('plan is required for subscription type')
        return v

    @model_validator(mode="after")
    def one_owner(self):
        if (self.tg_id is None) == (self.client_id is None):
            raise ValueError("provide exactly one of tg_id or client_id")
        return self
