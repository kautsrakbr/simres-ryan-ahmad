"""Shared UI atoms: panels, fields, pills, stat blocks, charts and states."""

from __future__ import annotations

import math
from typing import Iterable, Optional

from PyQt6.QtCore import QLocale, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import icons
from .theme import (
    ACCENT,
    ACCENT_2,
    BORDER,
    BORDER_STRONG,
    DANGER,
    GAS,
    OIL,
    SUCCESS,
    SURFACE,
    SURFACE_2,
    TEXT,
    TEXT_2,
    TEXT_3,
    TEXT_4,
    WARN,
    WATER,
)


def label(text: str = "", role: Optional[str] = None, wrap: bool = False) -> QLabel:
    w = QLabel(text)
    if role:
        w.setObjectName(role)
    w.setWordWrap(wrap)
    return w


def hline() -> QFrame:
    f = QFrame()
    f.setObjectName("HLine")
    f.setFrameShape(QFrame.Shape.NoFrame)
    f.setFixedHeight(1)
    return f


def vline() -> QFrame:
    f = QFrame()
    f.setObjectName("VLine")
    f.setFrameShape(QFrame.Shape.NoFrame)
    f.setFixedWidth(1)
    return f


class Panel(QFrame):
    def __init__(self, parent: QWidget | None = None, margins: tuple[int, int, int, int] = (16, 15, 16, 16), spacing: int = 12):
        super().__init__(parent)
        self.setObjectName("Panel")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(*margins)
        self.body.setSpacing(spacing)

    def add(self, widget: QWidget, stretch: int = 0):
        self.body.addWidget(widget, stretch)
        return widget

    def add_layout(self, layout, stretch: int = 0):
        self.body.addLayout(layout, stretch)
        return layout

    def add_stretch(self, stretch: int = 1) -> None:
        self.body.addStretch(stretch)

    def add_spacing(self, amount: int) -> None:
        self.body.addSpacing(amount)


class PageHeader(QWidget):
    def __init__(self, kicker: str, title: str, subtitle: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(3)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(14)
        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(3)
        left.addWidget(label(kicker.upper(), "PageKicker"))
        self.title = label(title, "PageTitle")
        left.addWidget(self.title)
        if subtitle:
            self.subtitle = label(subtitle, "PageSubtitle", wrap=True)
            left.addWidget(self.subtitle)
        top.addLayout(left, 1)
        self.actions = QHBoxLayout()
        self.actions.setContentsMargins(0, 0, 0, 0)
        self.actions.setSpacing(8)
        self.actions.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        top.addLayout(self.actions)
        root.addLayout(top)

    def add_action(self, widget: QWidget):
        self.actions.addWidget(widget)
        return widget


class FormRow(QWidget):
    def __init__(self, text: str, field: QWidget, unit: str = "", hint: str = "", label_width: int = 128):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(5)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        lab = label(text, "MonoFaint")
        lab.setFixedWidth(label_width)
        top.addWidget(lab)
        top.addWidget(field, 1)
        if unit:
            u = label(unit, "Unit")
            u.setMinimumWidth(30)
            top.addWidget(u)
        root.addLayout(top)
        if hint:
            h = label(hint, "Faint", wrap=True)
            h.setContentsMargins(label_width + 8, 0, 0, 0)
            root.addWidget(h)


def spin(minimum: int, maximum: int, value: int, step: int = 1, width: int = 112) -> QSpinBox:
    w = QSpinBox()
    w.setRange(minimum, maximum)
    w.setValue(value)
    w.setSingleStep(step)
    w.setMinimumWidth(width)
    w.setLocale(QLocale.c())
    w.setAlignment(Qt.AlignmentFlag.AlignRight)
    w.setButtonSymbols(QSpinBox.ButtonSymbols.UpDownArrows)
    return w


def dspin(minimum: float, maximum: float, value: float, decimals: int = 4, step: float = 1.0, width: int = 132) -> QDoubleSpinBox:
    w = QDoubleSpinBox()
    w.setRange(minimum, maximum)
    w.setDecimals(decimals)
    w.setValue(value)
    w.setSingleStep(step)
    w.setMinimumWidth(width)
    w.setLocale(QLocale.c())
    w.setAlignment(Qt.AlignmentFlag.AlignRight)
    return w


class SciField(QLineEdit):
    """A compact scientific-notation field for tolerances."""

    def __init__(self, value: float = 1e-7, width: int = 150):
        super().__init__()
        self.setMinimumWidth(width)
        self.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.setValue(value)

    def value(self) -> float:
        return float(self.text().strip().replace(",", "."))

    def setValue(self, value: float) -> None:
        self.setText(f"{float(value):.3g}")


def line(text: str = "", placeholder: str = "") -> QLineEdit:
    w = QLineEdit(text)
    w.setPlaceholderText(placeholder)
    return w


class SegmentedControl(QWidget):
    changed = pyqtSignal(str)

    def __init__(self, options: list[tuple[str, str]], current: str | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self._buttons: dict[str, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        for key, text in options:
            b = QPushButton(text)
            b.setProperty("kind", "segment")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _checked=False, k=key: self._on_click(k))
            self._group.addButton(b)
            self._buttons[key] = b
            lay.addWidget(b)
        lay.addStretch(1)
        self.set_value(current or options[0][0])

    def _on_click(self, key: str) -> None:
        self.changed.emit(key)

    def set_value(self, key: str) -> None:
        if key in self._buttons:
            self._buttons[key].setChecked(True)

    def value(self) -> str:
        for key, b in self._buttons.items():
            if b.isChecked():
                return key
        return next(iter(self._buttons), "")

    def clear_value(self) -> None:
        self._group.setExclusive(False)
        for b in self._buttons.values():
            b.setChecked(False)
        self._group.setExclusive(True)


class Pill(QLabel):
    def __init__(self, text: str = "", tone: str = "", parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setObjectName("Pill")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(22)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.set_tone(tone)

    def set_tone(self, tone: str) -> None:
        self.setProperty("tone", tone)
        self.style().unpolish(self)
        self.style().polish(self)


class StatBlock(QWidget):
    def __init__(self, caption: str, value: str = "-", note: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.caption = label(caption.upper(), "StatLabel")
        self.value = label(value, "StatValue")
        self.note = label(note, "StatNote")
        self.note.setVisible(bool(note))
        lay.addWidget(self.caption)
        lay.addWidget(self.value)
        lay.addWidget(self.note)

    def set(self, value: str, note: str | None = None) -> None:
        self.value.setText(value)
        if note is not None:
            self.note.setText(note)
            self.note.setVisible(bool(note))


class Sparkline(QWidget):
    def __init__(self, color: str = ACCENT_2, parent: QWidget | None = None):
        super().__init__(parent)
        self.values: list[float] = []
        self.color = QColor(color)
        self.setMinimumHeight(36)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def set_values(self, values: Iterable[float]) -> None:
        self.values = [float(v) for v in values]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = self.rect().adjusted(2, 4, -2, -4)
        p.setPen(QPen(QColor(BORDER), 1))
        p.drawLine(r.bottomLeft(), r.bottomRight())
        vals = self.values
        if len(vals) < 2:
            p.setPen(QColor(TEXT_4))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, "no series")
            return
        lo, hi = min(vals), max(vals)
        span = hi - lo if hi > lo else 1.0
        pts = []
        for i, v in enumerate(vals):
            x = r.left() + r.width() * i / (len(vals) - 1)
            y = r.bottom() - r.height() * (v - lo) / span
            pts.append(QPointF(x, y))
        path = QPainterPath(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        p.setPen(QPen(self.color, 1.6))
        p.drawPath(path)
        p.setBrush(self.color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(pts[-1], 2.4, 2.4)


class PhaseBar(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.values = (0.25, 0.70, 0.05)
        self.setMinimumHeight(46)

    def set_values(self, sw: float, so: float, sg: float) -> None:
        self.values = (max(0.0, sw), max(0.0, so), max(0.0, sg))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = self.rect().adjusted(0, 0, 0, -18)
        total = sum(self.values) or 1.0
        x = float(r.left())
        colors = (WATER, OIL, GAS)
        names = ("SW", "SO", "SG")
        for val, col, name in zip(self.values, colors, names):
            w = r.width() * val / total
            p.fillRect(QRectF(x, r.top(), max(0.0, w - 2), r.height()), QColor(col))
            if w > 38:
                p.setPen(QColor("#0A0A0B"))
                f = p.font()
                f.setFamily("Cascadia Mono")
                f.setPixelSize(10)
                p.setFont(f)
                p.drawText(QRectF(x, r.top(), w, r.height()), Qt.AlignmentFlag.AlignCenter, name)
            x += w
        p.setPen(QColor(TEXT_3))
        f = p.font()
        f.setFamily("Cascadia Mono")
        f.setPixelSize(9)
        p.setFont(f)
        labels = [f"Sw {self.values[0]:.3f}", f"So {self.values[1]:.3f}", f"Sg {self.values[2]:.3f}"]
        p.drawText(QRectF(r.left(), r.bottom() + 3, r.width(), 16), Qt.AlignmentFlag.AlignLeft, "   ".join(labels))


class Readout(QWidget):
    def __init__(self, caption: str, value: str = "-", parent: QWidget | None = None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        self.caption = label(caption, "MonoFaint")
        self.value = label(value, "Value")
        lay.addWidget(self.caption)
        lay.addStretch(1)
        lay.addWidget(self.value)

    def set(self, value: str) -> None:
        self.value.setText(value)


class EmptyState(QWidget):
    def __init__(self, title: str, body: str, action: QWidget | None = None, icon_name: str = "results", parent: QWidget | None = None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 32, 24, 32)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon = QLabel()
        icon.setPixmap(icons.make_icon(icon_name, TEXT_3, 34).pixmap(34, 34))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(icon)
        t = label(title, "PanelTitle")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(t)
        b = label(body, "Muted", wrap=True)
        b.setAlignment(Qt.AlignmentFlag.AlignCenter)
        b.setMaximumWidth(440)
        lay.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
        if action is not None:
            row = QHBoxLayout()
            row.addStretch(1)
            row.addWidget(action)
            row.addStretch(1)
            lay.addSpacing(6)
            lay.addLayout(row)


class LogConsole(QPlainTextEdit):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Console")
        self.setReadOnly(True)
        self.setMaximumBlockCount(4000)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)

    def append_line(self, text: str, prefix: str = "·") -> None:
        self.appendPlainText(f"{prefix}  {text}")
        self.verticalScrollBar().setValue(self.verticalScrollBar().maximum())


def configure_table(table: QTableWidget, headers: list[str], stretch_last: bool = True) -> None:
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setShowGrid(False)
    table.setWordWrap(False)
    table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
    table.horizontalHeader().setHighlightSections(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch if stretch_last else QHeaderView.ResizeMode.ResizeToContents)
    table.verticalHeader().setDefaultSectionSize(27)


def table_item(text: str, align_right: bool = False) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    if align_right:
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return item


def section_label(text: str) -> QLabel:
    return label(text.upper(), "SectionTitle")


class ToggleRow(QWidget):
    toggled = pyqtSignal(bool)

    def __init__(self, text: str, checked: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        from PyQt6.QtWidgets import QCheckBox

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.box = QCheckBox(text)
        self.box.setChecked(checked)
        self.box.toggled.connect(self.toggled)
        lay.addWidget(self.box)
        lay.addStretch(1)
