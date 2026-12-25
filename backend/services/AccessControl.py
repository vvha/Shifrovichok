"""Кому закрыт доступ и как часто можно создавать ссылки на оплату."""
import asyncio
import logging
import math
import os
import re
import time
from collections import deque

import httpx

DEFAULT_BLACKLIST_URL = "https://raw.githubusercontent.com/BEDOLAGA-DEV/VPN-BLACKLIST/main/blacklist.txt"
# Строка списка: "123456789 # причина"
_LINE = re.compile(r"\s*(\d{5,20})(?=\s|#|,|;|$)")
MAX_LIST_BYTES = 5_000_000
NOTIFY_EVERY = 24 * 3600


def parse_ids(text: str) -> frozenset[int]:
    return frozenset(int(match.group(1)) for line in text.splitlines() if (match := _LINE.match(line)))


def _env_ids(name: str) -> set[int]:
    return {int(value) for value in re.findall(r"\d+", os.getenv(name, ""))}


class Blacklist:
    """
    Чёрный список Telegram ID из внешнего файла. Действует только на клиентов с tg_id.
    Админы и BLACKLIST_ALLOW_IDS не блокируются никогда. Если файл не скачался или
    в нём нет ни одного ID, остаётся прежний список.
    """

    def __init__(self, tg_bot) -> None:
        self.url = os.getenv("BLACKLIST_URL", DEFAULT_BLACKLIST_URL).strip()
        self.allowed = _env_ids("ADMIN_IDS") | _env_ids("BLACKLIST_ALLOW_IDS")
        self._ids: frozenset[int] = frozenset()
        self._tg_bot = tg_bot
        self._notified: dict[tuple[int, str], float] = {}
        self._tasks: set[asyncio.Task] = set()
        self.logger = logging.getLogger("Blacklist")

    async def refresh(self) -> None:
        if not self.url:
            return
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
                response = await client.get(self.url)
                response.raise_for_status()
            if len(response.content) > MAX_LIST_BYTES:
                raise ValueError("слишком большой файл")
            ids = parse_ids(response.content.decode("utf-8-sig", errors="replace"))
            if not ids:
                raise ValueError("в файле нет ни одного ID")
        except Exception as e:
            self.logger.error(f"Чёрный список не обновлён, действует прежний ({len(self._ids)} ID): {e}")
            return
        self._ids = ids
        self.logger.info(f"Чёрный список обновлён: {len(ids)} ID")

    def blocked(self, tg_id: int | None) -> bool:
        return tg_id is not None and tg_id in self._ids and tg_id not in self.allowed

    def notify(self, tg_id: int, event: str) -> None:
        """Сообщает админу не чаще раза в сутки на человека и событие, не задерживая ответ."""
        now = time.monotonic()
        if now - self._notified.get((tg_id, event), -NOTIFY_EVERY) < NOTIFY_EVERY:
            return
        self._notified[(tg_id, event)] = now
        task = asyncio.create_task(self._send(
            f"Чёрный список: tg_id {tg_id} {event}. Отключить VPN: /disable_sub {tg_id}"))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _send(self, message: str) -> None:
        try:
            await self._tg_bot.admin_notify(message)
        except Exception as e:
            self.logger.error(f"Не удалось сообщить админу: {e}")


class SlidingLimiter:
    """Не больше limit действий за скользящее окно на клиента. limit=0 выключает ограничение."""

    def __init__(self, limit: int, window: int) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[int, deque[float]] = {}

    def take(self, client_id: int) -> int:
        """0 - можно (попытка учтена), иначе сколько секунд ждать."""
        if self.limit <= 0:
            return 0
        now = time.monotonic()
        hits = self._hits.setdefault(client_id, deque())
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            return math.ceil(hits[0] + self.window - now)
        hits.append(now)
        return 0

    def refund(self, client_id: int) -> None:
        """Действие не состоялось: попытку не засчитываем."""
        if hits := self._hits.get(client_id):
            hits.pop()


def payment_limiter() -> SlidingLimiter:
    """Ссылки на оплату: по умолчанию 10 за 30 минут."""
    return SlidingLimiter(int(os.getenv("PAYMENT_LINK_LIMIT") or 10),
                          int(os.getenv("PAYMENT_LINK_WINDOW_MINUTES") or 30) * 60)


def promo_limiter() -> SlidingLimiter:
    """Неудачные попытки ввести промокод: по умолчанию 5 за 15 минут, чтобы коды не подбирали."""
    return SlidingLimiter(int(os.getenv("PROMO_ATTEMPTS") or 5), 15 * 60)


def reissue_limiter() -> SlidingLimiter:
    """Перевыпуск ссылки подписки клиентом: по умолчанию 3 раза в сутки."""
    return SlidingLimiter(int(os.getenv("REISSUE_LIMIT") or 3), 24 * 3600)
