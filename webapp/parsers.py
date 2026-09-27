from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


GB = 1024 ** 3


def parse_iso_utc(value: str | None) -> datetime | None:
    """'2028-02-24T23:40:40.305733Z' -> aware datetime в UTC.

    Поддерживает варианты:
      - с 'Z' на конце,
      - с '+00:00' / другим офсетом,
      - без таймзоны (считаем UTC).
    """
    if not value:
        return None
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def bytes_to_gb(value: int | float | None) -> float:
    return round((value or 0) / GB, 4)


def derive_status(*, enable: bool, expires_at: datetime, has_limit: bool,
                  used_gb: float, limit_gb: float | None) -> str:
    """Статус — вычисляемое поле: API отдаёт только enable."""
    now = datetime.now(timezone.utc)
    if not enable:
        return "disabled"
    if expires_at <= now:
        return "expired"
    if has_limit and limit_gb is not None and used_gb >= limit_gb:
        # если у вас есть статус "limited" — вставьте его здесь
        return "expired"
    return "active"