"""Simulation worker thread."""

from __future__ import annotations

import copy
import traceback

from PyQt6.QtCore import QThread, pyqtSignal

from ..core.engine import run_simulation
from ..core.models import Project


class RunWorker(QThread):
    event = pyqtSignal(object)
    finished_result = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, project: Project, parent=None):
        super().__init__(parent)
        self._project = copy.deepcopy(project)
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    def _should_stop(self) -> bool:
        return self._stop

    def run(self) -> None:
        try:
            result = run_simulation(
                self._project,
                progress=lambda payload: self.event.emit(payload),
                should_stop=self._should_stop,
            )
            self.finished_result.emit(result)
        except Exception as exc:
            self.failed.emit(f"{exc}\n{traceback.format_exc(limit=4)}")
