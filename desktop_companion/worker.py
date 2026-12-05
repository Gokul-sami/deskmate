"""Polling worker kept off the Qt GUI thread."""
from __future__ import annotations

import threading

from PySide6.QtCore import QThread, Signal

from .models import Observation
from .windows_monitor import WindowsMonitor


class MonitorWorker(QThread):
    observed = Signal(object)
    failed = Signal(str)

    def __init__(self, poll_interval_seconds: float = 1.0):
        super().__init__()
        self.poll_interval_seconds = poll_interval_seconds
        self._stop_event = threading.Event()

    def run(self) -> None:
        try:
            monitor = WindowsMonitor()
        except Exception as exc:
            self.failed.emit(str(exc))
            return
        while not self._stop_event.is_set():
            try:
                observation: Observation = monitor.observe()
                self.observed.emit(observation)
            except Exception as exc:
                self.failed.emit(f"Could not read the foreground application: {exc}")
            self._stop_event.wait(self.poll_interval_seconds)

    def stop(self) -> None:
        self._stop_event.set()
        self.wait(3000)
