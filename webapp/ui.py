"""Мелкие помощники для шаблонов: склонение, инициалы, цвет аватара, формат ID и дат."""
from __future__ import annotations

import re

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
    )
