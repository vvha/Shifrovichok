"""Выгрузка подписок в CSV, который корректно открывается в русской версии Excel."""
import csv
import io

from .repository import STATUS_RU, UserCard

HEADERS = [
    "Telegram ID",
    "Имя",
    "Username",
    "Статус",
    "Тариф",
    "Действует до",
    "Трафик, ГБ",
    "Лимит, ГБ",
    "Устройства",
]


def _text(value: object) -> str:
    """Текстовое поле. Значения, похожие на формулу Excel, помечаем апострофом."""
    s = "" if value is None else str(value)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


def _num(value: float | None) -> str:
    return "безлимит" if value is None else f"{value:.1f}".replace(".", ",")


def build_csv(users: list[UserCard]) -> bytes:
    """Разделитель «;», запятая в дробях и BOM в начале, чтобы Excel не ломал кодировку."""
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    writer.writerow(HEADERS)
    for u in users:
        s = u.subscription
        if s is None:
            continue
        writer.writerow(
            [
                u.telegram_id,
                _text(u.first_name),
                _text(u.username),
                STATUS_RU.get(s.status, s.status),
                _text(s.plan),
                s.expires_at.strftime("%d.%m.%Y"),
                _num(s.traffic_used_gb),
                _num(s.traffic_limit_gb),
                s.devices,
            ]
        )
    return buf.getvalue().encode("utf-8-sig")
