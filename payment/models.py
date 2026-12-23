from pydantic import BaseModel, Field, field_validator
from typing import Optional, Literal, Any
from uuid import UUID


class PlategaPaymentPayload(BaseModel):
    tg_id: Optional[int] = None
    client_id: Optional[int] = None
    transaction_type: str
    plan: Optional[str] = None
    sum: float
    method: int


class PlategaPayment(BaseModel):
    id: UUID
    amount: float
    currency: str
    status: str
    paymentMethod: int
    payload: str
    test_event: Optional[str] = None
    _parsed_payload: Optional[PlategaPaymentPayload] = None

    @field_validator("payload")
    @classmethod
    def validate_payload(cls, v: str) -> str:
        # Проверяем, что payload — валидный JSON
        try:
            PlategaPaymentPayload.model_validate_json(v)
        except Exception as e:
            raise ValueError(f"Invalid payload JSON: {e}")
        return v

    @property
    def payload_data(self) -> PlategaPaymentPayload:
        return PlategaPaymentPayload.model_validate_json(self.payload)
