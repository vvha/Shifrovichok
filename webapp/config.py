"""Настройки админ-панели. Всё берётся из .env в корне проекта."""
import os

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # в Docker переменные приходят через env_file
    pass


def _parse_ids(raw: str) -> tuple[int, ...]:
    return tuple(int(x) for x in raw.replace(" ", "").split(",") if x)


# ВАЖНО: проверьте, как переменная с токеном бота называется в вашем .env
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_IDS = _parse_ids(os.getenv("ADMIN_IDS", ""))

# Прокси для запросов панели к Telegram: те же переменные, что и у бота
USE_PROXY = os.getenv("USE_PROXY_FOR_BOT", "").lower() in ("true", "1", "yes", "on", "y")
TELEGRAM_PROXY_FOR_BOT = os.getenv("TELEGRAM_PROXY_FOR_BOT", "")

# Префикс URL, под которым панель доступна за nginx, например https://домен/admin/.
# Пустая строка: панель живёт на отдельном поддомене.
BASE_PATH = os.getenv("WEBAPP_BASE_PATH", "/admin").rstrip("/")

# Только для проверки в обычном браузере: запросы с этого же компьютера (localhost)
# пускают без Telegram под первым админом. Через nginx и туннели флаг не действует.
# В проде всё равно держите выключенным (WEBAPP_DEV_MODE=0 или переменной нет).
DEV_MODE = os.getenv("WEBAPP_DEV_MODE", "0") == "1"
DEV_USER_ID = ADMIN_IDS[0] if ADMIN_IDS else 0

INIT_DATA_MAX_AGE = 24 * 3600  # насколько свежим должен быть initData при входе
SESSION_TTL = 12 * 3600  # время жизни сессии (cookie)
COOKIE_NAME = "shf_admin"
