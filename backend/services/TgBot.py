from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from backend.services.HTTPService import HTTPService


# ---------- схемы из OpenAPI ----------

class Client(BaseModel):
    """Используется в /expired, /issued_sub, /renew, /increase_notify/error."""
    expireAt: datetime
    tgId: int


class ExpiringNotificationPayload(BaseModel):
    clients: list[Client]


class IncreaseNotificationPayload(BaseModel):
    tgId: int
    totalGB: str
    expireAt: int = 0


class TrafficResetRequest(BaseModel):
    tgId: int


class AdminNotifyPayload(BaseModel):
    message: str

import logging
from datetime import datetime

from pydantic import BaseModel


class TgBot:
    """
    Контроллер бота (уведомления через REST API).

    Все методы возвращают True при успешном ответе (2xx) и False иначе.
    Ошибки сети/парсинга не пробрасываются наверх — логируются и дают False,
    чтобы фоновые задачи (шедулеры) не падали из-за одного неудачного запроса.
    """

    def __init__(self, base_url: str, token: str) -> None:
        self.__base_url = base_url
        self.__token = token

        self.__client = HTTPService(base_url=base_url, token=token)

        self.logger = logging.getLogger("Telegram Bot Controller")
        self.logger.setLevel(logging.DEBUG)

    # ---------- низкоуровневый хелпер ----------

    async def _post(self, path: str, payload: BaseModel) -> bool:
        """
        Отправляет POST с JSON-телом (модель pydantic).
        Возвращает True, если HTTP 2xx.
        """
        try:
            # HTTPService сам бросает исключение на не-2xx и возвращает тело ответа, а не Response
            await self.__client.post(path, data=payload.model_dump(mode="json"))
        except Exception:
            self.logger.exception("TgBot: request to %s failed", path)
            return False
        self.logger.debug("TgBot: %s ok", path)
        return True

    # ---------- эндпоинты ----------

    async def increase_notify(
        self,
        tg_id: int,
        total_gb: str,
        expire_at: int = 0,
    ) -> bool:
        """
        POST /increase_notify
        Уведомление о докупке/увеличении трафика.
        """
        payload = IncreaseNotificationPayload(
            tgId=tg_id,
            totalGB=total_gb,
            expireAt=expire_at,
        )
        return await self._post("/increase_notify", payload)

    async def traffic_reset(self, tg_id: int) -> bool:
        """
        POST /traffic_reset
        Уведомление о сбросе трафика.
        """
        payload = TrafficResetRequest(tgId=tg_id)
        return await self._post("/traffic_reset", payload)

    async def increase_notify_error(self, tg_id: int, expire_at: datetime) -> bool:
        """
        POST /increase_notify/error
        Ошибка при увеличении трафика.
        """
        payload = Client(expireAt=expire_at, tgId=tg_id)
        return await self._post("/increase_notify/error", payload)

    async def admin_notify(self, message: str) -> bool:
        """
        POST /admin_notify
        Произвольное сообщение админу.
        """
        payload = AdminNotifyPayload(message=message)
        return await self._post("/admin_notify", payload)

    async def send_db_dump(self, tg_id: int, filename: str, content: bytes) -> bool:
        """
        POST /db_dump
        Отправка дампа БД файлом указанному пользователю (multipart).
        """
        try:
            await self.__client.post_file(
                "/db_dump",
                data={"tg_id": tg_id},
                files={"file": (filename, content, "application/gzip")},
            )
            return True
        except Exception:
            self.logger.exception("TgBot: db dump upload failed")
            return False

    async def send_expires(self, clients: list[Client] | list[dict]) -> bool:
        """
        POST /expires
        Уведомления о скором истечении подписки.
        """
        return await self._send_clients(path="/expires", clients=clients)

    async def send_expired(self, clients: list[Client] | list[dict]) -> bool:
        """
        POST /expired
        Уведомления об уже истёкшей подписке.
        """
        return await self._send_clients(path="/expired", clients=clients)

    async def send_limited(self, clients: list[Client] | list[dict]) -> bool:
        """
        POST /limited
        Уведомления о том, что трафик подписки закончился.
        """
        return await self._send_clients(path="/limited", clients=clients)

    async def issued_sub(self, tg_id: int, expire_at: datetime) -> bool:
        """
        POST /issued_sub
        Уведомление о выдаче новой подписки.
        """
        payload = Client(expireAt=expire_at, tgId=tg_id)
        return await self._post("/issued_sub", payload)

    async def renew(self, tg_id: int, expire_at: datetime) -> bool:
        """
        POST /renew
        Уведомление о продлении подписки.
        """
        payload = Client(expireAt=expire_at, tgId=tg_id)
        return await self._post("/renew", payload)

    # ---------- вспомогательное ----------

    async def _send_clients(
        self,
        path: str,
        clients: list[Client] | list[dict],
    ) -> bool:
        """
        Общий код для /expires и /expired — оба принимают ExpiringNotificationPayload.
        Принимает либо список pydantic-моделей Client, либо список dict'ов
        (удобно передавать результат маппинга из БД без промежуточной конвертации).
        """
        try:
            if clients and isinstance(clients[0], dict):
                clients = [Client(**c) for c in clients]
            payload = ExpiringNotificationPayload(clients=clients)
            return await self._post(path, payload)
        except Exception as e:
            raise