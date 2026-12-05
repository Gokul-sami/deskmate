"""Validated JSON settings stored in the user's local application directory."""
from __future__ import annotations

import json
import os
import secrets
from dataclasses import asdict, dataclass, fields
from pathlib import Path


def data_directory() -> Path:
    override = os.environ.get("DESKMATE_DATA_DIR")
    if override:
        path = Path(override).expanduser()
    elif os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        path = Path(os.environ["LOCALAPPDATA"]) / "DeskMate"
    else:
        path = Path.home() / ".deskmate"
    path.mkdir(parents=True, exist_ok=True)
    return path


@dataclass(slots=True)
class Settings:
    poll_interval_seconds: float = 1.0
    idle_threshold_seconds: int = 300
    avatar_visible: bool = True
    avatar_scale: float = 1.0
    avatar_x: int | None = None
    avatar_y: int | None = None
    excluded_apps: list[str] | None = None
    launch_at_startup: bool = True
    retention_days: int = 90
    hide_timer_fullscreen: bool = True
    browser_tracking_enabled: bool = True
    limited_sites: list[str] | None = None
    site_daily_limit_seconds: int = 5400
    site_reopen_allowance_seconds: int = 600
    site_redirect_url: str = "https://huggingface.co/learn/agents-course/en/unit1/messages-and-special-tokens"

    def __post_init__(self) -> None:
        if self.excluded_apps is None:
            self.excluded_apps = []
        self.excluded_apps = normalize_exclusions(self.excluded_apps)
        if self.limited_sites is None:
            self.limited_sites = default_limited_sites()

    @property
    def exclusions(self) -> set[str]:
        return set(self.excluded_apps or [])


def normalize_exclusions(values: object) -> list[str]:
    if not isinstance(values, (list, tuple, set)):
        return []
    return sorted(
        {str(value).strip().lower().replace("\\", "/").rsplit("/", 1)[-1]
         for value in values if str(value).strip()}
    )


def load_settings(path: Path | None = None) -> Settings:
    path = path or data_directory() / "settings.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("Settings must be a JSON object")
        allowed = {field.name for field in fields(Settings)}
        settings = Settings(**{key: value for key, value in raw.items() if key in allowed})
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        settings = Settings()
    return validate_settings(settings)


def validate_settings(settings: Settings) -> Settings:
    def bounded(value: object, default: float, low: float, high: float) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return default
        return min(high, max(low, number))

    settings.poll_interval_seconds = bounded(settings.poll_interval_seconds, 1.0, 0.25, 10.0)
    settings.idle_threshold_seconds = int(bounded(settings.idle_threshold_seconds, 300, 30, 86400))
    settings.avatar_scale = bounded(settings.avatar_scale, 1.0, 0.6, 2.0)
    settings.retention_days = int(bounded(settings.retention_days, 90, 0, 3650))
    settings.avatar_visible = bool(settings.avatar_visible)
    settings.launch_at_startup = bool(settings.launch_at_startup)
    for coordinate in ("avatar_x", "avatar_y"):
        value = getattr(settings, coordinate)
        if not isinstance(value, int) or isinstance(value, bool):
            setattr(settings, coordinate, None)
    settings.excluded_apps = normalize_exclusions(settings.excluded_apps)
    settings.limited_sites = normalize_sites(settings.limited_sites)
    settings.site_daily_limit_seconds = int(bounded(settings.site_daily_limit_seconds,5400,300,86400))
    settings.site_reopen_allowance_seconds = int(bounded(settings.site_reopen_allowance_seconds,600,60,3600))
    return settings


def save_settings(settings: Settings, path: Path | None = None) -> None:
    settings = validate_settings(settings)
    path = path or data_directory() / "settings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
    temporary.replace(path)


def default_limited_sites() -> list[str]:
    return ['youtube.com','instagram.com','tiktok.com','facebook.com','reddit.com','x.com','twitter.com']

def normalize_sites(values: object) -> list[str]:
    if not isinstance(values,(list,tuple,set)):
        return default_limited_sites()
    sites=set()
    for value in values:
        domain=str(value).strip().lower().split('/')[0]
        if domain.startswith('www.'):
            domain=domain[4:]
        if domain and '.' in domain:
            sites.add(domain)
    return sorted(sites)

def browser_token() -> str:
    path=data_directory()/'browser-token.txt'
    try:
        token=path.read_text(encoding='utf-8').strip()
    except OSError:
        token=''
    if not token:
        token=secrets.token_urlsafe(32)
        path.write_text(token,encoding='utf-8')
    return token
