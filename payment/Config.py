import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # API Keys
    TRIBUTE_KEY = os.getenv("TRIBUTE_KEY")
    # PLATEGA_KEY = os.getenv("PLATEGA_KEY")

    # Bot token (если есть)
    # BOT_TOKEN = os.getenv("BOT_TOKEN")

    # Webhook paths
    TRIBUTE_WEBHOOK_PATH = "/tribute"
    PLATEGA_WEBHOOK_PATH = "/webhook/platega"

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