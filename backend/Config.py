from dataclasses import dataclass, field
from dotenv import load_dotenv
import os
import json

load_dotenv()

def get_bool_env(var_name: str, default: bool = False) -> bool:
    """Безопасное получение булевой переменной окружения"""
    value = os.getenv(var_name)
    if value is None:
        return default

    # Приводим к нижнему регистру и проверяем
    return value.lower() in ('true', '1', 'yes', 'on', 'y')

def create_db_url() -> str:
    return (f"postgresql+asyncpg://"
            f"{os.getenv('POSTGRES_USER')}:"
            f"{os.getenv('POSTGRES_PASSWORD')}"
            f"@{os.getenv('DB_URL')}:"
            f"{os.getenv('DB_PORT')}/"
            f"{os.getenv('POSTGRES_DB')}")


@dataclass
class Config:
    SERVERS_CREDENTIALS: list[dict] = field(default_factory=lambda: json.loads(os.getenv("SERVERS_CREDENTIALS", "{}")))
    SERVERS: list[dict] = field(default_factory=lambda: json.loads(os.getenv("API_KEYS", "[]")))
    DATABASE_URL: str = str(create_db_url())
    # DATABASE_URL: str = f"postgresql+asyncpg://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@localhost:{os.getenv('DB_PORT')}/{os.getenv('POSTGRES_DB')}"
    BOT_URL: str = str(os.getenv("BOT_URL"))
    SUB_CONV_URL: str = str(os.getenv("SUB_CONV_URL"))
    TASK_DAYS_COMPARE: int = int(os.getenv("TASK_DAYS_COMPARE"))
    CHECK_EXPIRY_IMMEDIATELY: bool = get_bool_env("CHECK_EXPIRY_IMMEDIATELY")
    X_SECRET_KEY: str = str(os.getenv("BACKEND_X_SECRET_KEY"))
    SERVERS_WITH_LIMIT_LIST: list[str] = field(default_factory=lambda: list(map(str, os.getenv("SERVERS_WITH_LIMIT_LIST", "").split(","))))