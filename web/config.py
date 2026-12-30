import os
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()


class Config:
    def __init__(self) -> None:
        env = os.getenv
        self.WEB_URL = env("WEB_URL", "").rstrip("/")
        self.BACKEND_URL = env("BACKEND_URL", "").rstrip("/")
        self.PAYMENT_URL = env("PAYMENT_URL", "").rstrip("/")
        self.SECRET = env("BACKEND_X_SECRET_KEY", "")
        self.DEVICES_LIMIT = int(env("DEVICES_LIMIT") or 8)
        self.BOT_USERNAME = env("BOT_USERNAME", "").lstrip("@")

        # Поддержка на странице «Аккаунт»; пустое значение не показываем
        self.EMAIL = env("EMAIL", "").strip()
        # Имя аккаунта в Telegram. Примем и @name, и ссылку целиком
        self.SUPPORT_URL = env("SUPPORT_URL", "").strip().rstrip("/").split("/")[-1].lstrip("@")

        self.SMTP_HOST = env("SMTP_HOST", "")
        self.SMTP_PORT = int(env("SMTP_PORT") or 587)
        self.SMTP_USER = env("SMTP_USER", "")
        self.SMTP_PASSWORD = env("SMTP_PASSWORD", "")
        self.SMTP_FROM = env("SMTP_FROM", "") or self.SMTP_USER
        # TLS с первого байта: всегда на 465, для другого порта включается этой настройкой
        self.SMTP_SSL = self.SMTP_PORT == 465 or env("SMTP_SSL", "").lower() == "true"
        # Отключать только для локального тестового сервера
        self.SMTP_STARTTLS = env("SMTP_STARTTLS", "true").lower() != "false"

        self.TELEGRAM_CLIENT_ID = env("TELEGRAM_CLIENT_ID", "")
        self.TELEGRAM_CLIENT_SECRET = env("TELEGRAM_CLIENT_SECRET", "")
        self.TELEGRAM_ISSUER = env("TELEGRAM_ISSUER", "https://oauth.telegram.org").rstrip("/")

        if not self.SECRET:
            raise RuntimeError("BACKEND_X_SECRET_KEY не задан")
        if urlsplit(self.WEB_URL).scheme not in ("http", "https"):
            raise RuntimeError("WEB_URL не задан (пример: https://cabinet.example.com)")

    @property
    def email_enabled(self) -> bool:
        return bool(self.SMTP_HOST and self.SMTP_FROM)

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.TELEGRAM_CLIENT_ID and self.TELEGRAM_CLIENT_SECRET)
