"""Отправка сообщений пользователям от имени бота.

TelegramMessenger шлёт по-настоящему. DemoMessenger только имитирует отправку: демо-пользователи
не настоящие, и Telegram отвечал бы на них ошибками.
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass

from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter

log = logging.getLogger("webapp.messenger")

REASON_RU = {
    "blocked": "Пользователь заблокировал бота или ещё не запускал его.",
    "not_found": "Чат с пользователем не найден.",
    "error": "Telegram не принял сообщение.",
}


@dataclass(frozen=True)
class SendResult:
    ok: bool
    reason: str | None = None  # blocked | not_found | error


class TelegramMessenger:
    def __init__(self, bot) -> None:
        self.bot = bot

    async def send(self, chat_id: int, text: str) -> SendResult:
        for attempt in range(3):
            try:
                await self.bot.send_message(chat_id=chat_id, text=text)  # без разметки: текст уходит как есть
                return SendResult(True)
            except TelegramRetryAfter as exc:  # лимит Telegram: ждём и пробуем снова
                await asyncio.sleep(exc.retry_after + 1)
            except TelegramForbiddenError:
                return SendResult(False, "blocked")
            except TelegramBadRequest as exc:
                reason = "not_found" if "chat not found" in str(exc).lower() else "error"
                log.warning("Telegram отклонил сообщение для %s: %s", chat_id, exc)
                return SendResult(False, reason)
            except TelegramAPIError:
                log.exception("не удалось отправить сообщение %s", chat_id)
                return SendResult(False, "error")
        return SendResult(False, "error")


class DemoMessenger:
    """Имитация: часть пользователей «заблокировала бота», у части «ошибка Telegram»."""

    async def send(self, chat_id: int, text: str) -> SendResult:
        await asyncio.sleep(0)
        if chat_id % 11 == 0:
            return SendResult(False, "blocked")
        if chat_id % 23 == 0:
            return SendResult(False, "error")
        return SendResult(True)


@asynccontextmanager
async def open_messenger(simulated: bool):
    """Отправитель на время одной операции. simulated=True: имитация без обращения к Telegram."""
    if simulated:
        yield DemoMessenger()
        return
    from .telegram import make_bot

    bot = make_bot()
    try:
        yield TelegramMessenger(bot)
    finally:
        await bot.session.close()
