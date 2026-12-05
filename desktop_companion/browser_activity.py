"""Active-tab sessions and integration with per-domain site limits."""
from __future__ import annotations

from datetime import datetime

from .models import TabObservation, TabSession
from .site_limits import LimitState, SiteLimitEnforcer


class BrowserActivityManager:
    def __init__(self, repository, enforcer: SiteLimitEnforcer):
        self.repository = repository
        self.enforcer = enforcer
        self.current: TabObservation | None = None
        self.started_at: datetime | None = None
        self.last_seen: datetime | None = None
        self.last_checkpoint: datetime | None = None
        self._load_states()

    def _load_states(self) -> None:
        if hasattr(self.repository, "load_limit_states"):
            for domain, values in self.repository.load_limit_states().items():
                self.enforcer.states[domain] = LimitState(**values)

    def process(self, tab: TabObservation | None, now: datetime, active: bool) -> list[dict]:
        elapsed = min(4.0, max(0.0, (now-self.last_seen).total_seconds())) if self.last_seen else 0.0
        same = (tab and self.current and tab.browser == self.current.browser and
                tab.tab_id == self.current.tab_id and tab.url == self.current.url)
        commands = []
        if active and same and self.current:
            self.current = tab
            commands = self.enforcer.advance(tab.domain, elapsed, now, tab.tab_id)
        else:
            self._close(self.last_seen if not active else now)
            if active and tab:
                self.current = tab
                self.started_at = now
        self.last_seen = now
        if self.current and self.started_at and (not self.last_checkpoint or
                (now-self.last_checkpoint).total_seconds() >= 15):
            session = TabSession(**self._tab_values(self.current), started_at=self.started_at, ended_at=now)
            self.repository.checkpoint_tab(session, now)
            self.last_checkpoint = now
        if hasattr(self.repository, "save_limit_states"):
            self.repository.save_limit_states({domain: vars(state) for domain,state in self.enforcer.states.items()})
        return commands

    def _close(self, ended_at: datetime | None) -> None:
        if self.current and self.started_at and ended_at:
            session = TabSession(**self._tab_values(self.current), started_at=self.started_at,
                                 ended_at=max(ended_at,self.started_at))
            self.repository.complete_tab_session(session)
        self.current = None
        self.started_at = None
        self.repository.checkpoint_tab(None, ended_at or datetime.now().astimezone())

    @staticmethod
    def _tab_values(tab: TabObservation) -> dict:
        return {"browser":tab.browser,"tab_id":tab.tab_id,"window_id":tab.window_id,
                "title":tab.title,"url":tab.url,"domain":tab.domain}
