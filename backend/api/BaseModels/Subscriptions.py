from pydantic import BaseModel
import datetime
from backend.services.interfaces import SubscriptionPeriod


class SubscriptionRequest(BaseModel):
    period: SubscriptionPeriod = None
    expires_at: str = None
    tg_id: int
    auto_renew: bool = False

class SubscriptionTraffic(BaseModel):

    tg_id: int
    trafficAmount: int

class Client(BaseModel):

    tg_id: int

class DeviceRevokeRequest(BaseModel):
    tg_id: int
    hwid: str