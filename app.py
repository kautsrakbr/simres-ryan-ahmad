"""SIMRES desktop entry point.

Run with:  python app.py
"""

from __future__ import annotations

import os
import sys

os.environ.setdefault("PYQTGRAPH_QT_LIB", "PyQt6")

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication

from simres.ui.main_window import MainWindow
from simres.ui.theme import apply_theme


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("SIMRES")
    app.setApplicationDisplayName("SIMRES · Black Oil")
    app.setOrganizationName("TM6110")
    apply_theme(app)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
