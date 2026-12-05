"""Small formatting helpers shared by the desktop views."""
from __future__ import annotations


def duration(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    hours, remainder = divmod(seconds, 3600)
    minutes = remainder // 60
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m"
    return f"{seconds}s"


def local_timestamp(value) -> str:
    return value.strftime("%H:%M:%S")
