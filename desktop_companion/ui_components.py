"""Purpose-built Qt widgets for the DeskMate dashboard."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QFrame, QVBoxLayout, QLabel, QWidget

from .formatting import duration


class WeeklyChart(QWidget):
    def __init__(self):
        super().__init__()
        self.values=[]
        self.setMinimumHeight(190)

    def set_values(self, values) -> None:
        self.values=values
        self.update()

    def paintEvent(self,event) -> None:
        if not self.values:
            return
        painter=QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        maximum=max(3600,max(value for _,value in self.values),1)
        count=len(self.values)
        slot=self.width()/count
        baseline=self.height()-32
        available=baseline-22
        for index,(label,value) in enumerate(self.values):
            x=index*slot+slot*.25
            width=slot*.5
            height=max(4,available*value/maximum)
            color=QColor("#8ee6c1") if index==count-1 else QColor("#3f5663")
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#202b38"))
            painter.drawRoundedRect(QRectF(x,22,width,available),5,5)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(x,baseline-height,width,height),5,5)
            painter.setPen(QPen(QColor("#8b99ab")))
            painter.drawText(QRectF(index*slot,baseline+8,slot,22),Qt.AlignmentFlag.AlignCenter,label)
        painter.end()


def card(title: str, object_name: str = "card") -> tuple[QFrame,QVBoxLayout]:
    frame=QFrame()
    frame.setObjectName(object_name)
    layout=QVBoxLayout(frame)
    layout.setContentsMargins(22,20,22,20)
    layout.setSpacing(10)
    if title:
        label=QLabel(title)
        label.setObjectName("cardTitle")
        layout.addWidget(label)
    return frame,layout


def metric_card(title: str) -> tuple[QFrame,QLabel]:
    frame,layout=card(title)
    value=QLabel("—")
    value.setObjectName("metricValue")
    layout.addWidget(value)
    return frame,value
