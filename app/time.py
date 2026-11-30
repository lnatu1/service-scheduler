"""Time helpers.

Convention: every timestamp inside the system is a **naive UTC** datetime.
The API accepts RFC 3339 input (with or without an offset) and returns UTC
ISO-8601 strings with a ``Z`` suffix.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone


def utcnow() -> datetime:
    """Current time as a naive UTC datetime."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def to_utc(dt: datetime) -> datetime:
    """Normalise an aware (or assumed-UTC) datetime to naive UTC."""
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def as_utc_str(dt: datetime) -> str:
    """Serialize a naive-UTC datetime as an ISO-8601 string with ``Z``."""
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def add_minutes(start: datetime, minutes: int) -> datetime:
    return start + timedelta(minutes=minutes)
