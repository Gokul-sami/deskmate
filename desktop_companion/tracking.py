"""Deterministic conversion of observations into application usage sessions."""
from __future__ import annotations

from datetime import datetime, time

from .models import Observation, TrackingState, UsageSession


class SessionTracker:
    """Pure state machine: callers supply observations and timestamps.

    Completed sessions are returned in chronological order. Long gaps are treated
    as sleep/resume or collector interruptions and never become active time.
    """

    def __init__(self, idle_threshold_seconds: int = 300, max_gap_seconds: float = 15.0):
        self.idle_threshold_seconds = idle_threshold_seconds
        self.max_gap_seconds = max_gap_seconds
        self.exclusions: set[str] = set()
        self.state = TrackingState.STOPPED
        self.current_app: Observation | None = None
        self.started_at: datetime | None = None
        self.last_seen: datetime | None = None

    def start(self) -> None:
        self.state = TrackingState.IDLE

    def process(self, observation: Observation, now: datetime, paused: bool = False) -> list[UsageSession]:
        if self.state == TrackingState.STOPPED:
            return []
        if self.last_seen is not None and now < self.last_seen:
            self.close(self.last_seen)
            self.last_seen = None
        if paused:
            completed = self.close(now)
            self.state = TrackingState.PAUSED
            self.last_seen = now
            return completed

        gap = (now - self.last_seen).total_seconds() if self.last_seen else 0.0
        interrupted = self.last_seen is not None and gap > self.max_gap_seconds
        boundary = self.last_seen if interrupted and self.last_seen else now
        app_id = observation.app_id.lower() if observation.app_id else None
        excluded = app_id in self.exclusions if app_id else False
        idle = observation.idle_seconds >= self.idle_threshold_seconds
        inactive = idle or not app_id or excluded
        completed: list[UsageSession] = []
        resume_at: datetime | None = None

        if interrupted:
            completed.extend(self.close(boundary))
            self.current_app = None
            self.started_at = None
        if self.last_seen and now.date() != self.last_seen.date() and not interrupted:
            midnight = datetime.combine(now.date(), time.min, tzinfo=now.tzinfo)
            completed.extend(self.close(midnight))
            resume_at = midnight

        if inactive:
            completed.extend(self.close(boundary))
            self.state = TrackingState.PAUSED if paused else TrackingState.IDLE
        elif self.current_app and self.current_app.app_id == app_id:
            self.state = TrackingState.ACTIVE
        else:
            completed.extend(self.close(boundary))
            self.current_app = Observation(app_id, observation.display_name or app_id)
            self.started_at = resume_at or now
            self.state = TrackingState.ACTIVE

        self.last_seen = now
        return completed

    def close(self, ended_at: datetime) -> list[UsageSession]:
        if not self.current_app or not self.started_at:
            self.current_app = None
            self.started_at = None
            return []
        end = max(self.started_at, ended_at)
        session = UsageSession(
            self.current_app.app_id or "unknown",
            self.current_app.display_name or self.current_app.app_id or "Unknown",
            self.started_at,
            end,
        )
        self.current_app = None
        self.started_at = None
        return [session] if session.duration_seconds > 0 else []

    def stop(self, now: datetime) -> list[UsageSession]:
        completed = self.close(now)
        self.last_seen = now
        self.state = TrackingState.STOPPED
        return completed

    def current_session(self, now: datetime) -> UsageSession | None:
        if not self.current_app or not self.started_at:
            return None
        return UsageSession(
            self.current_app.app_id or "unknown",
            self.current_app.display_name or "Unknown",
            self.started_at,
            max(now, self.started_at),
        )
