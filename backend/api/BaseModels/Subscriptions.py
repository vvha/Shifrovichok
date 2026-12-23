from pydantic import BaseModel
import datetime
from backend.services.interfaces import SubscriptionPeriod


class SubscriptionRequest(BaseModel):
    period: SubscriptionPeriod = None
    expires_at: str = None
    tg_id: int | None = None
    client_id: int | None = None
    auto_renew: bool = False

class SubscriptionTraffic(BaseModel):

    tg_id: int
    trafficAmount: int

class Client(BaseModel):

    tg_id: int
    referrer_tg_id: int | None = None

class DeviceRevokeRequest(BaseModel):
    tg_id: int
    hwid: str