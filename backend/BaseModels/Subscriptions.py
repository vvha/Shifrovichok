from pydantic import BaseModel
from backend.services.interfaces import SubscriptionPeriod


class SubscriptionRequest(BaseModel):
    period: SubscriptionPeriod
    tg_id: int