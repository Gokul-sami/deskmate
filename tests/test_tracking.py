from datetime import datetime, timedelta

from desktop_companion.models import Observation, TrackingState
from desktop_companion.tracking import SessionTracker


START = datetime(2026, 1, 15, 10, 0).astimezone()


def app(name="code.exe", idle=0):
    return Observation(name, name.title(), idle)


def test_app_switch_closes_previous_session():
    tracker = SessionTracker()
    tracker.start()
    assert tracker.process(app(), START) == []
    completed = tracker.process(app("chrome.exe"), START + timedelta(seconds=12))
    assert len(completed) == 1
    assert completed[0].app_id == "code.exe"
    assert completed[0].duration_seconds == 12
    assert tracker.state == TrackingState.ACTIVE


def test_idle_and_pause_do_not_accumulate_usage():
    tracker = SessionTracker(idle_threshold_seconds=300)
    tracker.start()
    tracker.process(app(), START)
    tracker.process(app(idle=299), START + timedelta(seconds=299))
    tracker.process(app(idle=301), START + timedelta(seconds=301))
    tracker.process(app(), START + timedelta(seconds=500))
    completed = tracker.process(app(), START + timedelta(seconds=501), paused=True)
    assert sum(item.duration_seconds for item in completed) == 1
    assert tracker.state == TrackingState.PAUSED
    assert tracker.process(app(), START + timedelta(seconds=800), paused=True) == []


def test_sleep_gap_is_not_counted_as_active_time():
    tracker = SessionTracker(max_gap_seconds=15)
    tracker.start()
    tracker.process(app(), START)
    completed = tracker.process(app(), START + timedelta(hours=8))
    assert completed == []  # The zero-length pre-sleep session is discarded.
    current = tracker.current_session(START + timedelta(hours=8, seconds=5))
    assert current.duration_seconds == 5


def test_session_is_split_at_local_midnight():
    tracker = SessionTracker()
    tracker.start()
    tracker.process(app(), START.replace(hour=23, minute=59, second=58))
    after = START + timedelta(days=1)
    completed = tracker.process(app(), after.replace(hour=0, minute=0, second=2))
    assert len(completed) == 1
    assert completed[0].started_at.hour == 23
    assert completed[0].ended_at.hour == 0
    assert completed[0].ended_at.minute == 0
    assert completed[0].duration_seconds == 2
    assert tracker.started_at == after.replace(hour=0, minute=0, second=0)


def test_excluded_app_is_never_recorded():
    tracker = SessionTracker()
    tracker.exclusions = {"private.exe"}
    tracker.start()
    tracker.process(app(), START)
    completed = tracker.process(app("PRIVATE.EXE"), START + timedelta(seconds=5))
    assert [session.app_id for session in completed] == ["code.exe"]
    assert tracker.process(app("private.exe"), START + timedelta(seconds=50)) == []
    assert tracker.current_session(START + timedelta(seconds=50)) is None


def test_stop_flushes_current_session():
    tracker = SessionTracker()
    tracker.start()
    tracker.process(app(), START)
    sessions = tracker.stop(START + timedelta(seconds=9))
    assert len(sessions) == 1
    assert sessions[0].duration_seconds == 9
    assert tracker.state == TrackingState.STOPPED
    assert tracker.process(app(), START + timedelta(seconds=10)) == []
