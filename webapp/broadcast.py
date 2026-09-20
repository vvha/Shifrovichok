"""Рассылка: фоновая отправка сообщения списку пользователей с прогрессом и остановкой.

Одновременно идёт одна рассылка, чтобы две подряд не наложились друг на друга. Задания хранятся в памяти
процесса: после перезапуска панели незавершённая рассылка прерывается (в журнале останется запись о запуске).
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Callable

from .messenger import open_messenger

log = logging.getLogger("webapp.broadcast")


@dataclass
class Job:
    op_id: str
    admin_id: int
    segment: str
    label: str
    text: str
    total: int
    sent: int = 0
    blocked: int = 0
    failed: int = 0
    state: str = "running"  # running | done | stopped | failed
    started: float = field(default_factory=time.time)
    finished: float | None = None
    cancel: bool = False

    @property
    def processed(self) -> int:
        return self.sent + self.blocked + self.failed

    @property
    def percent(self) -> int:
        return 100 if self.total == 0 else round(self.processed / self.total * 100)


class BroadcastManager:
    KEEP = 6 * 3600  # сколько хранить завершённые рассылки

    def __init__(self) -> None:
        self.jobs: dict[str, Job] = {}
        self._tasks: set[asyncio.Task] = set()

    def running(self) -> Job | None:
        return next((j for j in self.jobs.values() if j.state == "running"), None)

    def get(self, op_id: str) -> Job | None:
        return self.jobs.get(op_id)

    def start(
        self,
        op_id: str,
        admin_id: int,
        segment: str,
        label: str,
        text: str,
        recipients: list[int],
        simulated: bool,
        delay: float,
        on_finish: Callable[[Job], None],
    ) -> Job | None:
        """Запускает рассылку. None, если другая рассылка ещё идёт."""
        self._purge()
        if self.running() is not None:
            return None
        job = Job(op_id, admin_id, segment, label, text, len(recipients))
        self.jobs[op_id] = job
        task = asyncio.create_task(self._run(job, recipients, simulated, delay, on_finish))
        self._tasks.add(task)  # держим ссылку, иначе задачу может убрать сборщик мусора
        task.add_done_callback(self._tasks.discard)
        return job

    def stop(self, op_id: str) -> bool:
        job = self.jobs.get(op_id)
        if job is None or job.state != "running":
            return False
        job.cancel = True
        return True

    async def _run(self, job: Job, recipients: list[int], simulated: bool, delay: float, on_finish) -> None:
        try:
            async with open_messenger(simulated) as messenger:
                for chat_id in recipients:
                    if job.cancel:
                        job.state = "stopped"
                        break
                    result = await messenger.send(chat_id, job.text)
                    if result.ok:
                        job.sent += 1
                    elif result.reason == "blocked":
                        job.blocked += 1
                    else:
                        job.failed += 1
                    if delay:
                        await asyncio.sleep(delay)
                else:
                    job.state = "done"
        except Exception:
            log.exception("рассылка %s прервана сбоем", job.op_id)
            job.state = "failed"
        finally:
            job.finished = time.time()
            try:
                on_finish(job)
            except Exception:
                log.exception("не удалось записать итог рассылки %s", job.op_id)

    def _purge(self) -> None:
        now = time.time()
        for op_id, job in list(self.jobs.items()):
            if job.finished is not None and now - job.finished > self.KEEP:
                del self.jobs[op_id]


_manager = BroadcastManager()


def get_manager() -> BroadcastManager:
    return _manager
