import logging
import time

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message

from bot.utils import HTTPClient, is_admin

logger = logging.getLogger("BOT Middleware")

BLOCKED_TEXT = "⛔ Доступ к сервису ограничен. Если это ошибка, напишите в поддержку: @shifrovichok_sup"


class BlacklistMiddleware(BaseMiddleware):
    """
    Не пускает в бота тех, кто в чёрном списке. Список хранит backend.
    Если backend не отвечает, пропускаем: сами действия всё равно идут через него.
    """

    TTL = 60

    def __init__(self) -> None:
        self._cache: dict[int, tuple[float, bool]] = {}

    async def _blocked(self, tg_id: int, backend_client: HTTPClient) -> bool:
        now = time.monotonic()
        cached = self._cache.get(tg_id)
        if cached and now - cached[0] < self.TTL:
            return cached[1]
        response = await backend_client.get(url=f"/access/{tg_id}", timeout=5)
        if response is None or response.status_code != 200:
            logger.warning(f"Не удалось проверить чёрный список для {tg_id}")
            return cached[1] if cached else False
        blocked = bool(response.json()["blocked"])
        self._cache[tg_id] = (now, blocked)
        return blocked

    async def __call__(self, handler, event, data):
        user = data.get("event_from_user")
        if user is None or is_admin(user.id) or not await self._blocked(user.id, data["backend_client"]):
            return await handler(event, data)
        if isinstance(event, CallbackQuery):
            await event.answer(BLOCKED_TEXT, show_alert=True)
        elif isinstance(event, Message):
            await event.answer(BLOCKED_TEXT)
        return None
