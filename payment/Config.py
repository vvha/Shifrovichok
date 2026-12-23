import os
from dotenv import load_dotenv

load_dotenv()


def get_bool_env(var_name: str, default: bool = False) -> bool:
    """Безопасное получение булевой переменной окружения"""
    value = os.getenv(var_name)
    if value is None:
        return default

    # Приводим к нижнему регистру и проверяем
    return value.lower() in ('true', '1', 'yes', 'on', 'y')

class Config:
    # API Keys
    TRIBUTE_KEY = os.getenv("TRIBUTE_KEY")
    PLATEGA_SECRET_KEY = os.getenv("PLATEGA_SECRET_KEY")
    BACKEND_X_SECRET_KEY: str = str(os.getenv("BACKEND_X_SECRET_KEY"))

    PLATEGA_MERCHANT_ID = os.getenv("PLATEGA_MERCHANT_ID")

    BOT_URL = os.getenv("BOT_URL")
    BOT_X_SECRET_KEY = str(os.getenv("BOT_X_SECRET_KEY"))

    # Bot token (если есть)
    # BOT_TOKEN = os.getenv("BOT_TOKEN")
    BACKEND_URL = str(os.getenv("BACKEND_URL"))
    REQUIRE_AUTH = get_bool_env("REQUIRE_AUTH", default=False)

    # Platega payment settings
    PLATEGA_AMOUNT = float(os.getenv("PLATEGA_AMOUNT", "299"))
    PLATEGA_CURRENCY = os.getenv("PLATEGA_CURRENCY", "RUB")
    PLATEGA_RETURN_URL = os.getenv("PLATEGA_RETURN_URL", "")
    PLATEGA_FAILED_URL = os.getenv("PLATEGA_FAILED_URL", "")

    # Цена сброса трафика. В боте показывается RESET_TRAFFIC_PRICE из bot/handlers/subscription.py
    RESET_TRAFFIC_PRICE = float(os.getenv("RESET_TRAFFIC_PRICE", "70"))

    # Адрес личного кабинета
    WEB_URL = os.getenv("WEB_URL", "")

    # Webhook paths
    TRIBUTE_WEBHOOK_PATH = "/tribute"
    PLATEGA_WEBHOOK_PATH = "/platega"

    @classmethod
    def validate(cls):
        """Проверка наличия всех необходимых ключей"""
        missing = []
        if not cls.TRIBUTE_KEY:
            missing.append("TRIBUTE_KEY")
        # if not cls.PLATEGA_KEY:
        #     missing.append("PLATEGA_KEY")

        if missing:
            raise ValueError(f"Missing environment variables: {', '.join(missing)}")