"""Well placement and control page."""

from __future__ import annotations

import math

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core.constants import TRANSMISSIBILITY_FACTOR
from ...core.models import WellSpec
from ..theme import ACCENT, TEXT_2, TEXT_3, TEXT_4
from ..viewer3d import GridViewer3D
from ..widgets import (
    FormRow,
    Panel,
    PageHeader,
    SegmentedControl,
    dspin,
    hline,
    label,
    line,
    spin,
)
from .base import SplitPage, fmt_num


class WellsPage(SplitPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        header = PageHeader(
            "Model",
            "Wells",
            "A fixed-rate source at the centre block. BHP control uses the Peaceman index for comparison.",
        )
        b_apply = QPushButton("Apply well")
        b_apply.setProperty("kind", "primary")
        b_apply.clicked.connect(self.apply)
        header.add_action(b_apply)
        self.root.addWidget(header)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)

        left_wrap = QWidget()
        left_wrap.setObjectName("Page")
        left = QVBoxLayout(left_wrap)
        left.setContentsMargins(0, 0, 8, 0)
        left.setSpacing(12)
        list_panel = Panel(margins=(14, 13, 14, 14), spacing=8)
        list_panel.body.addWidget(label("COMPLETIONS", "PageKicker"))
        self.list = QListWidget()
        self.list.setMinimumHeight(96)
        self.list.setMaximumHeight(140)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.list.currentRowChanged.connect(self._load_selected)
        list_panel.add(self.list)
        tools = QHBoxLayout()
        b_add = QPushButton("Add")
        b_add.setProperty("kind", "ghost")
        b_add.clicked.connect(self._add)
        b_remove = QPushButton("Remove")
        b_remove.setProperty("kind", "ghost")
        b_remove.clicked.connect(self._remove)
        tools.addWidget(b_add)
        tools.addWidget(b_remove)
        tools.addStretch(1)
        self.count_label = label("", "Faint")
        tools.addWidget(self.count_label)
        list_panel.body.addLayout(tools)
        left.addWidget(list_panel)

        form = Panel(margins=(16, 15, 16, 16), spacing=9)
        form.body.addWidget(label("WELL DEFINITION", "PageKicker"))
        self.name = line("PROD-1")
        self.i = spin(1, 200, 25, width=80)
        self.j = spin(1, 200, 25, width=80)
        self.type = SegmentedControl([("production", "Producer"), ("injection", "Injector")], "production")
        self.control = SegmentedControl([("oil_rate", "Oil rate"), ("bhp", "BHP"), ("rate_bhp", "Rate + BHP")], "oil_rate")
        self.rate = dspin(0.0, 1e7, 500.0, 2, 25.0)
        self.bhp = dspin(0.0, 30000, 1000.0, 1, 50.0)
        self.inject_phase = SegmentedControl([("water", "Water"), ("gas", "Gas")], "water")
        self.rw = dspin(0.01, 5.0, 0.25, 4, 0.05)
        self.skin = dspin(-5.0, 20.0, 0.0, 3, 0.5)
        form.add(FormRow("Name", self.name, ""))
        cell_row = QHBoxLayout()
        cell_row.setSpacing(8)
        cell_row.addWidget(self.i)
        cell_row.addWidget(label("i", "MonoFaint"))
        cell_row.addWidget(self.j)
        cell_row.addWidget(label("j", "MonoFaint"))
        cell_row.addStretch(1)
        form.add(FormRow("Cell", self._wrap(cell_row), "", "1-based cell index"))
        form.add(FormRow("Type", self.type, ""))
        form.add(FormRow("Control", self.control, ""))
        form.add(FormRow("Rate", self.rate, "STB/d"))
        form.add(FormRow("BHP", self.bhp, "psia"))
        form.add(FormRow("Inject", self.inject_phase, ""))
        form.add(FormRow("Radius rw", self.rw, "ft"))
        form.add(FormRow("Skin", self.skin, "-"))
        left.addWidget(form)

        summary = Panel(margins=(16, 14, 16, 14), spacing=6)
        summary.body.addWidget(label("COMPLETION SUMMARY", "PageKicker"))
        self.s_cell = self._row(summary, "Block index", "-")
        self.s_wi = self._row(summary, "Peaceman WI", "-")
        self.s_q = self._row(summary, "Current rate", "-")
        self.s_note = label("", "Faint", wrap=True)
        summary.add(self.s_note)
        left.addWidget(summary)
        left.addStretch(1)
        form_scroll = QScrollArea()
        form_scroll.setWidgetResizable(True)
        form_scroll.setFrameShape(QFrame.Shape.NoFrame)
        form_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        form_scroll.setWidget(left_wrap)
        form_scroll.setMinimumWidth(380)
        form_scroll.setMaximumWidth(440)
        row.addWidget(form_scroll, 0)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(8)
        self.viewer = GridViewer3D()
        self.viewer.set_placement_mode(True)
        self.viewer.show_grid_lines = True
        self.viewer.empty_message = ""
        self.viewer.cellClicked.connect(self._place_cell)
        right.addWidget(self.viewer, 1)
        right.addWidget(
            label(
                "Click any cell to move the selected completion. The well is completed in layer 1.",
                "MonoFaint",
                wrap=True,
            )
        )
        row.addLayout(right, 1)
        self.root.addLayout(row, 1)

        self.type.changed.connect(self._update_enabled)
        self.control.changed.connect(self._update_enabled)
        self.i.valueChanged.connect(self._update_summary)
        self.j.valueChanged.connect(self._update_summary)
        self.rate.valueChanged.connect(self._update_summary)
        self.bhp.valueChanged.connect(self._update_summary)
        state.projectChanged.connect(self.refresh)
        self.refresh()

    def _wrap(self, layout) -> QWidget:
        w = QWidget()
        w.setLayout(layout)
        return w

    def _row(self, panel: Panel, text: str, value: str) -> QLabel:
        lay = QHBoxLayout()
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(label(text, "MonoFaint"))
        lay.addStretch(1)
        v = label(value, "Value")
        lay.addWidget(v)
        panel.body.addLayout(lay)
        return v

    def _current_index(self) -> int:
        return max(0, self.list.currentRow())

    def _update_enabled(self) -> None:
        is_inj = self.type.value() == "injection"
        self.inject_phase.setEnabled(is_inj)
        self.control.setEnabled(not is_inj)
        self.rate.setEnabled(True)
        self.bhp.setEnabled((not is_inj) and self.control.value() in ("bhp", "rate_bhp"))

    def _update_summary(self) -> None:
        p = self.state.project
        g = p.grid
        i, j = self.i.value() - 1, self.j.value() - 1
        cell = j * g.nx + i + 1
        re = 0.14 * math.sqrt(g.dx ** 2 + g.dy ** 2)
        wi = 0.0
        if re > max(self.rw.value(), 1e-6):
            wi = (
                TRANSMISSIBILITY_FACTOR * 2.0 * math.pi * math.sqrt(max(1e-9, g.kx * g.ky)) * g.dz
                / (math.log(re / max(self.rw.value(), 1e-6)) + self.skin.value())
            )
        self.s_cell.setText(f"{cell:,}")
        self.s_wi.setText(f"{fmt_num(wi, 2)} rcf cp/d/psi")
        if self.type.value() == "injection":
            self.s_q.setText(f"-{self.rate.value():,.0f} {'scf/d' if self.inject_phase.value() == 'gas' else 'STB/d'}")
            self.s_note.setText("Injection adds mass to the completed cell.")
        else:
            self.s_q.setText(f"{self.rate.value():,.0f} STB/d target oil")
            self.s_note.setText("Phase split uses the mobility ratio at the well cell.")

    def _place_cell(self, cell: int) -> None:
        g = self.state.project.grid
        i = cell % g.nx
        j = (cell // g.nx) % g.ny
        self.i.setValue(i + 1)
        self.j.setValue(j + 1)
        self._update_summary()
        self.viewer.set_selected_cell(cell)

    def _load_selected(self, index: int) -> None:
        p = self.state.project
        if index < 0 or index >= len(p.wells):
            return
        w = p.wells[index]
        self.name.setText(w.name)
        self.i.blockSignals(True); self.i.setValue(w.i + 1); self.i.blockSignals(False)
        self.j.blockSignals(True); self.j.setValue(w.j + 1); self.j.blockSignals(False)
        self.type.set_value(w.type)
        self.control.set_value(w.control if w.control in ("oil_rate", "bhp", "rate_bhp") else "oil_rate")
        self.rate.setValue(w.rate)
        self.bhp.setValue(w.bhp)
        self.inject_phase.set_value(w.inject_phase)
        self.rw.setValue(w.rw)
        self.skin.setValue(w.skin)
        self.viewer.set_selected_cell(w.j * p.grid.nx + w.i)
        self._update_enabled()
        self._update_summary()

    def _add(self) -> None:
        p = self.state.project
        cx, cy = p.center_cell()
        w = WellSpec(name=f"WELL-{len(p.wells) + 1}", i=cx, j=cy)
        p.wells.append(w)
        self._rebuild_list()
        self.list.setCurrentRow(len(p.wells) - 1)
        self.state.notify_project_changed()
        self.state.toast("Well added. Set its cell and control, then apply.", "ok")

    def _remove(self) -> None:
        p = self.state.project
        idx = self._current_index()
        if len(p.wells) <= 1:
            self.state.toast("The model needs at least one well.", "warn")
            return
        del p.wells[idx]
        self._rebuild_list()
        self.list.setCurrentRow(min(idx, len(p.wells) - 1))
        self.state.notify_project_changed()

    def _rebuild_list(self) -> None:
        p = self.state.project
        current = self.list.currentRow()
        self.list.blockSignals(True)
        self.list.clear()
        for w in p.wells:
            cell = w.j * p.grid.nx + w.i + 1
            self.list.addItem(f"{w.name}   ·   block {cell}   ·   {w.type}")
        self.list.blockSignals(False)
        self.count_label.setText(f"{len(p.wells)} well(s)")
        if p.wells:
            self.list.setCurrentRow(min(max(0, current), len(p.wells) - 1))

    def apply(self) -> None:
        p = self.state.project
        idx = self._current_index()
        while len(p.wells) <= idx:
            p.wells.append(WellSpec())
        w = p.wells[idx]
        w.name = self.name.text().strip() or f"WELL-{idx + 1}"
        w.i = min(max(0, self.i.value() - 1), p.grid.nx - 1)
        w.j = min(max(0, self.j.value() - 1), p.grid.ny - 1)
        w.type = self.type.value()
        w.control = self.control.value()
        w.rate = self.rate.value()
        w.bhp = self.bhp.value()
        w.inject_phase = self.inject_phase.value()
        w.rw = self.rw.value()
        w.skin = self.skin.value()
        self.state.notify_project_changed()
        self._rebuild_list()
        self.state.toast(f"Well {w.name} applied at block {w.j * p.grid.nx + w.i + 1}.", "ok")

    def refresh(self) -> None:
        p = self.state.project
        self.i.setMaximum(p.grid.nx)
        self.j.setMaximum(p.grid.ny)
        self._rebuild_list()
        self.viewer.set_grid(p.grid.nx, p.grid.ny, p.grid.nz, p.wells)
        self.viewer.set_values(None, "Grid geometry", "", "mono")
        if p.wells:
            self.list.setCurrentRow(min(max(0, self.list.currentRow()), len(p.wells) - 1))
            self._load_selected(self.list.currentRow())
