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
    expireAt: datetime
    autoRenew: bool
    isActive: bool

class Tariff(BaseModel):
    id: int
    plan: str
    price: float
    name: str