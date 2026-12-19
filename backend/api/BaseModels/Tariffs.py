from typing import Optional

from pydantic import BaseModel, Field, field_validator

from backend.services.interfaces import SubscriptionPeriod


def _check_plan(v: str) -> str:
    try:
        SubscriptionPeriod(v)
    except ValueError:
        allowed = ", ".join(p.value for p in SubscriptionPeriod)
        raise ValueError(f"plan must be one of: {allowed}")
    return v


class TariffCreateRequest(BaseModel):
    plan: str
    price: float = Field(ge=0)

    @field_validator("plan")
    @classmethod
    def validate_plan(cls, v: str) -> str:
        return _check_plan(v)


class TariffUpdateRequest(BaseModel):
    plan: Optional[str] = None
    price: Optional[float] = Field(default=None, ge=0)

    @field_validator("plan")
    @classmethod
    def validate_plan(cls, v: Optional[str]) -> Optional[str]:
        return _check_plan(v) if v is not None else v
