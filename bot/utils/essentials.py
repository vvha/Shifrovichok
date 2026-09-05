from functools import wraps
from typing import Callable

from aiogram.types import Message

from bot.config import Config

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