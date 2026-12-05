import os
from datetime import timedelta

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from desktop_companion.app import DeskMate
from desktop_companion.avatar import AvatarWindow, avatar_icon
from desktop_companion.config import Settings
from desktop_companion.dashboard import DashboardWindow
from desktop_companion.models import Observation, TrackingState, UsageSession, local_now
from desktop_companion.settings_dialog import SettingsDialog
from desktop_companion.storage import UsageRepository


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    yield app
    app.closeAllWindows()
    app.processEvents()
    app.quit()


def test_avatar_renders_each_state(qapp):
    avatar = AvatarWindow()
    avatar.set_elapsed(3661)
    assert avatar.time_label.text() == "01:01:01"
    assert avatar.width() > 0 and avatar.height() > 0
    for seconds,color in ((10799,"#94a3b8"),(10800,"#94a3b8"),(18000,"#94a3b8")):
        avatar.set_elapsed(seconds)
        assert color in avatar.time_label.styleSheet()
    avatar.show()
    for state in TrackingState:
        avatar.set_state(state)
        qapp.processEvents()
        assert not avatar.grab().isNull()
        assert not avatar_icon(state).isNull()
    avatar.animation.stop()
    avatar.close()


def test_dashboard_and_settings_controls(qapp, tmp_path):
    repository = UsageRepository(tmp_path / "gui.db")
    now = local_now()
    repository.complete_session(UsageSession("code.exe", "Visual Studio Code",
                                             now - timedelta(seconds=20), now))
    dashboard = DashboardWindow(repository)
    assert "20s" in dashboard.total.text()
    assert dashboard.today_table.item(0, 0).text() == "Visual Studio Code"
    assert dashboard.counter_value.text() == "0"
    dashboard.counter_button.click()
    dashboard.counter_button.click()
    assert dashboard.counter_value.text() == "2"
    assert repository.manual_counter() == 2
    dashboard.counter_reset.click()
    assert dashboard.counter_value.text() == "0"
    original = Settings(avatar_x=123, avatar_y=456)
    dialog = SettingsDialog(original, dashboard)
    saved = []
    dialog.settings_saved.connect(saved.append)
    dialog._save()
    assert saved[0].avatar_x == 123
    assert saved[0].avatar_y == 456
    dashboard.timer.stop()
    dashboard.close()
    repository.close()


def test_controller_pause_resume_and_shutdown(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr("desktop_companion.app.save_settings", lambda settings: None)
    repository = UsageRepository(tmp_path / "controller.db")
    controller = DeskMate(qapp, Settings(avatar_visible=False), repository)
    controller.tracker.start()
    controller._on_observation(Observation("code.exe", "Visual Studio Code"))
    assert controller.current_state == TrackingState.ACTIVE
    controller.pause_for(30)
    assert controller.paused
    assert controller.current_state == TrackingState.PAUSED
    controller.resume()
    assert not controller.paused
    controller.shutdown()
    assert controller.tracker.state == TrackingState.STOPPED
    controller.dashboard.timer.stop()
    controller.avatar.animation.stop()
    controller.avatar.close()
    controller.dashboard.close()
    controller.tray_menu.deleteLater()
    controller.tray.deleteLater()
    controller.worker.deleteLater()
    controller.deleteLater()
    qapp.processEvents()
