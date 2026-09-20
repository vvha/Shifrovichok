"""Управление подпиской: проверки, тексты экранов и выполнение операций.

Здесь нет веб-кода, поэтому логика проверяется тестами без запуска сервера.
"""
from __future__ import annotations

import math
import re
from datetime import datetime

from . import config
from .messenger import REASON_RU, open_messenger
from .operations import Operation
from .repository import OP_PARTS, SEGMENT_LABELS, OpResult, Repository, Subscription, UserCard, new_expiry
from .ui import days_word, fmt_date, fmt_gb, who

PRESET_DAYS = (3, 7, 30)
MIN_DAYS, MAX_DAYS = 1, 365
_DAYS_RE = re.compile(r"[0-9]{1,3}")

PRESET_GB = (5, 10, 20)  # те же объёмы, что пользователь докупает в боте
MIN_GB, MAX_GB = 1, 500
_GB_RE = re.compile(r"[0-9]{1,3}")

# Запрос в поиске: Telegram ID, @username или ключ подписки (сам или в виде ссылки)
_ID_RE = re.compile(r"[0-9]{1,16}")
_UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_LINK_RE = re.compile(r".*/sub/([A-Za-z0-9_-]{6,64})/?(?:[?#].*)?")
_USERNAME_RE = re.compile(r"@?([A-Za-z][A-Za-z0-9_]{4,31})")

# Операции, которые меняют подписку и потому проверяются на устаревание перед выполнением
SUBSCRIPTION_KINDS = ("extend", "disable", "enable", "traffic")

PART_LABELS = {
    "traffic": {"subscription": "лимит в подписке", "cabinet": "лимит в ЛК", "key": "лимит ключа"},
    "extend": {"subscription": "срок подписки", "cabinet": "доступ в ЛК", "key": "ключ пользователя"},
    "disable": {"subscription": "статус подписки", "cabinet": "доступ в ЛК", "key": "ключ пользователя"},
    "enable": {"subscription": "статус подписки", "cabinet": "доступ в ЛК", "key": "ключ пользователя"},
}


def parse_days(raw: str | None) -> int | None:
    """Целое число дней от 1 до 365 либо None. Знаки, дроби, пробелы внутри и не-ASCII цифры не принимаются."""
    text = (raw or "").strip()
    if not _DAYS_RE.fullmatch(text):
        return None
    days = int(text)
    return days if MIN_DAYS <= days <= MAX_DAYS else None


def parse_gb(raw: str | None) -> int | None:
    """Целое число ГБ от 1 до 500 либо None."""
    text = (raw or "").strip()
    if not _GB_RE.fullmatch(text):
        return None
    gb = int(text)
    return gb if MIN_GB <= gb <= MAX_GB else None


def parse_search(raw: str | None) -> tuple[str, str | int] | None:
    """Что ввёл админ в поиске: ("id", 123), ("username", "ivan"), ("key", "uuid") или None."""
    text = (raw or "").strip()
    if not text or len(text) > 300:
        return None
    if _ID_RE.fullmatch(text):
        return "id", int(text)
    link = _LINK_RE.fullmatch(text)
    key = link.group(1) if link else text if _UUID_RE.fullmatch(text) else None
    if key:
        return "key", key.lower() if _UUID_RE.fullmatch(key) else key
    name = _USERNAME_RE.fullmatch(text)
    if name:
        return "username", name.group(1)
    return None


def preset_text(preset: str | None, sub_link: str | None) -> str:
    """Готовый текст сообщения. Сейчас один: ссылка для подключения."""
    if preset == "link" and sub_link:
        return f"🔗 Ссылка для подключения:\n{sub_link}"
    return ""


def unavailable_reason(action: str, sub: Subscription | None) -> str | None:
    """Почему действие недоступно, либо None, если его можно выполнять."""
    if action == "message":
        return None  # написать можно любому, кто есть в базе бота, подписка не нужна
    if sub is None:
        return "У пользователя нет подписки."
    if action == "extend" and not sub.can_extend:
        return "Подписка отключена, продлить её нельзя."
    if action == "disable" and not sub.can_disable:
        return "Отключить можно только активную подписку."
    if action == "enable" and not sub.can_enable:
        return "Включить можно только отключённую подписку."
    if action == "traffic" and not sub.can_grant_traffic:
        if sub.status in ("active", "trial"):
            return "У пользователя безлимитный трафик, выдавать нечего."
        return "Выдать трафик можно только активной подписке."
    return None


# --- экраны подтверждения -----------------------------------------------------


def extend_view(user: UserCard, days: int) -> dict:
    sub = user.subscription
    return {
        "title": "Подтвердите продление",
        "rows": [
            ("Пользователь", who(user), False),
            ("Telegram ID", str(user.telegram_id), False),
            ("Текущая дата окончания", fmt_date(sub.expires_at), False),
            ("Продление", f"+{days} {days_word(days)}", False),
            ("Новая дата окончания", fmt_date(new_expiry(sub, days)), True),
        ],
        "note": "Срок доступа в ЛК также будет обновлён.",
        "warn": False,
        "confirm_label": "✅ Продлить",
        "confirm_class": "btn-primary",
    }


def disable_view(user: UserCard) -> dict:
    return {
        "title": "Отключение подписки",
        "rows": [
            ("Пользователь", who(user), False),
            ("Telegram ID", str(user.telegram_id), False),
            ("Дата окончания", fmt_date(user.subscription.expires_at), False),
        ],
        "note": "Доступ пользователя прекратится сразу после подтверждения.",
        "warn": True,
        "confirm_label": "⛔ Отключить",
        "confirm_class": "btn-danger",
    }


def is_past(moment: datetime) -> bool:
    return moment <= datetime.now(moment.tzinfo)


def enable_view(user: UserCard) -> dict:
    sub = user.subscription
    expired = is_past(sub.expires_at)
    return {
        "title": "Включение подписки",
        "rows": [
            ("Пользователь", who(user), False),
            ("Telegram ID", str(user.telegram_id), False),
            ("Дата окончания", fmt_date(sub.expires_at), False),
        ],
        "note": (
            "Срок подписки уже истёк. После включения она станет истёкшей, и её нужно будет продлить."
            if expired
            else "Доступ пользователя будет восстановлен сразу после подтверждения."
        ),
        "warn": expired,
        "confirm_label": "✅ Включить",
        "confirm_class": "btn-primary",
    }


def traffic_view(user: UserCard, gb: int) -> dict:
    sub = user.subscription
    return {
        "title": "Подтвердите выдачу трафика",
        "rows": [
            ("Пользователь", who(user), False),
            ("Telegram ID", str(user.telegram_id), False),
            ("Текущий лимит", f"{fmt_gb(sub.traffic_limit_gb)} ГБ", False),
            ("Осталось сейчас", f"{fmt_gb(sub.traffic_left_gb)} ГБ", False),
            ("Выдать", f"+{gb} ГБ", False),
            ("Новый лимит", f"{fmt_gb(sub.traffic_limit_gb + gb)} ГБ", True),
        ],
        "note": "Трафик добавится к текущему лимиту. Лимит в ЛК и ключе тоже будет обновлён.",
        "warn": False,
        "confirm_label": "✅ Выдать",
        "confirm_class": "btn-primary",
    }


def message_view(user: UserCard, text: str) -> dict:
    return {
        "title": "Подтвердите отправку",
        "rows": [("Кому", who(user), False), ("Telegram ID", str(user.telegram_id), False)],
        "preview": text,
        "note": "Сообщение придёт пользователю от имени бота.",
        "warn": False,
        "confirm_label": "✉️ Отправить",
        "confirm_class": "btn-primary",
    }


def eta_text(count: int) -> str:
    seconds = max(1, math.ceil(count * (config.BROADCAST_DELAY + 0.05)))
    return f"около {seconds} сек" if seconds < 90 else f"около {math.ceil(seconds / 60)} мин"


def broadcast_view(op: Operation) -> dict:
    count = op.payload["count"]
    return {
        "title": "Подтвердите рассылку",
        "rows": [
            ("Кому", SEGMENT_LABELS[op.payload["segment"]], False),
            ("Получателей", str(count), True),
            ("Время отправки", eta_text(count), False),
        ],
        "preview": op.payload["text"],
        "note": "Сообщения уходят по очереди. Рассылку можно остановить на экране прогресса. Сначала лучше отправить тест себе.",
        "warn": True,
        "confirm_label": "📣 Отправить рассылку",
        "confirm_class": "btn-primary",
        "can_test": True,
    }


def audit_summary(op: Operation) -> str:
    """Короткое описание действия для журнала."""
    if op.kind == "extend":
        return f"Продление +{op.days} {days_word(op.days)}"
    if op.kind == "disable":
        return "Отключение подписки"
    if op.kind == "enable":
        return "Включение подписки"
    if op.kind == "traffic":
        return f"Выдача трафика +{fmt_gb(op.payload['gb'])} ГБ"
    if op.kind == "message":
        text = " ".join(op.payload["text"].split())
        return "Сообщение: «" + (text[:60] + "…" if len(text) > 60 else text) + "»"
    return f"Рассылка «{SEGMENT_LABELS[op.payload['segment']]}»: {op.payload['count']} получателей"


# --- выполнение -----------------------------------------------------------------


async def execute(repo: Repository, op: Operation, *, messenger=open_messenger, broadcasts=None, on_broadcast_finish=None) -> OpResult:
    """Одна попытка операции.

    На первой попытке данные должны совпадать с тем, что администратор видел при подтверждении:
    так второе продление из другой вкладки или от другого админа не удвоит срок. Повторная попытка
    после сбоя доделывает операцию через тот же op_id, и здесь эти проверки пропускаются.
    """
    if op.kind in SUBSCRIPTION_KINDS and op.attempts == 1:
        user = await repo.get_user(op.user_id)
        sub = user.subscription if user else None
        if op.kind == "disable" and sub is not None and sub.status == "disabled":
            # уже отключена: повторная операция не нужна и ошибкой не считается
            return OpResult(ok=True, new_expires_at=sub.expires_at)
        if op.kind == "enable" and sub is not None and sub.status != "disabled":
            # уже включена: повторная операция не нужна и ошибкой не считается
            return OpResult(ok=True, new_expires_at=sub.expires_at)
        if sub is None or sub.status != op.seen_status or sub.expires_at != op.seen_expires_at:
            return OpResult(ok=False, stale=True)
        if op.kind == "traffic" and sub.traffic_limit_gb != op.seen_limit:
            return OpResult(ok=False, stale=True)
    if op.kind == "traffic":
        return await repo.grant_traffic(op.user_id, op.payload["gb"], op.id)
    if op.kind == "message":
        async with messenger(repo.is_demo) as sender:
            sent = await sender.send(op.user_id, op.payload["text"])
        return OpResult(ok=True) if sent.ok else OpResult(ok=False, failed=OP_PARTS, error=True, reason=sent.reason)
    if op.kind == "broadcast":
        recipients = await repo.list_recipients(op.payload["segment"])
        job = broadcasts.start(
            op.id, op.admin_id, op.payload["segment"], SEGMENT_LABELS[op.payload["segment"]], op.payload["text"],
            recipients, repo.is_demo, config.BROADCAST_DELAY, on_broadcast_finish,
        )
        return OpResult(ok=True) if job is not None else OpResult(ok=False, error=True, reason="busy")
    if op.kind == "extend":
        return await repo.extend_subscription(op.user_id, op.days, op.id)
    if op.kind == "enable":
        return await repo.enable_subscription(op.user_id, op.id)
    return await repo.disable_subscription(op.user_id, op.id)


def outcome(result: OpResult) -> str:
    """success | partial | failed | stale"""
    if result.stale:
        return "stale"
    if result.ok:
        return "success"
    if result.error or set(OP_PARTS) <= set(result.failed):
        return "failed"
    return "partial"


def result_screen(op: Operation, result: OpResult) -> dict:
    """Тексты и оформление экрана результата."""
    kind = outcome(result)
    verb = {"extend": "продлить подписку", "disable": "отключить подписку", "enable": "включить подписку",
            "traffic": "выдать трафик", "message": "отправить сообщение", "broadcast": "запустить рассылку"}[op.kind]
    labels = PART_LABELS.get(op.kind, {})  # у сообщения и рассылки нет частей: они либо ушли, либо нет
    date = fmt_date(result.new_expires_at) if result.new_expires_at else None

    if kind == "success":
        if op.kind == "traffic":
            return _screen("✅", "ok", "Трафик выдан", [f"Новый лимит: {fmt_gb(result.new_limit_gb)} ГБ", "Лимит в ЛК и ключе обновлён."], "success")
        if op.kind == "message":
            return _screen("✅", "ok", "Сообщение отправлено", ["Пользователь получит его от имени бота."], "success")
        if op.kind == "broadcast":
            return _screen("✅", "ok", "Рассылка запущена", ["Подробности недоступны: панель перезапускалась после запуска рассылки."], "success")
        if op.kind == "extend":
            return _screen("✅", "ok", "Подписка продлена", [f"Новая дата окончания: {date}", "Доступ в ЛК обновлён."], "success")
        if op.kind == "enable":
            if result.new_expires_at is not None and is_past(result.new_expires_at):
                return _screen(
                    "⚠️", "warn", "Подписка включена, срок истёк",
                    [f"Дата окончания: {date}.", "Чтобы вернуть доступ пользователю, продлите подписку."],
                    "warning", extend=True,
                )
            lines = ["Доступ пользователя восстановлен."]
            if date:
                lines.append(f"Действует до: {date}")
            return _screen("✅", "ok", "Подписка включена", lines, "success")
        lines = ["Доступ пользователя прекращён."]
        if date:
            lines.append(f"Дата окончания сохранена: {date}")
        return _screen("✅", "ok", "Подписка отключена", lines, "success")

    if kind == "stale":
        return _screen(
            "⚠️", "warn", "Данные подписки изменились",
            ["Подписка была изменена после открытия экрана подтверждения. Откройте карточку пользователя и повторите действие."],
            "warning",
        )

    if kind == "partial":
        done = ", ".join(labels[p] for p in OP_PARTS if p not in result.failed)
        bad = ", ".join(labels[p] for p in OP_PARTS if p in result.failed)
        again = {
            "extend": "Операция не завершена. Повторите действие: срок не будет продлён второй раз.",
            "disable": "Операция не завершена. Повторите действие, чтобы завершить отключение.",
            "enable": "Операция не завершена. Повторите действие, чтобы завершить включение.",
            "traffic": "Операция не завершена. Повторите действие: трафик не будет выдан второй раз.",
        }[op.kind]
        title = {"extend": "Подписка продлена не полностью", "disable": "Подписка отключена не полностью", "enable": "Подписка включена не полностью", "traffic": "Трафик выдан не полностью"}[op.kind]
        return _screen("⚠️", "warn", title, [f"Не обновлено: {bad}.", f"Обновлено: {done}.", again], "warning", retry=True)

    if op.kind == "message" and result.reason in ("blocked", "not_found"):
        return _screen("❌", "error", "Не удалось отправить сообщение", [REASON_RU[result.reason], "Сообщение не доставлено."], "error")
    if result.reason == "busy":
        return _screen("⚠️", "warn", "Рассылка уже идёт", ["Дождитесь её завершения или остановите её, потом запустите новую."], "warning")
    back = "вернитесь в карточку пользователя" if op.user_id else "вернитесь назад"
    return _screen(
        "❌", "error", f"Не удалось {verb}",
        [f"Не получилось {verb}. Повторите действие или {back}."],
        "error", retry=True,
    )


def _screen(icon: str, tone: str, title: str, lines: list[str], haptic: str, retry: bool = False, extend: bool = False) -> dict:
    return {"icon": icon, "tone": tone, "title": title, "lines": lines, "haptic": haptic, "retry": retry, "extend_hint": extend}
