"""Application state shared by pages."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal

from ..core.engine import RunResult
from ..core.models import Project, default_project


class AppState(QObject):
    projectChanged = pyqtSignal()
    resultChanged = pyqtSignal()
    selectionChanged = pyqtSignal(int)
    message = pyqtSignal(str, str)
    runningChanged = pyqtSignal(bool)

    def __init__(self, project: Project | None = None):
        super().__init__()
        self.project = project or default_project()
        self.result: RunResult | None = None
        self.selected_cell = 0
        self.project_path: Path | None = None
        self.dirty = False
        self.result_stale = False
        self.running = False

    def set_project(self, project: Project, path: Path | None = None) -> None:
        self.project = project
        self.project_path = path
        self.dirty = False
        self.result = None
        self.result_stale = False
        self.selected_cell = 0
        self.projectChanged.emit()
        self.resultChanged.emit()

    def notify_project_changed(self) -> None:
        self.dirty = True
        self.result_stale = self.result is not None
        self.projectChanged.emit()

    def set_result(self, result: RunResult | None) -> None:
        self.result = result
        self.result_stale = False
        self.resultChanged.emit()

    def set_running(self, running: bool) -> None:
        self.running = running
        self.runningChanged.emit(running)

    def select_cell(self, cell: int) -> None:
        cell = max(0, int(cell))
        if cell != self.selected_cell:
            self.selected_cell = cell
            self.selectionChanged.emit(cell)

    def toast(self, text: str, tone: str = "info") -> None:
        self.message.emit(text, tone)
