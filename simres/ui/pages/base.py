"""Page scaffolding and formatting helpers."""

from __future__ import annotations

import math

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from ..state import AppState


def fmt_num(value: float, digits: int = 1) -> str:
    if value is None or not math.isfinite(value):
        return "-"
    a = abs(value)
    if a >= 1_000_000_000:
        return f"{value / 1e9:,.{digits}f}B"
    if a >= 1_000_000:
        return f"{value / 1e6:,.{digits}f}M"
    if a >= 10_000:
        return f"{value:,.0f}"
    if a >= 100:
        return f"{value:,.{digits}f}"
    if a >= 1:
        return f"{value:,.{max(1, digits)}f}"
    if a == 0:
        return "0"
    return f"{value:.4g}"


def fmt_sci(value: float, digits: int = 2) -> str:
    if value is None or not math.isfinite(value):
        return "-"
    if value == 0:
        return "0"
    return f"{value:.{digits}e}"


class Page(QWidget):
    navigate = pyqtSignal(str)

    def __init__(self, state: AppState, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        self.setObjectName("Page")

    def refresh(self) -> None:
        pass

    def on_show(self) -> None:
        pass


class ScrollPage(Page):
    def __init__(self, state: AppState, parent: QWidget | None = None):
        super().__init__(state, parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.container = QWidget()
        self.container.setObjectName("Page")
        self.content = QVBoxLayout(self.container)
        self.content.setContentsMargins(30, 26, 30, 34)
        self.content.setSpacing(18)
        self.scroll.setWidget(self.container)
        outer.addWidget(self.scroll)

    def add(self, widget: QWidget, stretch: int = 0):
        self.content.addWidget(widget, stretch)
        return widget

    def add_layout(self, layout, stretch: int = 0):
        self.content.addLayout(layout, stretch)
        return layout

    def add_stretch(self, stretch: int = 1) -> None:
        self.content.addStretch(stretch)


class SplitPage(Page):
    def __init__(self, state: AppState, parent: QWidget | None = None):
        super().__init__(state, parent)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(30, 24, 30, 28)
        self.root.setSpacing(16)
