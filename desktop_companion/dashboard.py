"""Professional local activity workspace for DeskMate."""
from __future__ import annotations

from datetime import datetime,time,timedelta
from PySide6.QtCore import Qt,QTimer,Signal
from PySide6.QtWidgets import (QFileDialog,QHBoxLayout,QHeaderView,QLabel,QListWidget,
    QMainWindow,QMessageBox,QPushButton,QStackedWidget,QTabWidget,QTableWidget,
    QTableWidgetItem,QVBoxLayout,QWidget)

from .formatting import duration,local_timestamp
from .models import TrackingState,local_now
from .storage import UsageRepository
from .ui_components import WeeklyChart,card,metric_card


class UsageTable(QTableWidget):
    def __init__(self):
        super().__init__(0,4)
        self.setHorizontalHeaderLabels(["Application","Active time","Sessions","Average"])
        self.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        for column in (1,2,3): self.horizontalHeader().setSectionResizeMode(column,QHeaderView.ResizeMode.ResizeToContents)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.setAlternatingRowColors(True)

    def show_summaries(self,summaries) -> None:
        self.setRowCount(max(1,len(summaries)))
        if not summaries:
            self.setItem(0,0,QTableWidgetItem("No completed activity in this period yet"))
            return
        for row,summary in enumerate(summaries):
            values=[summary.display_name,duration(summary.total_seconds),str(summary.session_count),duration(summary.average_seconds)]
            for column,value in enumerate(values): self.setItem(row,column,QTableWidgetItem(value))


class DashboardWindow(QMainWindow):
    settings_requested=Signal()
    show_timer_requested=Signal()
    pause_requested=Signal()
    export_requested=Signal(str)
    delete_requested=Signal()

    def __init__(self,repository: UsageRepository):
        super().__init__()
        self.repository=repository
        self.setWindowTitle("DeskMate — Workspace")
        self.resize(1080,760)
        self.setMinimumSize(900,640)
        central=QWidget(); central.setObjectName("workspace"); self.setCentralWidget(central)
        root=QHBoxLayout(central); root.setContentsMargins(0,0,0,0); root.setSpacing(0)
        sidebar=QWidget(); sidebar.setObjectName("sidebar"); sidebar.setFixedWidth(205)
        side=QVBoxLayout(sidebar); side.setContentsMargins(22,30,16,24); side.setSpacing(8)
        brand=QLabel("DeskMate"); brand.setObjectName("brand"); side.addWidget(brand)
        caption=QLabel("Your local activity workspace"); caption.setObjectName("muted"); caption.setWordWrap(True); side.addWidget(caption)
        side.addSpacing(28)
        self.navigation=QListWidget(); self.navigation.setObjectName("navigation")
        self.navigation.addItems(["Overview","Applications","Browser activity","Data & privacy"])
        self.navigation.setCurrentRow(0); side.addWidget(self.navigation)
        side.addStretch()
        privacy=QLabel("●  Local and private\nNo cloud account\nNo screenshots\nNo keystrokes"); privacy.setObjectName("privacy"); side.addWidget(privacy)
        root.addWidget(sidebar)
        self.pages=QStackedWidget(); root.addWidget(self.pages,1)
        self.pages.addWidget(self._overview_page())
        self.pages.addWidget(self._applications_page())
        self.pages.addWidget(self._browser_page())
        self.pages.addWidget(self._data_page())
        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.timer=QTimer(self); self.timer.timeout.connect(self.refresh); self.timer.start(15000)
        self.refresh()

    @staticmethod
    def _title(text: str,subtitle: str) -> QWidget:
        widget=QWidget(); layout=QVBoxLayout(widget); layout.setContentsMargins(0,0,0,0)
        title=QLabel(text); title.setObjectName("pageTitle"); layout.addWidget(title)
        sub=QLabel(subtitle); sub.setObjectName("muted"); layout.addWidget(sub)
        return widget

    def _page(self,title: str,subtitle: str) -> tuple[QWidget,QVBoxLayout]:
        page=QWidget(); layout=QVBoxLayout(page); layout.setContentsMargins(34,30,34,28); layout.setSpacing(18)
        layout.addWidget(self._title(title,subtitle))
        return page,layout

    def _overview_page(self) -> QWidget:
        page,layout=self._page("Overview",local_now().strftime("%A, %d %B"))
        hero_row=QHBoxLayout(); hero_row.setSpacing(18)
        hero,hero_layout=card("ACTIVE TIME TODAY","hero")
        self.total=QLabel(); self.total.setObjectName("heroValue"); hero_layout.addWidget(self.total)
        self.status=QLabel("Monitoring"); self.status.setObjectName("statusPill"); hero_layout.addWidget(self.status)
        actions=QHBoxLayout()
        show=QPushButton("Show timer  →"); show.clicked.connect(self.show_timer_requested)
        self.pause_button=QPushButton("Pause tracking"); self.pause_button.setObjectName("secondary"); self.pause_button.clicked.connect(self.pause_requested)
        actions.addWidget(show); actions.addWidget(self.pause_button); actions.addStretch(); hero_layout.addLayout(actions)
        hero_row.addWidget(hero,3)
        counter,counter_layout=card("COUNTER","counterCard")
        self.counter_value=QLabel("0"); self.counter_value.setObjectName("counterValue"); counter_layout.addWidget(self.counter_value)
        counter_buttons=QHBoxLayout(); self.counter_button=QPushButton("+1"); self.counter_reset=QPushButton("Reset"); self.counter_reset.setObjectName("secondary")
        self.counter_button.clicked.connect(self._increment_counter); self.counter_reset.clicked.connect(self._reset_counter)
        counter_buttons.addWidget(self.counter_button); counter_buttons.addWidget(self.counter_reset); counter_layout.addLayout(counter_buttons)
        hero_row.addWidget(counter,1); layout.addLayout(hero_row)
        metrics=QHBoxLayout(); metrics.setSpacing(18)
        most,self.most_used=metric_card("MOST USED APPLICATION"); longest,self.longest_session=metric_card("LONGEST SESSION TODAY")
        metrics.addWidget(most); metrics.addWidget(longest); layout.addLayout(metrics)
        chart_card,chart_layout=card("Your last seven days")
        self.weekly_chart=WeeklyChart(); chart_layout.addWidget(self.weekly_chart); layout.addWidget(chart_card)
        recent,recent_layout=card("Recent sessions · Latest 5")
        self.recent_table=QTableWidget(0,3); self.recent_table.setHorizontalHeaderLabels(["Time","Application","Duration"])
        self.recent_table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.Stretch)
        self.recent_table.verticalHeader().setVisible(False); self.recent_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.recent_table.setMaximumHeight(180); recent_layout.addWidget(self.recent_table); layout.addWidget(recent)
        layout.addStretch(); return page

    def _applications_page(self) -> QWidget:
        page,layout=self._page("Applications","Understand where your active time goes")
        self.tabs=QTabWidget(); self.today_table,self.week_table=UsageTable(),UsageTable()
        self.tabs.addTab(self.today_table,"Today"); self.tabs.addTab(self.week_table,"Last 7 days"); layout.addWidget(self.tabs)
        return page

    def _browser_page(self) -> QWidget:
        page,layout=self._page("Browser activity","Only the active tab is recorded · background tabs stay private")
        self.browser_table=QTableWidget(0,4); self.browser_table.setHorizontalHeaderLabels(["Page","Domain","URL","Active time"])
        self.browser_table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        self.browser_table.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeMode.Stretch)
        self.browser_table.verticalHeader().setVisible(False); self.browser_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.browser_table); return page

    def _data_page(self) -> QWidget:
        page,layout=self._page("Data & privacy","Your activity stays on this laptop")
        controls,controls_layout=card("Workspace controls")
        settings=QPushButton("Open settings  →"); settings.clicked.connect(self.settings_requested)
        refresh=QPushButton("Refresh activity"); refresh.setObjectName("secondary"); refresh.clicked.connect(self.refresh)
        controls_layout.addWidget(settings); controls_layout.addWidget(refresh); layout.addWidget(controls)
        exports,exports_layout=card("Take your data with you")
        json_button=QPushButton("Export JSON"); csv_button=QPushButton("Export CSV"); csv_button.setObjectName("secondary")
        json_button.clicked.connect(lambda:self._choose_export("json")); csv_button.clicked.connect(lambda:self._choose_export("csv"))
        exports_layout.addWidget(json_button); exports_layout.addWidget(csv_button); layout.addWidget(exports)
        danger,danger_layout=card("Delete local history")
        label=QLabel("Permanently remove application sessions, active-tab history, limits, and the counter."); label.setObjectName("muted"); label.setWordWrap(True); danger_layout.addWidget(label)
        delete=QPushButton("Delete all data"); delete.setObjectName("danger"); delete.clicked.connect(self._confirm_delete); danger_layout.addWidget(delete); layout.addWidget(danger)
        layout.addStretch(); return page

    @staticmethod
    def _day_start(value: datetime) -> datetime:
        return datetime.combine(value.date(),time.min,tzinfo=value.tzinfo)

    def refresh(self) -> None:
        now=local_now(); start=self._day_start(now); end=now+timedelta(seconds=1)
        today=self.repository.summaries(start,end); self.today_table.show_summaries(today)
        self.week_table.show_summaries(self.repository.summaries(start-timedelta(days=6),end))
        self.total.setText(f"{duration(sum(item.total_seconds for item in today))} active")
        self.counter_value.setText(str(self.repository.manual_counter()))
        self.most_used.setText(today[0].display_name if today else "No activity yet")
        sessions=self.repository.sessions(start,end)
        longest=max(sessions,key=lambda session:session.duration_seconds,default=None)
        self.longest_session.setText(f"{duration(longest.duration_seconds)} · {longest.display_name}" if longest else "No sessions yet")
        values=[]
        for offset in range(6,-1,-1):
            day=start-timedelta(days=offset); seconds=self.repository.total_seconds(day,day+timedelta(days=1))
            values.append((day.strftime("%a"),seconds))
        self.weekly_chart.set_values(values)
        recent=sessions[-5:]; self.recent_table.setRowCount(len(recent))
        for row,session in enumerate(reversed(recent)):
            for column,value in enumerate([local_timestamp(session.started_at),session.display_name,duration(session.duration_seconds)]):
                self.recent_table.setItem(row,column,QTableWidgetItem(value))
        tabs=self.repository.recent_tabs(start,50); self.browser_table.setRowCount(len(tabs))
        for row,tab in enumerate(tabs):
            for column,value in enumerate([tab["title"],tab["domain"],tab["url"],duration(tab["duration_seconds"])]):
                self.browser_table.setItem(row,column,QTableWidgetItem(str(value)))

    def _increment_counter(self) -> None:
        self.counter_value.setText(str(self.repository.increment_manual_counter()))

    def _reset_counter(self) -> None:
        self.repository.reset_manual_counter(); self.counter_value.setText("0")

    def set_state(self,state: TrackingState) -> None:
        labels={TrackingState.ACTIVE:"● Tracking active",TrackingState.IDLE:"● Computer idle",TrackingState.PAUSED:"Ⅱ Tracking paused",TrackingState.STOPPED:"■ Tracking stopped"}
        self.status.setText(labels[state]); self.pause_button.setText("Resume tracking" if state==TrackingState.PAUSED else "Pause tracking")

    def _choose_export(self,extension: str) -> None:
        path,_=QFileDialog.getSaveFileName(self,"Export activity",f"deskmate-activity.{extension}",f"{extension.upper()} files (*.{extension})")
        if path: self.export_requested.emit(path)

    def _confirm_delete(self) -> None:
        answer=QMessageBox.warning(self,"Delete all activity?","This permanently deletes every saved session. This cannot be undone.",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.Cancel)
        if answer==QMessageBox.StandardButton.Yes: self.delete_requested.emit()
