import csv
import json
from datetime import datetime, timedelta

from desktop_companion.models import UsageSession
from desktop_companion.storage import UsageRepository


START = datetime(2026, 2, 1, 10).astimezone()


def session(app="code.exe", seconds=30, start=START):
    return UsageSession(app, app.title(), start, start + timedelta(seconds=seconds))


def test_persistence_summaries_export_and_delete(tmp_path):
    repository = UsageRepository(tmp_path / "activity.db")
    repository.complete_session(session())
    repository.complete_session(session(seconds=60, start=START + timedelta(minutes=5)))
    repository.complete_session(session("chrome.exe", 20))
    summaries = repository.summaries(START - timedelta(days=1), START + timedelta(days=1))
    assert summaries[0].app_id == "code.exe"
    assert summaries[0].total_seconds == 90
    assert summaries[0].session_count == 2
    json_path, csv_path = tmp_path / "data.json", tmp_path / "data.csv"
    repository.export(json_path)
    repository.export(csv_path)
    assert len(json.loads(json_path.read_text())) == 3
    with csv_path.open(newline="") as handle:
        assert len(list(csv.DictReader(handle))) == 3
    repository.delete_all()
    assert repository.summaries(START - timedelta(days=1), START + timedelta(days=1)) == []
    repository.close()


def test_crash_checkpoint_recovers_only_until_last_seen(tmp_path):
    path = tmp_path / "activity.db"
    repository = UsageRepository(path)
    repository.checkpoint(session(seconds=10), START + timedelta(seconds=10))
    repository.close()
    recovered = UsageRepository(path)
    sessions = recovered.sessions(START - timedelta(days=1), START + timedelta(days=1))
    assert len(sessions) == 1
    assert sessions[0].duration_seconds == 10
    assert recovered.connection.execute("SELECT COUNT(*) FROM current_session").fetchone()[0] == 0
    recovered.close()


def test_manual_counter_increments_resets_and_persists(tmp_path):
    path=tmp_path/"counter.db"
    repository=UsageRepository(path)
    assert repository.manual_counter()==0
    assert repository.increment_manual_counter()==1
    assert repository.increment_manual_counter()==2
    repository.close()
    repository=UsageRepository(path)
    assert repository.manual_counter()==2
    repository.reset_manual_counter()
    assert repository.manual_counter()==0
    repository.close()