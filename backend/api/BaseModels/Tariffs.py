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


def _check_name(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("name must not be empty")
    return v


class TariffCreateRequest(BaseModel):
    plan: str
    price: float = Field(ge=0)
    name: str
    commission: float = Field(default=0, ge=0, lt=100)

    @field_validator("plan")
    @classmethod
    def validate_plan(cls, v: str) -> str:
        return _check_plan(v)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _check_name(v)


class TariffUpdateRequest(BaseModel):
    plan: Optional[str] = None
    price: Optional[float] = Field(default=None, ge=0)
    name: Optional[str] = None
    commission: Optional[float] = Field(default=None, ge=0, lt=100)

    @field_validator("plan")
    @classmethod
    def validate_plan(cls, v: Optional[str]) -> Optional[str]:
        return _check_plan(v) if v is not None else v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        return _check_name(v) if v is not None else v
