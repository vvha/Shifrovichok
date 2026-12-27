from datetime import datetime, timezone, timedelta
from typing import List
from pydantic import BaseModel


class Client(BaseModel):
    expireAt: datetime
    tgId: int  # Укажите нужный тип, например int или str

    def days_remaining(self) -> int:
        """Возвращает количество полных дней до окончания подписки/действия, 0 - меньше суток.

        Округляем до часа: уведомление «за 48 часов» приходит чуть позже, но это всё ещё 2 дня.
        """
        # Если expireAt содержит информацию о таймзоне (aware),
        # используем datetime.now(timezone.utc) во избежание ошибок сравнения.
        if self.expireAt.tzinfo is not None:
            now = datetime.now(timezone.utc)
        else:
            now = datetime.now()

        # Находим разницу во времени
        delta = self.expireAt - now
        return max(round(delta.total_seconds() / 3600) // 24, 0)

class Subscription(BaseModel):
    tg_id: int
    expireAt: datetime
    status: str
    shortUuid:str


class ExpiringNotificationPayload(BaseModel):
    clients: List[Client]

class IncreaseNotificationPayload(BaseModel):
    tgId: int
    totalGB: str
    expireAt: int = 0

class TrafficResetRequest(BaseModel):
    tgId: int

class AdminNotifyPayload(BaseModel):
    message: str
