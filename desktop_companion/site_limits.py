"""Deterministic per-domain active-time limits and warning cycles."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass
class LimitState:
    usage_date: str
    cycle: int = 0
    elapsed: float = 0.0
    warned_five: bool = False
    warned_one: bool = False


class SiteLimitEnforcer:
    def __init__(self, sites: list[str], daily_limit: int = 5400, reopen_allowance: int = 600,
                 redirect_url: str = "https://huggingface.co/learn/agents-course/en/unit1/messages-and-special-tokens"):
        self.sites = set(sites)
        self.daily_limit = daily_limit
        self.reopen_allowance = reopen_allowance
        self.redirect_url = redirect_url
        self.states: dict[str, LimitState] = {}

    def limited_domain(self, hostname: str) -> str | None:
        hostname = hostname.lower()
        return next((site for site in self.sites if hostname == site or hostname.endswith("." + site)), None)

    def advance(self, hostname: str, seconds: float, now: datetime, tab_id: int) -> list[dict]:
        domain = self.limited_domain(hostname)
        if not domain or seconds <= 0:
            return []
        day = now.date().isoformat()
        state = self.states.get(domain)
        if state is None or state.usage_date != day:
            state = LimitState(day)
            self.states[domain] = state
        previous = state.elapsed
        state.elapsed += max(0.0, seconds)
        limit = self.daily_limit if state.cycle == 0 else self.reopen_allowance
        commands = []
        for threshold, flag, minutes in ((limit-300,"warned_five",5),(limit-60,"warned_one",1)):
            if threshold >= 0 and previous < threshold <= state.elapsed and not getattr(state,flag):
                setattr(state,flag,True)
                commands.append({"type":"warning","minutes":minutes,"domain":domain,
                                 "title":f"{minutes} minute{'s' if minutes > 1 else ''} remaining",
                                 "message":f"{domain} will open your learning page in {minutes} minute{'s' if minutes > 1 else ''}."})
        if previous < limit <= state.elapsed:
            commands.append({"type":"redirect","domain":domain,"tabId":tab_id,"url":self.redirect_url})
            state.cycle += 1
            state.elapsed = 0.0
            state.warned_five = state.warned_one = False
        return commands
