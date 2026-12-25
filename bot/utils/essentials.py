from functools import wraps
from html import escape
from typing import Callable

from aiogram.types import Message

from bot.config import Config
from bot.models import Tariff
from .HTTPClient import HTTPClient

config = Config()

def is_admin(tg_id):
    return tg_id in config.ADMIN_IDS


def admin_required(func: Callable):
    """Декоратор для проверки прав администратора"""

    @wraps(func)
    async def wrapper(message: Message, *args, **kwargs):
        if message.from_user.id not in config.ADMIN_IDS:
            await message.answer("⛔ У вас нет прав для использования этой команды.")
            return
        return await func(message, *args, **kwargs)

    return wrapper

def bytes2gb(total_bytes:int):
    return round((total_bytes / (2 ** 30)), 2)


async def get_tariffs(backend_client: HTTPClient, tg_id: int | None = None) -> list[Tariff] | None:
    """С tg_id - цены для этого пользователя, с учётом его скидки."""
    async with backend_client as client:
        response = await client.get(url="/tariffs" if tg_id is None else f"/tariffs?tg_id={tg_id}")
        if response is None or response.status_code != 200:
            return None
        return [Tariff.model_validate(t) for t in response.json()]


def plan_label(plan: str) -> str:
    unit, _, num = plan.partition("_")
    n = int(num)
    if unit == "DAYS":
        forms = ("день", "дня", "дней")
    elif unit == "WEEKS":
        forms = ("неделя", "недели", "недель")
    else:
        forms = ("месяц", "месяца", "месяцев")
    if n % 10 == 1 and n % 100 != 11:
        word = forms[0]
    elif n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        word = forms[1]
    else:
        word = forms[2]
    return f"{n} {word}"


def strike(value: str) -> str:
    """Зачёркивание для кнопок: HTML в них не работает, поэтому накладываем черту на каждый символ."""
    return "".join(char + "\u0336" for char in value)


def tariff_label(tariff: Tariff) -> str:
    """Подпись кнопки: при скидке старая цена зачёркнута, справа новая."""
    if tariff.discountPrice is not None:
        return f"{tariff.name} — {strike(f'{tariff.price:g} ₽')} {tariff.discountPrice:g} ₽"
    return f"{tariff.name} — {tariff.price:g} ₽"


def tariff_label_html(tariff: Tariff) -> str:
    """То же для текста сообщения с parse_mode="HTML"."""
    name = escape(tariff.name)
    if tariff.discountPrice is not None:
        return f"{name} — <s>{tariff.price:g} ₽</s> {tariff.discountPrice:g} ₽"
    return f"{name} — {tariff.price:g} ₽"
