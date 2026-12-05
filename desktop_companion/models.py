"""Shared, UI-independent domain models."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class TrackingState(str, Enum):
    ACTIVE = "active"
    IDLE = "idle"
    PAUSED = "paused"
    STOPPED = "stopped"


@dataclass(frozen=True, slots=True)
class Observation:
    """A privacy-preserving snapshot of the foreground application."""

    app_id: str | None
    display_name: str | None = None
    idle_seconds: float = 0.0
    is_fullscreen: bool = False


@dataclass(frozen=True, slots=True)
class UsageSession:
    app_id: str
    display_name: str
    started_at: datetime
    ended_at: datetime

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.ended_at - self.started_at).total_seconds())


@dataclass(frozen=True, slots=True)
class AppSummary:
    app_id: str
    display_name: str
    total_seconds: float
    session_count: int
    average_seconds: float


def local_now() -> datetime:
    """Return an aware local timestamp; all persistence uses the same format."""
    return datetime.now().astimezone()


@dataclass(frozen=True, slots=True)
class TabObservation:
    browser: str
    tab_id: int
    window_id: int
    title: str
    url: str
    domain: str


@dataclass(frozen=True, slots=True)
class TabSession(TabObservation):
    started_at: datetime
    ended_at: datetime

    @property
    def duration_seconds(self) -> float:
        return max(0.0, (self.ended_at - self.started_at).total_seconds())
