"""SQLite persistence, crash checkpoints, reports, retention, and export."""
from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime
from pathlib import Path

from .models import AppSummary, TabSession, UsageSession


class UsageRepository:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path, timeout=5)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        self._create_schema()
        self.recover_interrupted_session()
        self.recover_tab_session()

    def _create_schema(self) -> None:
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS usage_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                app_id TEXT NOT NULL,
                display_name TEXT NOT NULL,
                started_at TEXT NOT NULL,
                ended_at TEXT NOT NULL,
                duration_seconds REAL NOT NULL CHECK(duration_seconds >= 0)
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_started ON usage_sessions(started_at);
            CREATE TABLE IF NOT EXISTS current_session (
                singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
                app_id TEXT NOT NULL,
                display_name TEXT NOT NULL,
                started_at TEXT NOT NULL,
                last_seen TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tab_sessions (id INTEGER PRIMARY KEY AUTOINCREMENT,browser TEXT NOT NULL,tab_id INTEGER NOT NULL,window_id INTEGER NOT NULL,title TEXT NOT NULL,url TEXT NOT NULL,domain TEXT NOT NULL,started_at TEXT NOT NULL,ended_at TEXT NOT NULL,duration_seconds REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_tabs_started ON tab_sessions(started_at);
            CREATE TABLE IF NOT EXISTS current_tab (singleton INTEGER PRIMARY KEY CHECK(singleton=1),browser TEXT,tab_id INTEGER,window_id INTEGER,title TEXT,url TEXT,domain TEXT,started_at TEXT,last_seen TEXT);
            CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY,value INTEGER NOT NULL);
            INSERT OR IGNORE INTO app_state(key,value) VALUES('manual_counter',0);
            CREATE TABLE IF NOT EXISTS site_limit_state (domain TEXT PRIMARY KEY,usage_date TEXT NOT NULL,cycle INTEGER NOT NULL,elapsed REAL NOT NULL,warned_five INTEGER NOT NULL,warned_one INTEGER NOT NULL);
        """)
        self.connection.commit()

    @staticmethod
    def _values(session: UsageSession) -> tuple[str, str, str, str, float]:
        return (session.app_id, session.display_name, session.started_at.isoformat(),
                session.ended_at.isoformat(), session.duration_seconds)

    def complete_session(self, session: UsageSession) -> None:
        if session.duration_seconds <= 0:
            return
        with self.connection:
            self.connection.execute(
                "INSERT INTO usage_sessions(app_id,display_name,started_at,ended_at,duration_seconds) VALUES(?,?,?,?,?)",
                self._values(session),
            )
            self.connection.execute("DELETE FROM current_session WHERE singleton=1")

    def checkpoint(self, session: UsageSession | None, now: datetime) -> None:
        with self.connection:
            if session is None:
                self.connection.execute("DELETE FROM current_session WHERE singleton=1")
            else:
                self.connection.execute(
                    "INSERT INTO current_session VALUES(1,?,?,?,?) ON CONFLICT(singleton) DO UPDATE SET "
                    "app_id=excluded.app_id,display_name=excluded.display_name,"
                    "started_at=excluded.started_at,last_seen=excluded.last_seen",
                    (session.app_id, session.display_name, session.started_at.isoformat(), now.isoformat()),
                )

    def recover_interrupted_session(self) -> None:
        row = self.connection.execute("SELECT * FROM current_session WHERE singleton=1").fetchone()
        if row:
            start, end = datetime.fromisoformat(row["started_at"]), datetime.fromisoformat(row["last_seen"])
            self.complete_session(UsageSession(row["app_id"], row["display_name"], start, end))
        else:
            self.connection.execute("DELETE FROM current_session WHERE singleton=1")
            self.connection.commit()

    def sessions(self, start: datetime, end: datetime) -> list[UsageSession]:
        rows = self.connection.execute(
            "SELECT * FROM usage_sessions WHERE started_at>=? AND started_at<? ORDER BY started_at",
            (start.isoformat(), end.isoformat()),
        ).fetchall()
        return [UsageSession(row["app_id"], row["display_name"], datetime.fromisoformat(row["started_at"]),
                             datetime.fromisoformat(row["ended_at"])) for row in rows]

    def summaries(self, start: datetime, end: datetime) -> list[AppSummary]:
        rows = self.connection.execute(
            "SELECT app_id,display_name,SUM(duration_seconds) total,COUNT(*) count,AVG(duration_seconds) average "
            "FROM usage_sessions WHERE started_at>=? AND started_at<? GROUP BY app_id,display_name "
            "ORDER BY total DESC", (start.isoformat(), end.isoformat()),
        ).fetchall()
        return [AppSummary(row["app_id"], row["display_name"], row["total"], row["count"], row["average"])
                for row in rows]

    def total_seconds(self, start: datetime, end: datetime) -> float:
        row = self.connection.execute(
            "SELECT COALESCE(SUM(duration_seconds),0) FROM usage_sessions WHERE started_at>=? AND started_at<?",
            (start.isoformat(), end.isoformat()),
        ).fetchone()
        return float(row[0])

    def complete_tab_session(self, session: TabSession) -> None:
        if session.duration_seconds <= 0:
            return
        with self.connection:
            self.connection.execute("INSERT INTO tab_sessions(browser,tab_id,window_id,title,url,domain,started_at,ended_at,duration_seconds) VALUES(?,?,?,?,?,?,?,?,?)",
                (session.browser,session.tab_id,session.window_id,session.title,session.url,session.domain,session.started_at.isoformat(),session.ended_at.isoformat(),session.duration_seconds))
            self.connection.execute("DELETE FROM current_tab WHERE singleton=1")

    def checkpoint_tab(self, session: TabSession | None, now: datetime) -> None:
        with self.connection:
            if session is None:
                self.connection.execute("DELETE FROM current_tab WHERE singleton=1")
            else:
                self.connection.execute("INSERT INTO current_tab VALUES(1,?,?,?,?,?,?,?,?) ON CONFLICT(singleton) DO UPDATE SET browser=excluded.browser,tab_id=excluded.tab_id,window_id=excluded.window_id,title=excluded.title,url=excluded.url,domain=excluded.domain,started_at=excluded.started_at,last_seen=excluded.last_seen",
                    (session.browser,session.tab_id,session.window_id,session.title,session.url,session.domain,session.started_at.isoformat(),now.isoformat()))

    def recover_tab_session(self) -> None:
        row=self.connection.execute("SELECT * FROM current_tab WHERE singleton=1").fetchone()
        if row:
            self.complete_tab_session(TabSession(row["browser"],row["tab_id"],row["window_id"],row["title"],row["url"],row["domain"],datetime.fromisoformat(row["started_at"]),datetime.fromisoformat(row["last_seen"])))

    def recent_tabs(self, start: datetime, limit: int = 50):
        return self.connection.execute("SELECT * FROM tab_sessions WHERE started_at>=? ORDER BY started_at DESC LIMIT ?",(start.isoformat(),limit)).fetchall()

    def load_limit_states(self) -> dict:
        rows=self.connection.execute("SELECT * FROM site_limit_state").fetchall()
        return {row["domain"]:{"usage_date":row["usage_date"],"cycle":row["cycle"],"elapsed":row["elapsed"],"warned_five":bool(row["warned_five"]),"warned_one":bool(row["warned_one"])} for row in rows}

    def save_limit_states(self, states: dict) -> None:
        with self.connection:
            for domain,state in states.items():
                self.connection.execute("INSERT INTO site_limit_state VALUES(?,?,?,?,?,?) ON CONFLICT(domain) DO UPDATE SET usage_date=excluded.usage_date,cycle=excluded.cycle,elapsed=excluded.elapsed,warned_five=excluded.warned_five,warned_one=excluded.warned_one",
                    (domain,state["usage_date"],state["cycle"],state["elapsed"],int(state["warned_five"]),int(state["warned_one"])))
    def manual_counter(self) -> int:
        row=self.connection.execute("SELECT value FROM app_state WHERE key='manual_counter'").fetchone()
        return int(row[0]) if row else 0

    def increment_manual_counter(self) -> int:
        with self.connection:
            self.connection.execute("UPDATE app_state SET value=value+1 WHERE key='manual_counter'")
        return self.manual_counter()

    def reset_manual_counter(self) -> None:
        with self.connection:
            self.connection.execute("UPDATE app_state SET value=0 WHERE key='manual_counter'")
    def delete_all(self) -> None:
        with self.connection:
            self.connection.execute("DELETE FROM usage_sessions")
            self.connection.execute("DELETE FROM current_session")
            self.connection.execute("DELETE FROM tab_sessions")
            self.connection.execute("DELETE FROM current_tab")
            self.connection.execute("DELETE FROM site_limit_state")
            self.reset_manual_counter()

    def apply_retention(self, cutoff: datetime) -> None:
        with self.connection:
            self.connection.execute("DELETE FROM usage_sessions WHERE ended_at<?", (cutoff.isoformat(),))
            self.connection.execute("DELETE FROM tab_sessions WHERE ended_at<?", (cutoff.isoformat(),))

    def export(self, destination: Path) -> None:
        rows = self.connection.execute("SELECT * FROM usage_sessions ORDER BY started_at").fetchall()
        records = [dict(row) for row in rows]
        if destination.suffix.lower() == ".csv":
            with destination.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(records[0].keys()) if records else
                                        ["id", "app_id", "display_name", "started_at", "ended_at", "duration_seconds"])
                writer.writeheader()
                writer.writerows(records)
        else:
            destination.write_text(json.dumps(records, indent=2), encoding="utf-8")

    def close(self) -> None:
        self.connection.close()
