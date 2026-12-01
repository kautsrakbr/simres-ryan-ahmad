"""Initial condition page."""

from __future__ import annotations

import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ...core.engine import build_context, initial_state, inventory
from ..theme import DANGER, OIL, TEXT_2, TEXT_3, WARN
from ..viewer3d import GridViewer3D
from ..widgets import (
    FormRow,
    Panel,
    PageHeader,
    PhaseBar,
    Pill,
    StatBlock,
    dspin,
    hline,
    label,
)
from .base import SplitPage, fmt_num


class InitialPage(SplitPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        header = PageHeader(
            "Model",
            "Initial state",
            "Uniform pressure and saturations at day zero. Gravity and capillary pressure are not used.",
        )
        b_apply = QPushButton("Apply state")
        b_apply.setProperty("kind", "primary")
        b_apply.clicked.connect(self.apply)
        header.add_action(b_apply)
        self.root.addWidget(header)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)

        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(12)
        init = state.project.initial
        self.p0 = dspin(14.7, 30000, init.p0, 1, 25.0)
        self.sw = dspin(0.0, 1.0, init.sw0, 4, 0.01)
        self.sg = dspin(0.0, 1.0, init.sg0, 4, 0.01)

        form = Panel(margins=(16, 15, 16, 16), spacing=10)
        form.body.addWidget(label("PRIMARY VARIABLES", "PageKicker"))
        form.add(FormRow("Pressure p0", self.p0, "psia"))
        form.add(FormRow("Water Sw", self.sw, "fraction"))
        form.add(FormRow("Gas Sg", self.sg, "fraction"))
        form.add(hline())
        self.so_readout = label("", "BigValue")
        so_row = QHBoxLayout()
        so_row.addWidget(label("Oil So = 1 - Sw - Sg", "MonoFaint"))
        so_row.addStretch(1)
        so_row.addWidget(self.so_readout)
        form.body.addLayout(so_row)
        self.phase = PhaseBar()
        form.add(self.phase)
        self.warning = label("", "Faint", wrap=True)
        form.add(self.warning)
        left.addWidget(form)

        inv = Panel(margins=(16, 15, 16, 16), spacing=9)
        inv.body.addWidget(label("INITIAL IN PLACE", "PageKicker"))
        stats = QHBoxLayout()
        self.ooip = StatBlock("Oil", "-", "STB")
        self.wip = StatBlock("Water", "-", "STB")
        self.gip = StatBlock("Gas", "-", "SCF")
        for i, s in enumerate((self.ooip, self.wip, self.gip)):
            stats.addWidget(s)
            if i < 2:
                stats.addWidget(self._sep())
        inv.body.addLayout(stats)
        self.inv_note = label("", "Faint", wrap=True)
        inv.add(self.inv_note)
        left.addWidget(inv)
        left.addStretch(1)
        row.addLayout(left, 0)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(8)
        self.viewer = GridViewer3D()
        self.viewer.show_grid_lines = True
        self.viewer.empty_message = ""
        right.addWidget(self.viewer, 1)
        self.note = label(
            "The initial state is uniform in every cell. The 3D view is coloured by oil saturation.",
            "MonoFaint",
            wrap=True,
        )
        right.addWidget(self.note)
        row.addLayout(right, 1)
        self.root.addLayout(row, 1)

        for w in (self.p0, self.sw, self.sg):
            w.valueChanged.connect(self._update_preview)
        state.projectChanged.connect(self.refresh)
        self.refresh()

    def _sep(self) -> QFrame:
        f = QFrame()
        f.setObjectName("VLine")
        f.setFixedWidth(1)
        return f

    def _values(self) -> tuple[float, float, float]:
        sw = self.sw.value()
        sg = self.sg.value()
        if sw + sg > 1.0:
            total = sw + sg
            sw /= total
            sg /= total
        return self.p0.value(), sw, sg

    def _update_preview(self) -> None:
        p0, sw, sg = self._values()
        so = max(0.0, 1.0 - sw - sg)
        self.so_readout.setText(f"{so:.3f}")
        self.phase.set_values(sw, so, sg)
        text = []
        corey = self.state.project.corey
        if sw < corey.swc:
            text.append(f"Sw below Swc ({corey.swc:g}); water is immobile.")
        if sg < corey.sgc:
            text.append(f"Sg below Sgc ({corey.sgc:g}); free gas is immobile.")
        pvt = self.state.project.pvt
        if p0 < pvt.pressure[0] or p0 > pvt.pressure[-1]:
            text.append("p0 is outside the PVT pressure range.")
        self.warning.setText("  ".join(text) if text else "State is admissible.")
        self.warning.setStyleSheet(f"color: {WARN if text else TEXT_3};")

        # Cheap preview: a uniform field, no need to rebuild the context.
        g = self.state.project.grid
        self.viewer.set_grid(g.nx, g.ny, g.nz, self.state.project.wells)
        if so > 0:
            vals = np.full(g.n_cells, so)
            self.viewer.set_values(vals, "Oil saturation", "", "oil", 0.0, 1.0)
        else:
            self.viewer.set_values(None, "No oil", "", "mono")

    def apply(self) -> None:
        p = self.state.project
        p.initial.p0 = self.p0.value()
        p.initial.sw0 = self.sw.value()
        p.initial.sg0 = self.sg.value()
        if p.initial.sw0 + p.initial.sg0 > 1.0:
            total = p.initial.sw0 + p.initial.sg0
            p.initial.sw0 /= total
            p.initial.sg0 /= total
        self.state.notify_project_changed()
        self.state.toast("Initial state updated.", "ok")

    def refresh(self) -> None:
        init = self.state.project.initial
        for w, v in ((self.p0, init.p0), (self.sw, init.sw0), (self.sg, init.sg0)):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self._update_preview()
        try:
            ctx = build_context(self.state.project)
            state = initial_state(ctx)
            inv = inventory(ctx, *state)
            self.ooip.set(fmt_num(inv["oil"]), "stock tank barrels")
            self.wip.set(fmt_num(inv["water"]), "stock tank barrels")
            self.gip.set(fmt_num(inv["gas"]), "standard cubic feet")
            self.inv_note.setText(
                f"Pore volume at reference pressure {fmt_num(ctx.grid.n * ctx.vb * ctx.phi)} ft3. "
                "Values are recomputed from the current PVT table."
            )
        except Exception as exc:
            self.inv_note.setText(f"Inventory unavailable: {exc}")
