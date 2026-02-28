from dataclasses import dataclass, field
from dotenv import load_dotenv
import os
import json

load_dotenv()


def create_db_url():
    return (f"postgresql+asyncpg://"
            f"{os.getenv('POSTGRES_USER')}:"
            f"{os.getenv('POSTGRES_PASSWORD')}"
            f"@{os.getenv('DB_URL')}:"
            f"{os.getenv('DB_PORT')}/"
            f"{os.getenv('POSTGRES_DB')}")


@dataclass
class Config:
    SERVERS_CREDENTIALS: list[dict] = field(default_factory=lambda: json.loads(os.getenv("SERVERS_CREDENTIALS", "{}")))
    DATABASE_URL: str = create_db_url()
    # DATABASE_URL: str = f"postgresql+asyncpg://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@localhost:{os.getenv('DB_PORT')}/{os.getenv('POSTGRES_DB')}"
    BOT_URL: str = str(os.getenv("BOT_URL"))
    SUB_CONV_URL: str = str(os.getenv("SUB_CONV_URL"))
    TASK_DAYS_COMPARE: int = int(os.getenv("TASK_DAYS_COMPARE"))