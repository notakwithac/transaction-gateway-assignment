from __future__ import annotations

from datetime import datetime, timedelta


def minutes_ago(base_date: datetime, minutes: int | float) -> datetime:
    return base_date - timedelta(minutes=minutes)
