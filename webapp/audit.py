"""Журнал действий администраторов: кто, что и над кем сделал.

Записи хранятся в памяти и, если задан AUDIT_FILE, дописываются в файл (по строке JSON), а при запуске
читаются обратно. В демо файл не используется, поэтому демо-действия не попадут в настоящий журнал.
Для боевой работы задайте AUDIT_FILE в постоянном каталоге (в Docker это том), иначе журнал пропадёт
вместе с контейнером.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from . import config

log = logging.getLogger("webapp.audit")

# вид действия: (значок, подпись)
KINDS = {
    "extend": ("➕", "Продление"),
    "disable": ("⛔", "Отключение"),
    "enable": ("🔓", "Включение"),
    "traffic": ("🎁", "Трафик"),
    "message": ("✉️", "Сообщение"),
    "broadcast": ("📣", "Рассылка"),
}
GROUPS = {
    "all": None,
    "subs": {"extend", "disable", "enable"},
    "traffic": {"traffic"},
    "messages": {"message"},
    "broadcasts": {"broadcast"},
}
GROUP_LABELS = (("all", "Все"), ("subs", "Подписки"), ("traffic", "Трафик"), ("messages", "Сообщения"), ("broadcasts", "Рассылки"))
OUTCOME_RU = {
    "success": "Успешно",
    "partial": "Частично",
    "failed": "Ошибка",
    "stale": "Не выполнено",
    "started": "Запущена",
    "stopped": "Остановлена",
}


@dataclass(frozen=True)
class AuditEntry:
    ts: float
    admin_id: int
    kind: str  # ключ из KINDS
    target_id: int | None  # Telegram ID пользователя, для рассылки None
    target: str  # как показать цель: «@user_13» или «Скоро истекает подписка»
    summary: str
    outcome: str  # ключ из OUTCOME_RU
    op_id: str = ""


class AuditStore:
    def __init__(self, path: str | None = None, limit: int = 5000) -> None:
        self._path = Path(path) if path else None
        self._limit = limit
        self._entries: list[AuditEntry] = []
        if self._path and self._path.exists():
            for line in self._path.read_text(encoding="utf-8").splitlines()[-limit:]:
                try:
                    self._entries.append(AuditEntry(**json.loads(line)))
                except (ValueError, TypeError):
                    log.warning("строка журнала пропущена: не удалось разобрать")

    def add(self, entry: AuditEntry) -> None:
        self._entries.append(entry)
        del self._entries[: max(0, len(self._entries) - self._limit)]
        if self._path:
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                with self._path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
            except OSError:
                log.exception("не удалось записать журнал в %s", self._path)

    def record(self, admin_id: int, kind: str, target_id: int | None, target: str, summary: str, outcome: str, op_id: str = "") -> None:
        self.add(AuditEntry(time.time(), admin_id, kind, target_id, target, summary, outcome, op_id))
        log.info("журнал: админ %s, %s, %s, %s", admin_id, kind, target, outcome)

    def query(self, group: str = "all", user_id: int | None = None, page: int = 1, per_page: int = 10):
        """Записи, новые сверху: (страница, всего)."""
        kinds = GROUPS.get(group)
        rows = [e for e in reversed(self._entries) if (kinds is None or e.kind in kinds) and (user_id is None or e.target_id == user_id)]
        start = (max(page, 1) - 1) * per_page
        return rows[start : start + per_page], len(rows)


def _seed_demo(store: AuditStore) -> None:
    """Несколько примеров, чтобы демо-журнал не был пустым."""
    now = time.time()
    a1 = config.ADMIN_IDS[0] if config.ADMIN_IDS else 0
    a2 = config.ADMIN_IDS[1] if len(config.ADMIN_IDS) > 1 else a1
    samples = [
        (now - 4 * 86400, a1, "enable", 100000017, "@user_17", "Включение подписки", "failed"),
        (now - 3 * 86400, a2, "extend", 100000021, "@user_21", "Продление +7 дней", "partial"),
        (now - 2 * 86400, a1, "broadcast", None, "Скоро истекает подписка", "Рассылка «Скоро истекает подписка»: доставлено 10 из 11, заблокировали бота 1, ошибок 0", "success"),
        (now - 86400, a2, "traffic", 100000013, "@user_13", "Выдача трафика +10 ГБ", "success"),
        (now - 86400 + 3600, a1, "disable", 100000010, "@user_10", "Отключение подписки", "success"),
        (now - 5 * 3600, a2, "message", 100000006, "Пользователь 6", "Сообщение: «Здравствуйте! Ссылка для подключения…»", "success"),
        (now - 2 * 3600, a1, "extend", 100000002, "@user_2", "Продление +30 дней", "success"),
    ]
    for ts, admin, kind, target_id, target, summary, outcome in samples:
        store.add(AuditEntry(ts, admin, kind, target_id, target, summary, outcome))


_store: AuditStore | None = None


def get_audit() -> AuditStore:
    global _store
    if _store is None:
        _store = AuditStore(config.AUDIT_FILE or None)
        from .repository import get_repository

        if not config.AUDIT_FILE and get_repository().is_demo:
            _seed_demo(_store)
    return _store
