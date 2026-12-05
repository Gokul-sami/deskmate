"""Compact floating active-time counter and matching tray icon."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QMouseEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QVBoxLayout, QWidget

from .models import TrackingState

COLORS = {
    TrackingState.ACTIVE: QColor("#77e3b2"), TrackingState.IDLE: QColor("#94a3b8"),
    TrackingState.PAUSED: QColor("#f6c76c"), TrackingState.STOPPED: QColor("#f28b82"),
}


def avatar_icon(state: TrackingState = TrackingState.ACTIVE, size: int = 64) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#222638"))
    painter.drawRoundedRect(3, 3, size - 6, size - 6, 13, 13)
    center = QPoint(size // 2, size // 2)
    radius = size // 4
    painter.setPen(QPen(COLORS[state], max(2, size // 18)))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(center, radius, radius)
    painter.drawLine(center, QPoint(center.x(), center.y() - radius // 2))
    painter.drawLine(center, QPoint(center.x() + radius // 2, center.y() + radius // 4))
    painter.end()
    return QIcon(pixmap)


class AvatarWindow(QWidget):
    dashboard_requested = Signal()
    pause_requested = Signal()
    hide_requested = Signal()
    quit_requested = Signal()
    position_changed = Signal(int, int)
    time_requested = Signal()

    def __init__(self, scale: float = 1.0):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool
        super().__init__(None, flags)
        self.setObjectName("avatar")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("DeskMate active time")
        self.state = TrackingState.IDLE
        self.drag_origin: QPoint | None = None
        self._scale = scale
        self.elapsed_seconds = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(0)
        self.time_label = QLabel("00:00:00")
        self.time_label.setObjectName("counterTime")
        layout.addWidget(self.time_label)
        self._apply_scale()
        self.setToolTip("Active computer time today\nClick for the activity dashboard")
        self.animation = QTimer(self)
        self.animation.timeout.connect(self.time_requested)
        self.animation.start(1000)

    def _apply_scale(self) -> None:
        self.resize(int(90 * self._scale), int(36 * self._scale))
        self.time_style = f"font-size: {int(16 * self._scale)}px; font-weight: 700; background: transparent;"
        self.time_label.setStyleSheet(self.time_style)

    def set_scale(self, scale: float) -> None:
        self._scale = scale
        self._apply_scale()

    def set_elapsed(self, seconds: float) -> None:
        self.elapsed_seconds = max(0, int(seconds))
        hours, remainder = divmod(self.elapsed_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        self.time_label.setText(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
        color = "#94a3b8"
        self.time_label.setStyleSheet(self.time_style + f" color: {color};");

    def set_state(self, state: TrackingState) -> None:
        self.state = state
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(COLORS[TrackingState.IDLE], 1.5))
        painter.setBrush(QColor(23, 26, 38, 245))
        painter.drawRoundedRect(QRectF(1, 1, self.width() - 2, self.height() - 2), 11, 11)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(COLORS[TrackingState.IDLE])
        painter.drawRoundedRect(QRectF(12, 5, 35, 2), 1, 1)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_origin)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            moved = self.drag_origin is not None and event.globalPosition().toPoint() != self.pos() + self.drag_origin
            self.drag_origin = None
            self.position_changed.emit(self.x(), self.y())
            if not moved:
                self.dashboard_requested.emit()

    def contextMenuEvent(self, event) -> None:
        menu = QMenu(self)
        dashboard = QAction("Open dashboard", self)
        dashboard.triggered.connect(self.dashboard_requested)
        pause = QAction("Pause / resume", self)
        pause.triggered.connect(self.pause_requested)
        hide = QAction("Hide timer", self)
        hide.triggered.connect(self.hide_requested)
        quit_action = QAction("Quit DeskMate", self)
        quit_action.triggered.connect(self.quit_requested)
        menu.addActions([dashboard, pause, hide])
        menu.addSeparator()
        menu.addAction(quit_action)
        menu.exec(event.globalPos())

    def clamp_to_screen(self) -> None:
        screen = QApplication.screenAt(self.pos()) or QApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.move(max(area.left(), min(self.x(), area.right() - self.width())),
                      max(area.top(), min(self.y(), area.bottom() - self.height())))
