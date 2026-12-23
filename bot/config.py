from dataclasses import dataclass, field
from dotenv import load_dotenv
import os

load_dotenv()

def get_bool_env(var_name: str, default: bool = False) -> bool:
    """Безопасное получение булевой переменной окружения"""
    value = os.getenv(var_name)
    if value is None:
        return default

    # Приводим к нижнему регистру и проверяем
    return value.lower() in ('true', '1', 'yes', 'on', 'y')


@dataclass
class Config:
    BOT_TOKEN: str = os.getenv("BOT_TOKEN")
    ADMIN_IDS: list[int] = field(default_factory=lambda: list(
        map(int, os.getenv("ADMIN_IDS", "").split(","))
    ))
    SUB_CONV_URL: str = os.getenv("SUB_CONV_URL")
    TELEGRAM_PROXY: list[str] = field(default_factory=lambda: list(
        map(str, os.getenv("TELEGRAM_PROXY", "").split(","))
    ))
    DEVICES_LIMIT: int = int(os.getenv("DEVICES_LIMIT"))

    TELEGRAM_PROXY_FOR_BOT: str = os.getenv("TELEGRAM_PROXY_FOR_BOT")
    USE_PROXY: bool = get_bool_env("USE_PROXY_FOR_BOT")
    PAYMENT_URL: str = os.getenv("PAYMENT_URL", "")
    # Адрес личного кабинета; пусто - кнопку в меню не показываем
    WEB_URL: str = os.getenv("WEB_URL", "").rstrip("/")
    BACKEND_URL: str = os.getenv("BACKEND_URL", "")
    BACKEND_X_SECRET_KEY: str = str(os.getenv("BACKEND_X_SECRET_KEY"))
    BOT_X_SECRET_KEY: str = str(os.getenv("BOT_X_SECRET_KEY"))