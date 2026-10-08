from datetime import datetime
from typing import List
from pydantic import BaseModel


class Client(BaseModel):
    expireAt: datetime
    client_id: int

class Subscription(BaseModel):
    tg_id: int
    expireAt: datetime
    status: str
    shortUuid:str


class ExpiringNotificationPayload(BaseModel):
    clients: List[Client]

class IncreaseNotificationPayload(BaseModel):
    client_id: int
    totalGB: str
    days_remaining: int = 0

class AdminNotifyPayload(BaseModel):
    message: str
