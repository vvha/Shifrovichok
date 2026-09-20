"""Вход в панель.

Схема: Telegram отдаёт странице подписанный initData -> сервер проверяет подпись
токеном бота и сверяет Telegram ID с ADMIN_IDS -> выдаёт подписанную cookie.
Каждый запрос к страницам панели проходит через require_admin().
"""
import hashlib
import hmac
import time

from aiogram.utils.web_app import safe_parse_webapp_init_data
from fastapi import Request

from . import config


class AuthRequired(Exception):
    """Нет действующей сессии: нужно пройти вход через Telegram."""


class Forbidden(Exception):
    """Сессия есть, но пользователь не администратор."""


def _sign(payload: str) -> str:
    # ключ для cookie отделён от токена бота и получен из него
    key = hmac.new(b"shifrovichok-admin-session", config.BOT_TOKEN.encode(), hashlib.sha256).digest()
    return hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()


def make_session(user_id: int) -> str:
    payload = f"{user_id}.{int(time.time()) + config.SESSION_TTL}"
    return f"{payload}.{_sign(payload)}"


def read_session(token: str | None) -> int | None:
    """Telegram ID из cookie либо None, если подпись неверна или срок истёк."""
    if not token or not config.BOT_TOKEN:  # без токена ключ подписи предсказуем: не доверяем
        return None
    try:
        user_id, expires, signature = token.split(".")
        if not hmac.compare_digest(signature, _sign(f"{user_id}.{expires}")):
            return None
        if int(expires) < time.time():
            return None
        return int(user_id)
    except ValueError:
        return None


def verify_init_data(init_data: str) -> int:
    """Telegram ID из подписанного initData. Бросает ValueError, если данные не годятся."""
    if not config.BOT_TOKEN:
        raise ValueError("BOT_TOKEN не задан")
    data = safe_parse_webapp_init_data(config.BOT_TOKEN, init_data)
    if data.user is None:
        raise ValueError("в initData нет user")
    if time.time() - data.auth_date.timestamp() > config.INIT_DATA_MAX_AGE:
        raise ValueError("initData устарел")
    return data.user.id


_PROXY_HEADERS = ("x-forwarded-for", "x-forwarded-host", "x-real-ip", "cf-connecting-ip", "forwarded")


def _is_direct_local(request: Request) -> bool:
    """Запрос пришёл с этого же компьютера напрямую, а не через nginx или туннель."""
    if request.client is None or request.client.host not in ("127.0.0.1", "::1"):
        return False
    return not any(h in request.headers for h in _PROXY_HEADERS)


def require_admin(request: Request) -> int:
    """Зависимость FastAPI: пропускает только администраторов, возвращает их Telegram ID."""
    # DEV_MODE работает только для локальных прямых запросов. Если флаг случайно
    # окажется включён на сервере, через nginx всё равно потребуется вход через Telegram.
    if config.DEV_MODE and _is_direct_local(request):
        return config.DEV_USER_ID
    user_id = read_session(request.cookies.get(config.COOKIE_NAME))
    if user_id is None:
        raise AuthRequired()
    if user_id not in config.ADMIN_IDS:
        raise Forbidden()
    return user_id
