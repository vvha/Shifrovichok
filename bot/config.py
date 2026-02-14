from dataclasses import dataclass, field
from dotenv import load_dotenv
import os

load_dotenv()


@dataclass
class Config:
    BOT_TOKEN: str = os.getenv("BOT_TOKEN")
    ADMIN_IDS: list[int] = field(default_factory=lambda: list(
        map(int, os.getenv("ADMIN_IDS", "").split(","))
    ))
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///bot.db")
    SUB_CONV_URL: str = os.getenv("SUB_CONV_URL")
