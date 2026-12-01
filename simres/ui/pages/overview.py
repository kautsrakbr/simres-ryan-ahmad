"""Overview page: model state, readiness, latest run and quick paths."""

from __future__ import annotations

import numpy as np
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...core.validation import validate_project
from ..theme import ACCENT, BORDER, DANGER, GAS, OIL, SUCCESS, TEXT, TEXT_2, TEXT_3, TEXT_4, WARN, WATER
from ..viewer3d import GridViewer3D
from ..widgets import Panel, PageHeader, Pill, Sparkline, StatBlock, hline, label, vline
from .base import ScrollPage, fmt_num, fmt_sci


class ReadinessRow(QWidget):
    clicked = pyqtSignal()

    def __init__(self, title: str, detail: str, ok: bool, warn: bool = False, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(26)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(9)
        dot = QLabel("●")
        dot.setStyleSheet(f"color: {SUCCESS if ok else (WARN if warn else DANGER)}; font-size: 9px;")
        lay.addWidget(dot)
        t = label(title, "Mono")
        t.setMinimumWidth(112)
        lay.addWidget(t)
        d = label(detail, "Faint")
        lay.addWidget(d, 1)
        status = "ready" if ok else ("check" if warn else "needs input")
        pill = Pill(status, "ok" if ok else ("warn" if warn else "bad"))
        lay.addWidget(pill)

    def mousePressEvent(self, event):
        self.clicked.emit()
        super().mousePressEvent(event)


class OverviewPage(ScrollPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        header = PageHeader(
            "Workspace",
            "Reservoir overview",
            "A fully implicit black-oil model. Set the grid, check the fluid tables, then run the solver.",
        )
        self.status_pill = Pill("DRAFT", "")
        header.add_action(self.status_pill)
        b_validate = QPushButton("Validate model")
        b_validate.clicked.connect(lambda: self.navigate.emit("validation"))
        header.add_action(b_validate)
        b_run = QPushButton("Run simulation")
        b_run.setProperty("kind", "primary")
        b_run.clicked.connect(lambda: self.navigate.emit("run"))
        header.add_action(b_run)
        self.add(header)

        self.hero = QFrame()
        self.hero.setObjectName("Panel")
        hero_lay = QHBoxLayout(self.hero)
        hero_lay.setContentsMargins(22, 16, 18, 14)
        hero_lay.setSpacing(20)

        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(10)
        left.addWidget(label("CURRENT MODEL", "PageKicker"))
        self.name = label("SPE-1 Black Oil", "PageTitle")
        left.addWidget(self.name)
        self.description = label("", "Muted", wrap=True)
        self.description.setMaximumWidth(560)
        left.addWidget(self.description)

        stats = QHBoxLayout()
        stats.setContentsMargins(0, 6, 0, 8)
        stats.setSpacing(18)
        self.stat_cells = StatBlock("Cells", "0")
        self.stat_unknowns = StatBlock("Unknowns", "0")
        self.stat_connections = StatBlock("Connections", "0")
        self.stat_wells = StatBlock("Wells", "0")
        for i, w in enumerate((self.stat_cells, self.stat_unknowns, self.stat_connections, self.stat_wells)):
            stats.addWidget(w)
            if i < 3:
                stats.addWidget(vline())
        stats.addStretch(1)
        left.addLayout(stats)
        left.addWidget(hline())
        left.addWidget(label("READINESS", "PageKicker"))
        self.ready_box = QVBoxLayout()
        self.ready_box.setContentsMargins(0, 0, 0, 0)
        self.ready_box.setSpacing(0)
        left.addLayout(self.ready_box)
        left.addStretch(1)
        hero_lay.addLayout(left, 1)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(8)
        self.viewer = GridViewer3D()
        self.viewer.setMinimumHeight(300)
        self.viewer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.viewer.set_placement_mode(False)
        right.addWidget(self.viewer, 1)
        meta = QHBoxLayout()
        meta.setContentsMargins(2, 0, 2, 0)
        self.view_meta = label("", "MonoFaint")
        meta.addWidget(self.view_meta)
        meta.addStretch(1)
        b_open = QPushButton("Open grid")
        b_open.setProperty("kind", "ghost")
        b_open.clicked.connect(lambda: self.navigate.emit("grid"))
        meta.addWidget(b_open)
        right.addLayout(meta)
        hero_lay.addLayout(right, 1)
        self.add(self.hero)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.setSpacing(16)
        self.run_panel = Panel(margins=(14, 12, 14, 12), spacing=8)
        self.run_panel.body.addWidget(label("LATEST RUN", "PageKicker"))
        self.run_title = label("No run yet", "PanelTitle")
        self.run_panel.body.addWidget(self.run_title)
        self.run_spark = Sparkline(ACCENT)
        self.run_panel.body.addWidget(self.run_spark)
        run_stats = QHBoxLayout()
        self.r_stat1 = StatBlock("Oil produced", "-")
        self.r_stat2 = StatBlock("Final pressure", "-")
        self.r_stat3 = StatBlock("Balance error", "-")
        for w in (self.r_stat1, self.r_stat2, self.r_stat3):
            run_stats.addWidget(w)
        run_stats.addStretch(1)
        self.run_panel.body.addLayout(run_stats)
        self.run_note = label("Run the solver to populate the production history.", "Faint", wrap=True)
        self.run_panel.body.addWidget(self.run_note)
        bottom.addWidget(self.run_panel, 1)

        self.chain_panel = Panel()
        self.chain_panel.body.addWidget(label("MODEL CHAIN", "PageKicker"))
        chain_head = QHBoxLayout()
        chain_head.addWidget(label("Work through the model from grid to results.", "Muted"))
        chain_head.addStretch(1)
        self.chain_panel.body.addLayout(chain_head)
        self.chain_box = QVBoxLayout()
        self.chain_box.setSpacing(1)
        self.chain_panel.body.addLayout(self.chain_box)
        bottom.addWidget(self.chain_panel, 1)
        self.content.addLayout(bottom)
        self.content.addStretch(1)

        self._build_chain()
        state.projectChanged.connect(self.refresh)
        state.resultChanged.connect(self.refresh)
        self.refresh()

    def _build_chain(self) -> None:
        steps = [
            ("01", "Grid", "Dimensions and rock", "grid"),
            ("02", "Initial state", "Pressure and saturations", "initial"),
            ("03", "PVT", "Black-oil tables", "pvt"),
            ("04", "Rock-fluid", "Corey relative permeability", "rock"),
            ("05", "Wells", "Placement and control", "wells"),
            ("06", "Numerics", "Newton and time stepping", "numerics"),
            ("07", "Run", "Solve the timesteps", "run"),
            ("08", "Results", "3D maps and forecast", "results"),
        ]
        for num, title, detail, key in steps:
            row = QPushButton()
            row.setProperty("kind", "ghost")
            row.setCursor(Qt.CursorShape.PointingHandCursor)
            row.setMinimumHeight(31)
            lay = QHBoxLayout(row)
            lay.setContentsMargins(2, 2, 4, 2)
            lay.setSpacing(10)
            n = label(num, "MonoFaint")
            n.setFixedWidth(20)
            lay.addWidget(n)
            t = label(title, "Mono")
            t.setMinimumWidth(88)
            lay.addWidget(t)
            d = label(detail, "Faint")
            lay.addWidget(d, 1)
            lay.addWidget(label("→", "MonoFaint"))
            row.clicked.connect(lambda _=False, k=key: self.navigate.emit(k))
            self.chain_box.addWidget(row)

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def refresh(self) -> None:
        p = self.state.project
        g = p.grid
        self.name.setText(p.name)
        self.description.setText(p.description or "No description.")
        self.stat_cells.set(f"{g.n_cells:,}")
        self.stat_unknowns.set(f"{g.n_unknowns:,}")
        self.stat_connections.set(f"{self._connections():,}")
        self.stat_wells.set(str(len(p.wells)))
        self.view_meta.setText(f"{g.nx} x {g.ny} x {g.nz}   ·   {g.dx:g} x {g.dy:g} x {g.dz:g} ft   ·   {g.phi:g} porosity")

        checks = validate_project(p)
        self._clear_layout(self.ready_box)
        mapping = {
            "Grid dimensions": "grid",
            "Cell size": "grid",
            "Rock properties": "grid",
            "Initial saturations": "initial",
            "Initial pressure inside PVT range": "initial",
            "PVT pressure axis": "pvt",
            "PVT values positive": "pvt",
            "Corey parameters": "rock",
            "Well locations": "wells",
            "Time stepping": "numerics",
        }
        seen = set()
        for c in checks:
            title = c.title
            if title in seen:
                continue
            seen.add(title)
            if title not in mapping:
                continue
            row = ReadinessRow(title, c.detail, c.ok, c.severity == "warning")
            row.clicked.connect(lambda k=mapping[title]: self.navigate.emit(k))
            self.ready_box.addWidget(row)

        result = self.state.result
        if result and result.history:
            self.status_pill.setText("SOLVED")
            self.status_pill.set_tone("ok")
            self.run_title.setText(result.project.name)
            self.run_spark.set_values([h.cum_o for h in result.history])
            last = result.history[-1]
            self.r_stat1.set(f"{fmt_num(last.cum_o)} STB")
            self.r_stat2.set(f"{last.avg_p:,.0f} psia")
            self.r_stat3.set(fmt_sci(result.material_balance_error))
            self.run_note.setText(
                f"{len(result.history)} steps, {last.time:g} days, {result.converged_steps} accepted, {result.retried_steps} retries."
            )
        else:
            self.status_pill.setText("DRAFT")
            self.status_pill.set_tone("")
            self.run_title.setText("No run yet")
            self.run_spark.set_values([])
            self.r_stat1.set("-")
            self.r_stat2.set("-")
            self.r_stat3.set("-")
            self.run_note.setText("Run the solver to populate the production history.")

        self.viewer.set_grid(g.nx, g.ny, g.nz, p.wells)
        if result and result.final is not None:
            self.viewer.set_values(result.final.pressure, "Pressure", "psia", "pressure")
        else:
            vals = np.full(g.n_cells, float(p.initial.so0))
            self.viewer.set_values(vals, "Initial oil saturation", "fraction", "oil", 0.0, 1.0)

    def _connections(self) -> int:
        g = self.state.project.grid
        return g.ny * max(0, g.nx - 1) + g.nx * max(0, g.ny - 1) + (g.nz - 1) * g.nx * g.ny * 2
