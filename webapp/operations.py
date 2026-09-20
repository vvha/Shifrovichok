"""Операции над подпиской: подтверждение, защита от повторов, результат.

Операция создаётся при показе экрана подтверждения и получает случайный op_id. Кнопка
подтверждения отправляет только op_id, а параметры (кто, что, на сколько) берутся из
сохранённой операции: администратор выполняет ровно то, что видел на экране. Чужой или
подделанный op_id ничего не делает.

Повторное нажатие не выполняет операцию второй раз, а показывает сохранённый результат.
Если попытка закончилась сбоем или частичным результатом, её можно повторить с тем же op_id:
он же передаётся в backend как ключ идемпотентности.

Хранилище живёт в памяти процесса. После перезапуска панели неподтверждённые операции
пропадают, и подтверждение нужно открыть заново.
"""
from __future__ import annotations

import asyncio
import logging
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Awaitable, Callable

from .repository import OP_PARTS, OpResult

log = logging.getLogger("webapp.operations")


@dataclass
class Operation:
    id: str
    admin_id: int
    kind: str  # "extend" | "disable" | "enable" | "traffic" | "message" | "broadcast"
    user_id: int  # 0 для рассылки
    days: int | None
    seen_status: str  # что администратор видел на экране подтверждения
    seen_expires_at: datetime | None
    created: float
    origin: str | None = None  # откуда открыли карточку: список подписок, поиск или журнал
    seen_limit: float | None = None  # лимит трафика на экране подтверждения (для выдачи трафика)
    payload: dict = field(default_factory=dict)  # текст сообщения, сегмент рассылки, объём трафика
    attempts: int = 0
    finished: float | None = None
    result: OpResult | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)


class OperationStore:
    PENDING_TTL = 15 * 60  # сколько живёт неподтверждённая операция
    DONE_TTL = 60 * 60  # сколько хранится результат
    MAX_OPS = 2000
    EXEC_TIMEOUT = 30  # секунд на одну попытку: зависший backend не держит экран бесконечно

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._ops: dict[str, Operation] = {}

    def create(
        self,
        admin_id: int,
        kind: str,
        user_id: int,
        days: int | None,
        seen_status: str,
        seen_expires_at: datetime | None,
        origin: str | None = None,
        *,
        payload: dict | None = None,
        seen_limit: float | None = None,
    ) -> Operation:
        self._purge()
        op = Operation(
            id=secrets.token_urlsafe(16),
            admin_id=admin_id,
            kind=kind,
            user_id=user_id,
            days=days,
            seen_status=seen_status,
            seen_expires_at=seen_expires_at,
            origin=origin,
            seen_limit=seen_limit,
            payload=payload or {},
            created=self._clock(),
        )
        self._ops[op.id] = op
        return op

    def get(self, op_id: str, admin_id: int) -> Operation | None:
        """Операция, если она есть, не устарела и принадлежит этому администратору."""
        self._purge()
        op = self._ops.get(op_id)
        return op if op is not None and op.admin_id == admin_id else None

    async def run(self, op: Operation, execute: Callable[[], Awaitable[OpResult]]) -> OpResult:
        """Выполняет операцию под замком. Полный успех повторно не выполняется."""
        async with op.lock:
            if op.result is not None and (op.result.ok or op.result.stale):
                return op.result
            op.attempts += 1
            try:
                op.result = await asyncio.wait_for(execute(), timeout=self.EXEC_TIMEOUT)
            except Exception:
                log.exception("операция %s (%s, пользователь %s) завершилась сбоем", op.id, op.kind, op.user_id)
                op.result = OpResult(ok=False, failed=OP_PARTS, error=True)
            op.finished = self._clock()
            return op.result

    def _purge(self) -> None:
        now = self._clock()
        for op_id, op in list(self._ops.items()):
            if op.lock.locked():
                continue
            if op.finished is None and now - op.created > self.PENDING_TTL:
                del self._ops[op_id]
            elif op.finished is not None and now - op.finished > self.DONE_TTL:
                del self._ops[op_id]
        for op_id in sorted(self._ops, key=lambda k: self._ops[k].created)[: max(0, len(self._ops) - self.MAX_OPS)]:
            del self._ops[op_id]


_store = OperationStore()


def get_store() -> OperationStore:
    return _store
