"""Мелкие помощники для шаблонов: склонение, инициалы, цвет аватара, формат ID и дат."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

# Оттенки аватаров без зелёного, красного и жёлтого: эти цвета заняты статусами подписки
_AVATAR_HUES = (205, 225, 245, 265, 285, 305, 325, 190)


def ru_plural(n: int, forms: tuple[str, str, str]) -> str:
    """Форма слова для числа: 1 день, 2 дня, 5 дней."""
    n = abs(int(n))
    if 11 <= n % 100 <= 14:
        return forms[2]
    last = n % 10
    if last == 1:
        return forms[0]
    if 2 <= last <= 4:
        return forms[1]
    return forms[2]


def days_word(n: int) -> str:
    return ru_plural(n, ("день", "дня", "дней"))


def initials(name: str | None) -> str:
    """Первые буквы двух первых слов имени: «Иван Петров» -> «ИП». Без букв: цифра или «?»."""
    words = re.findall(r"[^\W\d_]+", name or "")
    if words:
        return "".join(w[0] for w in words[:2]).upper()
    digits = re.search(r"\d", name or "")
    return digits.group(0) if digits else "?"


def avatar_hue(user_id: int) -> int:
    return _AVATAR_HUES[int(user_id) % len(_AVATAR_HUES)]


def spaced(n: int) -> str:
    """100000001 -> «100 000 001» с неразрывными пробелами, чтобы ID не переносился."""
    return f"{int(n):,}".replace(",", "\u00a0")


def who(user) -> str:
    """«@ivan», а если username нет, то имя."""
    return f"@{user.username}" if user.username else user.first_name


_BACK_RE = re.compile(r"/(subscriptions|journal)(\?[A-Za-z0-9=&_.\-]*)?|/users/search")


def safe_back(raw: str | None) -> str | None:
    """Адрес возврата из параметра ?from=. Принимаются только наши экраны: список подписок и поиск.

    Чужие адреса, //host, javascript: и всё остальное отбрасывается, чтобы параметр нельзя было
    использовать для перенаправления на постороннюю страницу.
    """
    return raw if raw and _BACK_RE.fullmatch(raw) else None


def from_qs(origin: str | None, first: bool = True) -> str:
    """Хвост адреса «откуда открыли карточку»: «?from=…» или «&from=…». Пусто, если откуда неизвестно."""
    if not origin:
        return ""
    return ("?" if first else "&") + "from=" + quote(origin, safe="/")


def back_target(origin: str | None) -> str:
    """Куда ведёт «Назад» из карточки: в список, откуда открыли. Из поиска и при прямом входе в главное меню."""
    return origin if origin and origin.startswith(("/subscriptions", "/journal")) else "/"


def fmt_gb(value: float | None) -> str:
    """5.0 -> «5», 27.9 -> «27,9»."""
    if value is None:
        return "—"
    return f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}".replace(".", ",")


def fmt_ts(ts: float) -> str:
    """Время из журнала в часовом поясе панели: «20.09.2026 14:05»."""
    from . import config

    tz = timezone(timedelta(hours=config.TZ_HOURS))
    return datetime.fromtimestamp(ts, tz).strftime("%d.%m.%Y %H:%M")


def admin_name(admin_id: int) -> str:
    """Имя админа из ADMIN_NAMES, а если не задано, его Telegram ID."""
    from . import config

    return config.ADMIN_NAMES.get(admin_id, f"ID {admin_id}")


def fmt_date(value) -> str:
    return value.strftime("%d.%m.%Y") if value else "—"


def fmt_datetime(value) -> str:
    return value.strftime("%d.%m.%Y %H:%M") if value else "—"


def register(env) -> None:
    """Подключает помощники к окружению Jinja."""
    env.filters.update(
        d=fmt_date,
        dt=fmt_datetime,
        initials=initials,
        avatar_hue=avatar_hue,
        spaced=spaced,
        days_word=days_word,
        who=who,
        gb=fmt_gb,
        ts=fmt_ts,
        admin_name=admin_name,
    )
    env.globals.update(from_qs=from_qs, back_target=back_target, ts=fmt_ts, admin_name=admin_name)
