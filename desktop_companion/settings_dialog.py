"""User-facing monitoring, privacy, avatar, and startup preferences."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
    QLabel, QLineEdit, QMessageBox, QSpinBox, QVBoxLayout,
)

from .config import Settings


class SettingsDialog(QDialog):
    settings_saved = Signal(object)
    startup_error = Signal(str)

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.original_settings = settings
        self.setWindowTitle("DeskMate settings")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.poll = QDoubleSpinBox()
        self.poll.setRange(0.25, 10.0)
        self.poll.setSingleStep(0.25)
        self.poll.setSuffix(" seconds")
        self.poll.setValue(settings.poll_interval_seconds)
        self.idle = QSpinBox()
        self.idle.setRange(30, 86400)
        self.idle.setSuffix(" seconds")
        self.idle.setValue(settings.idle_threshold_seconds)
        self.scale = QDoubleSpinBox()
        self.scale.setRange(0.6, 2.0)
        self.scale.setSingleStep(0.1)
        self.scale.setValue(settings.avatar_scale)
        self.retention = QSpinBox()
        self.retention.setRange(0, 3650)
        self.retention.setSpecialValueText("Keep forever")
        self.retention.setSuffix(" days")
        self.retention.setValue(settings.retention_days)
        self.avatar_visible = QCheckBox("Show the floating timer")
        self.avatar_visible.setChecked(settings.avatar_visible)
        self.startup = QCheckBox("Launch DeskMate when I sign in")
        self.startup.setChecked(settings.launch_at_startup)
        self.exclusions = QLineEdit(", ".join(settings.excluded_apps or []))
        self.exclusions.setPlaceholderText("example.exe, private-app.exe")
        self.limited_sites = QLineEdit(", ".join(settings.limited_sites or []))
        self.browser_tracking = QCheckBox("Log active browser tab title and URL")
        self.browser_tracking.setChecked(settings.browser_tracking_enabled)
        self.fullscreen = QCheckBox("Hide timer during fullscreen")
        self.fullscreen.setChecked(settings.hide_timer_fullscreen)
        form.addRow("Polling interval", self.poll)
        form.addRow("Idle after", self.idle)
        form.addRow("Timer size", self.scale)
        form.addRow("Delete history after", self.retention)
        form.addRow("Excluded apps", self.exclusions)
        form.addRow("Limited websites", self.limited_sites)
        form.addRow(self.browser_tracking)
        form.addRow(self.fullscreen)
        form.addRow(self.avatar_visible)
        form.addRow(self.startup)
        layout.addLayout(form)
        privacy = QLabel("Executable names and optional active-tab titles/URLs are collected. Other window titles, "
                         "screenshots, keystrokes, and clipboard contents are never collected.")
        privacy.setWordWrap(True)
        privacy.setObjectName("muted")
        layout.addWidget(privacy)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _save(self) -> None:
        settings = Settings(
            poll_interval_seconds=self.poll.value(), idle_threshold_seconds=self.idle.value(),
            avatar_visible=self.avatar_visible.isChecked(), avatar_scale=self.scale.value(),
            excluded_apps=[value.strip() for value in self.exclusions.text().split(",")],
            launch_at_startup=self.startup.isChecked(), retention_days=self.retention.value(),
            avatar_x=self.original_settings.avatar_x, avatar_y=self.original_settings.avatar_y,
            limited_sites=[value.strip() for value in self.limited_sites.text().split(",")],
            browser_tracking_enabled=self.browser_tracking.isChecked(),
            hide_timer_fullscreen=self.fullscreen.isChecked(),
            site_daily_limit_seconds=self.original_settings.site_daily_limit_seconds,
            site_reopen_allowance_seconds=self.original_settings.site_reopen_allowance_seconds,
            site_redirect_url=self.original_settings.site_redirect_url,
        )
        self.settings_saved.emit(settings)
        self.accept()