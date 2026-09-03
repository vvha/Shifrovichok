from datetime import datetime
from typing import List
from pydantic import BaseModel


class Client(BaseModel):
    expires_at: str = ""
    days_remaining: int = 0
    client_id: int


class ExpiringNotificationPayload(BaseModel):
    clients: List[Client]

class IncreaseNotificationPayload(BaseModel):
    client_id: int
    totalGB: str
    days_remaining: int = 0

class AdminNotifyPayload(BaseModel):
    message: str
