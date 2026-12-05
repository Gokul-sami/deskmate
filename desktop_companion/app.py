"""Qt application lifecycle and coordination of all DeskMate modules."""
from __future__ import annotations

import json
import logging
import socket
import sys
from datetime import datetime, time, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, QTimer
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from . import APP_NAME
from .avatar import AvatarWindow, avatar_icon
from .browser_activity import BrowserActivityManager
from .browser_server import BrowserServer
from .config import Settings, browser_token, data_directory, load_settings, save_settings
from .dashboard import DashboardWindow
from .models import Observation, TabObservation, TrackingState, local_now
from .settings_dialog import SettingsDialog
from .site_limits import SiteLimitEnforcer
from .startup import set_launch_at_startup
from .storage import UsageRepository
from .tracking import SessionTracker
from .worker import MonitorWorker

STYLE = """
QWidget { background: #171a26; color: #e8ecf5; font-size: 13px; }
QWidget#avatar { background: transparent; }
QLabel#heading { font-size: 26px; font-weight: 700; }
QLabel#total { font-size: 18px; color: #77e3b2; padding: 5px 0; }
QLabel#status { color: #94a3b8; }
QLabel#muted { color: #94a3b8; padding: 5px; }
QPushButton { background: #292e42; border: 1px solid #3b425c; border-radius: 6px; padding: 7px 11px; }
QPushButton:hover { background: #353b54; }
QPushButton#danger { color: #f5a1a1; }
QLineEdit, QSpinBox, QDoubleSpinBox { background: #222638; border: 1px solid #3b425c; padding: 5px; }
QTableWidget { background: #1d2130; alternate-background-color: #222638; gridline-color: #30364c; }
QHeaderView::section { background: #292e42; border: 0; padding: 8px; }
QTabBar::tab { background: #222638; padding: 8px 16px; }
QTabBar::tab:selected { background: #343b55; }
QMenu { background: #222638; border: 1px solid #3b425c; }
QMenu::item { padding: 7px 24px; }
QMenu::item:selected { background: #343b55; }
"""


class DeskMate(QObject):
    def __init__(self, app: QApplication, settings: Settings, repository: UsageRepository):
        super().__init__()
        self.app = app
        self.settings = settings
        self.repository = repository
        self.tracker = SessionTracker(settings.idle_threshold_seconds, max(15, settings.poll_interval_seconds * 4))
        self.tracker.exclusions = settings.exclusions
        self.paused = False
        self.current_state = TrackingState.STOPPED
        self.last_checkpoint = local_now()
        self.activity_date = local_now().date()
        self.completed_today_seconds = 0.0
        self.last_observation = Observation(None)
        self.current_tab = None
        self.hidden_by_fullscreen = False
        self.browser_activity = BrowserActivityManager(repository, SiteLimitEnforcer(settings.limited_sites or [], settings.site_daily_limit_seconds, settings.site_reopen_allowance_seconds, settings.site_redirect_url))
        self.browser_server = BrowserServer(self._handle_browser_message)
        self.avatar = AvatarWindow(settings.avatar_scale)
        self.dashboard = DashboardWindow(repository)
        self.tray = QSystemTrayIcon(avatar_icon(TrackingState.IDLE), self)
        self.tray.setToolTip("DeskMate — starting")
        self.tray_menu = QMenu()
        self.tray.setContextMenu(self.tray_menu)
        self._build_tray()
        self.worker = MonitorWorker(settings.poll_interval_seconds)
        self.worker.observed.connect(self._on_observation)
        self.worker.failed.connect(self._on_monitor_error)
        self.pause_timer = QTimer(self)
        self.pause_timer.setSingleShot(True)
        self.pause_timer.timeout.connect(self.resume)
        self.avatar.dashboard_requested.connect(self.show_dashboard)
        self.avatar.pause_requested.connect(self.toggle_pause)
        self.avatar.hide_requested.connect(self.hide_avatar)
        self.avatar.quit_requested.connect(self.app.quit)
        self.avatar.position_changed.connect(self._save_avatar_position)
        self.avatar.time_requested.connect(self._update_activity_time)
        self.dashboard.settings_requested.connect(self.show_settings)
        self.dashboard.show_timer_requested.connect(self.show_avatar)
        self.dashboard.export_requested.connect(self.export_data)
        self.dashboard.delete_requested.connect(self.delete_data)
        self.tray.activated.connect(self._tray_activated)
        if settings.avatar_x is not None and settings.avatar_y is not None:
            self.avatar.move(settings.avatar_x, settings.avatar_y)
        else:
            self.avatar.move(80, 100)
        self.avatar.clamp_to_screen()
        self._recalculate_activity_time()
        self._update_activity_time()

    def _build_tray(self) -> None:
        self.tray_menu.clear()
        self.tray_menu.addAction("Open dashboard", self.show_dashboard)
        self.pause_action = self.tray_menu.addAction("Pause monitoring", self.toggle_pause)
        timed = self.tray_menu.addMenu("Pause for")
        timed.addAction("30 minutes", lambda: self.pause_for(30))
        timed.addAction("1 hour", lambda: self.pause_for(60))
        timed.addAction("Until resumed", lambda: self.pause_for(0))
        self.tray_menu.addAction("Show / hide timer", self.toggle_avatar)
        self.tray_menu.addAction("Settings", self.show_settings)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction("Quit DeskMate", self.app.quit)

    def start(self) -> None:
        self.tracker.start()
        self.worker.start()
        self.browser_server.start()
        self.tray.show()
        self.avatar.setVisible(self.settings.avatar_visible)
        self._set_state(TrackingState.IDLE)
        if self.settings.launch_at_startup:
            try:
                set_launch_at_startup(True)
            except OSError as exc:
                logging.warning("Could not confirm startup registration: %s", exc)
        if self.settings.retention_days:
            self.repository.apply_retention(local_now() - timedelta(days=self.settings.retention_days))
        self._recalculate_activity_time()
        self._update_activity_time()

    def current_settings(self) -> Settings:
        return self.settings

    def _on_observation(self, observation: Observation) -> None:
        now = local_now()
        self.last_observation = observation
        self._update_fullscreen(observation)
        if observation.app_id not in {"chrome.exe","firefox.exe","msedge.exe","opera.exe"}:
            self.browser_activity.process(None,now,False)
        try:
            self._store_completed(self.tracker.process(observation, now, self.paused))
            self._set_state(TrackingState.PAUSED if self.paused else self.tracker.state)
            self._update_activity_time()
            interval = max(15.0, self.settings.poll_interval_seconds * 10)
            if (now - self.last_checkpoint).total_seconds() >= interval:
                self.repository.checkpoint(self.tracker.current_session(now), now)
                self.last_checkpoint = now
        except Exception:
            logging.exception("Could not persist an activity observation")
            self.tray.showMessage(APP_NAME, "Activity could not be saved. See the local log for details.",
                                  QSystemTrayIcon.MessageIcon.Warning)

    def _handle_browser_message(self, message: dict) -> dict:
        if message.get("type") == "activate":
            self.show_avatar()
            self.show_dashboard()
            return {"commands":[],"activated":True}
        if message.get("type") != "active":
            return {"commands":[]}
        try:
            tab = TabObservation(str(message["browser"]),int(message["tabId"]),int(message["windowId"]),
                str(message.get("title","Untitled"))[:500],str(message.get("url",""))[:4000],str(message.get("domain","")))
        except (KeyError,TypeError,ValueError):
            return {"commands":[],"error":"Invalid tab event"}
        self.current_tab = tab
        active = (self.settings.browser_tracking_enabled and not self.paused and
                  self.last_observation.app_id == tab.browser and
                  self.last_observation.idle_seconds < self.settings.idle_threshold_seconds)
        commands = self.browser_activity.process(tab,local_now(),active)
        return {"commands":commands}

    def _update_fullscreen(self, observation: Observation) -> None:
        if not self.settings.hide_timer_fullscreen:
            return
        if observation.is_fullscreen and self.settings.avatar_visible and self.avatar.isVisible():
            self.hidden_by_fullscreen = True
            self.avatar.hide()
        elif not observation.is_fullscreen and self.hidden_by_fullscreen:
            self.hidden_by_fullscreen = False
            if self.settings.avatar_visible:
                self.avatar.show()
    def _store_completed(self, sessions) -> None:
        if not sessions:
            return
        for session in sessions:
            self.repository.complete_session(session)
        self._recalculate_activity_time()
        self.dashboard.refresh()

    def _recalculate_activity_time(self) -> None:
        now = local_now()
        self.activity_date = now.date()
        start = datetime.combine(now.date(), time.min, tzinfo=now.tzinfo)
        self.completed_today_seconds = self.repository.total_seconds(start, now + timedelta(seconds=1))

    def _update_activity_time(self) -> None:
        now = local_now()
        if now.date() != self.activity_date:
            self._recalculate_activity_time()
        current = self.tracker.current_session(now)
        current_seconds = current.duration_seconds if current else 0.0
        self.avatar.set_elapsed(self.completed_today_seconds + current_seconds)

    def _set_state(self, state: TrackingState) -> None:
        if state == self.current_state:
            return
        self.current_state = state
        self.avatar.set_state(state)
        self.dashboard.set_state(state)
        self.tray.setIcon(avatar_icon(state))
        self.tray.setToolTip(f"DeskMate — {state.value.title()}")

    def toggle_pause(self) -> None:
        if self.paused:
            self.resume()
        else:
            self.pause_for(0)

    def pause_for(self, minutes: int) -> None:
        self.paused = True
        self.pause_timer.stop()
        if minutes:
            self.pause_timer.start(minutes * 60 * 1000)
        self._store_completed(self.tracker.process(Observation(None), local_now(), paused=True))
        self.repository.checkpoint(None, local_now())
        self._update_activity_time()
        self.pause_action.setText("Resume monitoring")
        self._set_state(TrackingState.PAUSED)

    def resume(self) -> None:
        self.paused = False
        self.pause_timer.stop()
        self.pause_action.setText("Pause monitoring")
        self._set_state(TrackingState.IDLE)

    def hide_avatar(self) -> None:
        self.settings.avatar_visible = False
        self.avatar.hide()
        save_settings(self.settings)

    def show_avatar(self) -> None:
        self.settings.avatar_visible = True
        self.hidden_by_fullscreen = False
        self.avatar.show()
        self.avatar.clamp_to_screen()
        save_settings(self.settings)

    def toggle_avatar(self) -> None:
        self.settings.avatar_visible = not self.avatar.isVisible()
        self.avatar.setVisible(self.settings.avatar_visible)
        if self.settings.avatar_visible:
            self.avatar.clamp_to_screen()
        save_settings(self.settings)

    def _save_avatar_position(self, x: int, y: int) -> None:
        self.settings.avatar_x, self.settings.avatar_y = x, y
        save_settings(self.settings)

    def show_dashboard(self) -> None:
        self.dashboard.refresh()
        self.dashboard.show()
        self.dashboard.raise_()
        self.dashboard.activateWindow()

    def show_settings(self) -> None:
        dialog = SettingsDialog(self.settings, self.dashboard)
        dialog.settings_saved.connect(self.apply_settings)
        dialog.exec()

    def apply_settings(self, settings: Settings) -> None:
        try:
            if settings.launch_at_startup != self.settings.launch_at_startup:
                set_launch_at_startup(settings.launch_at_startup)
        except OSError as exc:
            settings.launch_at_startup = self.settings.launch_at_startup
            QMessageBox.warning(self.dashboard, "Startup setting", str(exc))
        self.settings = settings
        save_settings(settings)
        self.tracker.idle_threshold_seconds = settings.idle_threshold_seconds
        self.tracker.max_gap_seconds = max(15, settings.poll_interval_seconds * 4)
        self.tracker.exclusions = settings.exclusions
        self.browser_activity.enforcer.sites = set(settings.limited_sites or [])
        self.browser_activity.enforcer.daily_limit = settings.site_daily_limit_seconds
        self.browser_activity.enforcer.reopen_allowance = settings.site_reopen_allowance_seconds
        self.worker.poll_interval_seconds = settings.poll_interval_seconds
        self.avatar.set_scale(settings.avatar_scale)
        self.avatar.clamp_to_screen()
        self.avatar.setVisible(settings.avatar_visible)
        if settings.retention_days:
            self.repository.apply_retention(local_now() - timedelta(days=settings.retention_days))
        self._recalculate_activity_time()
        self._update_activity_time()
        self.dashboard.refresh()

    def export_data(self, path: str) -> None:
        try:
            self.repository.export(Path(path))
            self.tray.showMessage(APP_NAME, f"Activity exported to {path}", QSystemTrayIcon.MessageIcon.Information)
        except OSError as exc:
            QMessageBox.warning(self.dashboard, "Export failed", str(exc))

    def delete_data(self) -> None:
        self.repository.delete_all()
        self.browser_activity.enforcer.states.clear()
        self._recalculate_activity_time()
        self._update_activity_time()
        self.dashboard.refresh()
        self.tray.showMessage(APP_NAME, "All saved activity has been deleted.", QSystemTrayIcon.MessageIcon.Information)

    def _on_monitor_error(self, message: str) -> None:
        logging.error(message)
        self.tray.showMessage(APP_NAME, message, QSystemTrayIcon.MessageIcon.Warning)

    def _tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_dashboard()

    def shutdown(self) -> None:
        if self.tracker.state == TrackingState.STOPPED:
            return
        self.worker.stop()
        self.browser_server.stop()
        self.browser_activity.process(None,local_now(),False)
        self.pause_timer.stop()
        self.dashboard.timer.stop()
        self.avatar.animation.stop()
        now = local_now()
        try:
            self._store_completed(self.tracker.stop(now))
            self.repository.checkpoint(None, now)
            save_settings(self.settings)
        finally:
            self.repository.close()
            self.tray.hide()


def configure_logging() -> None:
    handler = RotatingFileHandler(data_directory() / "deskmate.log", maxBytes=1_000_000,
                                  backupCount=2, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler],
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def activate_existing_instance() -> bool:
    try:
        with socket.create_connection(("127.0.0.1",47654),timeout=1.5) as connection:
            request=json.dumps({"type":"activate","token":browser_token()})+"\n"
            connection.sendall(request.encode("utf-8"))
            connection.settimeout(1.5)
            response=connection.recv(65536)
        return bool(response)
    except OSError:
        return False

def main() -> int:
    configure_logging()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(STYLE)
    lock = QLockFile(str(data_directory() / "deskmate.lock"))
    if not lock.tryLock(100):
        if not activate_existing_instance():
            QMessageBox.information(None, APP_NAME, "DeskMate is running in the background. Open its tray icon and choose Open dashboard.")
        return 0
    repository = None
    try:
        repository = UsageRepository(data_directory() / "activity.db")
        controller = DeskMate(app, load_settings(), repository)
        app.aboutToQuit.connect(controller.shutdown)
        controller.start()
        logging.info("DeskMate started")
        return app.exec()
    except Exception:
        logging.exception("DeskMate failed to start")
        if repository is not None:
            repository.close()
        QMessageBox.critical(None, APP_NAME, "DeskMate could not start. See deskmate.log in the local data folder.")
        return 1
    finally:
        lock.unlock()


if __name__ == "__main__":
    raise SystemExit(main())
