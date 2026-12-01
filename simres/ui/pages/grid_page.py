"""Grid and rock geometry page."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..theme import BORDER, TEXT_2, TEXT_3
from ..viewer3d import GridViewer3D
from ..widgets import (
    FormRow,
    Panel,
    PageHeader,
    SegmentedControl,
    dspin,
    hline,
    label,
    spin,
)
from .base import SplitPage, fmt_num


class GridPage(SplitPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        header = PageHeader(
            "Model",
            "Grid and rock",
            "One layer or a stacked model. Every cell carries pressure, water saturation and gas saturation.",
        )
        b_apply = QPushButton("Apply changes")
        b_apply.setProperty("kind", "primary")
        b_apply.clicked.connect(self.apply)
        header.add_action(b_apply)
        self.root.addWidget(header)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(16)

        form_scroll = QScrollArea()
        form_scroll.setWidgetResizable(True)
        form_scroll.setFrameShape(QFrame.Shape.NoFrame)
        form_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        form_scroll.setMaximumWidth(390)
        form_wrap = QWidget()
        form_wrap.setObjectName("Page")
        form_lay = QVBoxLayout(form_wrap)
        form_lay.setContentsMargins(0, 0, 8, 0)
        form_lay.setSpacing(12)

        preset_panel = Panel(margins=(14, 13, 14, 13), spacing=9)
        preset_panel.body.addWidget(label("GRID PRESETS", "PageKicker"))
        self.presets = SegmentedControl([("5", "5 x 5"), ("25", "25 x 25"), ("50", "50 x 50")], "50")
        self.presets.changed.connect(self._preset)
        preset_panel.add(self.presets)
        form_lay.addWidget(preset_panel)

        g = state.project.grid
        self.nx = spin(1, 200, g.nx)
        self.ny = spin(1, 200, g.ny)
        self.nz = spin(1, 20, g.nz)
        self.dx = dspin(0.1, 10000, g.dx, 2, 10.0)
        self.dy = dspin(0.1, 10000, g.dy, 2, 10.0)
        self.dz = dspin(0.1, 10000, g.dz, 2, 5.0)
        self.phi = dspin(0.01, 0.99, g.phi, 4, 0.01)
        self.kx = dspin(0.001, 100000, g.kx, 3, 10.0)
        self.ky = dspin(0.001, 100000, g.ky, 3, 10.0)
        self.kz = dspin(0.001, 100000, g.kz, 3, 10.0)
        self.cf = dspin(0.0, 1e-2, g.cf, 9, 1e-6)
        self.pref = dspin(0.0, 30000, g.pref, 2, 50.0)

        dims = Panel(margins=(14, 13, 14, 14), spacing=9)
        dims.body.addWidget(label("DIMENSIONS", "PageKicker"))
        dims.add(FormRow("Cells i", self.nx, ""))
        dims.add(FormRow("Cells j", self.ny, ""))
        dims.add(FormRow("Layers", self.nz, ""))
        dims.add(hline())
        dims.add(FormRow("Cell dx", self.dx, "ft"))
        dims.add(FormRow("Cell dy", self.dy, "ft"))
        dims.add(FormRow("Thickness", self.dz, "ft"))
        form_lay.addWidget(dims)

        rock = Panel(margins=(14, 13, 14, 14), spacing=9)
        rock.body.addWidget(label("ROCK", "PageKicker"))
        rock.add(FormRow("Porosity", self.phi, "-"))
        rock.add(FormRow("Permeability x", self.kx, "md"))
        rock.add(FormRow("Permeability y", self.ky, "md"))
        rock.add(FormRow("Permeability z", self.kz, "md"))
        rock.add(FormRow("Compressibility", self.cf, "1/psi"))
        rock.add(FormRow("Reference p", self.pref, "psia"))
        form_lay.addWidget(rock)

        summary = Panel(margins=(14, 13, 14, 14), spacing=6)
        summary.body.addWidget(label("DERIVED", "PageKicker"))
        self.s_cells = self._summary_row(summary, "Cells", "-")
        self.s_unknowns = self._summary_row(summary, "Unknowns", "-")
        self.s_size = self._summary_row(summary, "Footprint", "-")
        self.s_bulk = self._summary_row(summary, "Bulk volume", "-")
        self.s_pv = self._summary_row(summary, "Pore volume", "-")
        self.s_conn = self._summary_row(summary, "Connections", "-")
        self.s_center = self._summary_row(summary, "Center block", "-")
        form_lay.insertWidget(1, summary)
        form_lay.addStretch(1)
        form_scroll.setWidget(form_wrap)
        row.addWidget(form_scroll)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(8)
        self.viewer = GridViewer3D()
        self.viewer.set_placement_mode(False)
        self.viewer.show_grid_lines = True
        self.viewer.empty_message = ""
        right.addWidget(self.viewer, 1)
        self.note = label("", "MonoFaint", wrap=True)
        right.addWidget(self.note)
        row.addLayout(right, 1)
        self.root.addLayout(row, 1)

        for w in (self.nx, self.ny, self.nz, self.dx, self.dy, self.dz, self.phi, self.kx, self.ky, self.kz, self.cf, self.pref):
            w.valueChanged.connect(self._update_summary)

        state.projectChanged.connect(self.refresh)
        self.refresh()

    def _summary_row(self, panel: Panel, text: str, value: str) -> QLabel:
        lay = QHBoxLayout()
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(label(text, "MonoFaint"))
        lay.addStretch(1)
        v = label(value, "Value")
        lay.addWidget(v)
        panel.body.addLayout(lay)
        return v

    def _preset(self, key: str) -> None:
        n = int(key)
        self.nx.setValue(n)
        self.ny.setValue(n)
        self.nz.setValue(1)
        if n == 5:
            self.dx.setValue(500.0)
            self.dy.setValue(500.0)
        elif n == 25:
            self.dx.setValue(100.0)
            self.dy.setValue(100.0)
        else:
            self.dx.setValue(50.0)
            self.dy.setValue(50.0)
        self.apply()

    def _dims(self) -> tuple[int, int, int]:
        return self.nx.value(), self.ny.value(), self.nz.value()

    def _update_summary(self) -> None:
        nx, ny, nz = self._dims()
        dx, dy, dz = self.dx.value(), self.dy.value(), self.dz.value()
        cells = nx * ny * nz
        conn = ny * max(0, nx - 1) + nx * max(0, ny - 1) + max(0, nz - 1) * nx * ny * 2
        center = (nz // 2) * nx * ny + ((ny - 1) // 2) * nx + ((nx - 1) // 2) + 1
        self.s_cells.setText(f"{cells:,}")
        self.s_unknowns.setText(f"{3 * cells:,}")
        self.s_size.setText(f"{nx * dx:,.0f} x {ny * dy:,.0f} ft")
        self.s_bulk.setText(f"{fmt_num(nx * ny * nz * dx * dy * dz)} ft3")
        self.s_pv.setText(f"{fmt_num(nx * ny * nz * dx * dy * dz * self.phi.value())} ft3")
        self.s_conn.setText(f"{conn:,}")
        self.s_center.setText(f"{center:,}")

    def apply(self) -> None:
        p = self.state.project
        old_cx, old_cy = p.center_cell()
        old_nx, old_ny = p.grid.nx, p.grid.ny
        centered = [abs(w.i - old_cx) <= 0 and abs(w.j - old_cy) <= 0 for w in p.wells]
        p.grid.nx = self.nx.value()
        p.grid.ny = self.ny.value()
        p.grid.nz = self.nz.value()
        p.grid.dx = self.dx.value()
        p.grid.dy = self.dy.value()
        p.grid.dz = self.dz.value()
        p.grid.phi = self.phi.value()
        p.grid.kx = self.kx.value()
        p.grid.ky = self.ky.value()
        p.grid.kz = self.kz.value()
        p.grid.cf = self.cf.value()
        p.grid.pref = self.pref.value()
        new_cx, new_cy = p.center_cell()
        for w, was_center in zip(p.wells, centered):
            outside = not (0 <= w.i < p.grid.nx and 0 <= w.j < p.grid.ny)
            if was_center or outside:
                w.i, w.j = new_cx, new_cy
        p.ensure_wells_inside_grid()
        self.state.notify_project_changed()
        self._update_summary()
        self.state.toast(f"Grid updated to {p.grid.nx} x {p.grid.ny} x {p.grid.nz}.", "ok")

    def refresh(self) -> None:
        g = self.state.project.grid
        for w, v in (
            (self.nx, g.nx), (self.ny, g.ny), (self.nz, g.nz),
            (self.dx, g.dx), (self.dy, g.dy), (self.dz, g.dz),
            (self.phi, g.phi), (self.kx, g.kx), (self.ky, g.ky), (self.kz, g.kz),
            (self.cf, g.cf), (self.pref, g.pref),
        ):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self.viewer.set_grid(g.nx, g.ny, g.nz, self.state.project.wells)
        self.viewer.set_values(None, "Grid geometry", "", "mono")
        if g.nx == g.ny and g.nx in (5, 25, 50):
            self.presets.set_value(str(g.nx))
        else:
            self.presets.clear_value()
        self.note.setText(
            "Block index m = i + (j - 1)Nx + (k - 1)NxNy. "
            "No-flow boundaries are created by omitting neighbours outside the grid. "
            "The Jacobian pattern follows the same five-point stencil."
        )
        self._update_summary()
