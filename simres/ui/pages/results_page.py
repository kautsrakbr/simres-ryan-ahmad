"""Results page: 3D / 2D field viewer, timestep animation and cell inspector."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ...core.io import export_snapshot_csv
from ..theme import ACCENT, BORDER, GAS, OIL, TEXT_2, TEXT_3, TEXT_4, WATER
from ..viewer3d import GridViewer3D, fmt
from ..widgets import (
    EmptyState,
    Panel,
    PageHeader,
    Pill,
    SegmentedControl,
    StatBlock,
    hline,
    label,
)
from .base import SplitPage, fmt_num


PROPERTIES = [
    ("pressure", "Pressure", "psia", "pressure"),
    ("so", "Oil saturation", "fraction", "oil"),
    ("sw", "Water saturation", "fraction", "water"),
    ("sg", "Gas saturation", "fraction", "gas"),
    ("qo", "Oil rate", "STB/d", "oil"),
    ("qw", "Water rate", "STB/d", "water"),
    ("qg", "Gas rate", "scf/d", "gas"),
]


class ResultsPage(SplitPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        self.timer = QTimer(self)
        self.timer.setInterval(260)
        self.timer.timeout.connect(self._advance)
        self._loading = False
        self._last_result = None

        header = PageHeader(
            "Analysis",
            "Field results",
            "Orbit the model, scrub through time and inspect any cell. The viewer handles 50 x 50 without decimation.",
        )
        self.status = Pill("NO RESULT", "")
        header.add_action(self.status)
        self.b_export = QPushButton("Export snapshot")
        self.b_export.clicked.connect(self._export)
        header.add_action(self.b_export)
        self.root.addWidget(header)

        self.toolbar = Panel(margins=(14, 11, 14, 11), spacing=8)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(label("FIELD", "MonoFaint"))
        self.property_box = QComboBox()
        for key, name, unit, cmap in PROPERTIES:
            self.property_box.addItem(name, key)
        self.property_box.setMinimumWidth(138)
        self.property_box.currentIndexChanged.connect(self._update_property)
        row.addWidget(self.property_box)
        row.addWidget(label("TIME", "MonoFaint"))
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.setMinimumWidth(180)
        self.slider.valueChanged.connect(self._update_time)
        row.addWidget(self.slider, 1)
        self.time_label = label("0.000 d", "Mono")
        self.time_label.setMinimumWidth(82)
        row.addWidget(self.time_label)
        self.b_play = QPushButton("Play")
        self.b_play.setProperty("kind", "ghost")
        self.b_play.setCheckable(True)
        self.b_play.toggled.connect(self._toggle_play)
        row.addWidget(self.b_play)
        row.addWidget(label("LAYER", "MonoFaint"))
        self.layer_box = QComboBox()
        self.layer_box.setMinimumWidth(72)
        self.layer_box.currentIndexChanged.connect(self._update_layer)
        row.addWidget(self.layer_box)
        self.view_mode = SegmentedControl([("3d", "3D"), ("2d", "2D")], "3d")
        self.view_mode.changed.connect(self._set_view_mode)
        row.addWidget(self.view_mode)
        b_reset = QPushButton("Reset view")
        b_reset.setProperty("kind", "ghost")
        b_reset.clicked.connect(lambda: self.viewer.reset_view())
        row.addWidget(b_reset)
        self.toolbar.body.addLayout(row)
        self.root.addWidget(self.toolbar)

        self.body = QHBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(14)
        self.viewer = GridViewer3D()
        self.viewer.set_placement_mode(False)
        self.viewer.cellClicked.connect(self._cell_clicked)
        self.body.addWidget(self.viewer, 1)

        self.inspector = Panel(margins=(16, 14, 16, 16), spacing=9)
        self.inspector.setMinimumWidth(286)
        self.inspector.setMaximumWidth(330)
        self.inspector.body.addWidget(label("SNAPSHOT", "PageKicker"))
        self.snap_time = self._kv(self.inspector, "Time", "-")
        self.snap_dt = self._kv(self.inspector, "dt", "-")
        self.snap_newton = self._kv(self.inspector, "Newton", "-")
        self.snap_res = self._kv(self.inspector, "Residual", "-")
        self.inspector.add(hline())
        self.inspector.body.addWidget(label("SELECTED CELL", "PageKicker"))
        self.cell_id = label("cell -", "BigValue")
        self.inspector.add(self.cell_id)
        self.cell_meta = label("", "MonoFaint")
        self.inspector.add(self.cell_meta)
        self.cell_p = self._kv(self.inspector, "Pressure", "-")
        self.cell_so = self._kv(self.inspector, "So", "-")
        self.cell_sw = self._kv(self.inspector, "Sw", "-")
        self.cell_sg = self._kv(self.inspector, "Sg", "-")
        self.inspector.add(hline())
        self.inspector.body.addWidget(label("FIELD STATISTICS", "PageKicker"))
        self.field_min = self._kv(self.inspector, "Minimum", "-")
        self.field_mean = self._kv(self.inspector, "Mean", "-")
        self.field_max = self._kv(self.inspector, "Maximum", "-")
        self.inspector.add(hline())
        self.inspector.body.addWidget(label("WELLS", "PageKicker"))
        self.well_box = QVBoxLayout()
        self.well_box.setSpacing(4)
        self.inspector.body.addLayout(self.well_box)
        self.inspector.body.addStretch(1)
        self.body.addWidget(self.inspector)
        self.root.addLayout(self.body, 1)

        self.empty = EmptyState(
            "No result loaded",
            "Run the simulator to populate the field viewer, the timestep slider and the cell inspector.",
            self._make_run_button(),
            "results",
        )
        self.root.addWidget(self.empty, 1)
        self.empty.hide()

        state.resultChanged.connect(self.refresh)
        state.selectionChanged.connect(self._selection_changed)
        self.refresh()

    def _make_run_button(self) -> QPushButton:
        b = QPushButton("Open run page")
        b.setProperty("kind", "primary")
        b.clicked.connect(lambda: self.navigate.emit("run"))
        return b

    def _kv(self, panel: Panel, key: str, value: str) -> QLabel:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(label(key, "MonoFaint"))
        row.addStretch(1)
        v = label(value, "Value")
        row.addWidget(v)
        panel.body.addLayout(row)
        return v

    def _clear_wells(self) -> None:
        while self.well_box.count():
            item = self.well_box.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    # -- refresh --------------------------------------------------------

    def refresh(self) -> None:
        result = self.state.result
        has_result = result is not None and bool(result.snapshots)
        self.toolbar.setVisible(has_result)
        self.viewer.setVisible(has_result)
        self.inspector.setVisible(has_result)
        self.empty.setVisible(not has_result)
        self.b_export.setEnabled(has_result)
        if not has_result:
            self.status.setText("NO RESULT")
            self.status.set_tone("")
            return
        if self.state.result_stale:
            self.status.setText("STALE")
            self.status.set_tone("warn")
        else:
            self.status.setText(result.status.upper())
            self.status.set_tone("ok" if result.status == "completed" else ("warn" if result.status == "stopped" else "bad"))
        g = result.grid
        self.viewer.set_grid(g.nx, g.ny, g.nz, result.project.wells)
        if result is not self._last_result:
            self._last_result = result
            if result.project.wells:
                w = result.project.wells[0]
                self.state.select_cell(min(g.n - 1, w.j * g.nx + w.i))
        self.layer_box.blockSignals(True)
        self.layer_box.clear()
        for k in range(g.nz):
            self.layer_box.addItem(str(k + 1), k)
        self.layer_box.setCurrentIndex(max(0, min(g.nz - 1, self.viewer.layer)))
        self.layer_box.blockSignals(False)
        self.slider.blockSignals(True)
        self.slider.setRange(0, len(result.snapshots) - 1)
        self.slider.setValue(len(result.snapshots) - 1)
        self.slider.blockSignals(False)
        self._loading = True
        self._update_time(self.slider.value())
        self._loading = False
        self._update_wells()

    def _snapshot(self):
        result = self.state.result
        if not result or not result.snapshots:
            return None
        idx = max(0, min(self.slider.value(), len(result.snapshots) - 1))
        return result.snapshots[idx]

    def _prop_key(self) -> str:
        return self.property_box.currentData() or "pressure"

    def _values_for(self, snap) -> tuple[np.ndarray, str, str, str]:
        key = self._prop_key()
        if key == "so":
            return snap.so, "Oil saturation", "fraction", "oil"
        if key == "sw":
            return snap.sw, "Water saturation", "fraction", "water"
        if key == "sg":
            return snap.sg, "Gas saturation", "fraction", "gas"
        if key == "qo":
            return snap.q_o, "Oil rate", "STB/d", "oil"
        if key == "qw":
            return snap.q_w, "Water rate", "STB/d", "water"
        if key == "qg":
            return snap.q_g, "Gas rate", "scf/d", "gas"
        return snap.pressure, "Pressure", "psia", "pressure"

    def _update_property(self) -> None:
        self._update_time(self.slider.value())

    def _update_layer(self) -> None:
        self.viewer.set_layer(self.layer_box.currentIndex(), True)

    def _update_time(self, value: int) -> None:
        result = self.state.result
        if not result or not result.snapshots:
            return
        snap = self._snapshot()
        if snap is None:
            return
        values, name, unit, cmap = self._values_for(snap)
        self.viewer.set_values(values, name, unit, cmap)
        self.time_label.setText(f"{snap.time:.3f} d")
        self.snap_time.setText(f"{snap.time:.4g} d")
        self.snap_dt.setText(f"{snap.dt:.4g} d")
        self.snap_newton.setText(str(snap.newton_iterations))
        self.snap_res.setText(f"{snap.residual_norm:.2e}")
        lo = float(np.nanmin(values)) if values.size else 0.0
        hi = float(np.nanmax(values)) if values.size else 0.0
        mean = float(np.nanmean(values)) if values.size else 0.0
        self.field_min.setText(fmt(lo, unit))
        self.field_mean.setText(fmt(mean, unit))
        self.field_max.setText(fmt(hi, unit))
        self._update_cell(snap)
        self.viewer.update()

    def _update_cell(self, snap) -> None:
        result = self.state.result
        if not result:
            return
        g = result.grid
        cell = min(max(0, self.state.selected_cell), g.n - 1)
        self.cell_id.setText(f"block {cell + 1:,}")
        self.cell_meta.setText(f"i {int(g.i[cell]) + 1}   j {int(g.j[cell]) + 1}   k {int(g.k[cell]) + 1}   ·   {g.nx} x {g.ny} x {g.nz}")
        self.cell_p.setText(f"{snap.pressure[cell]:,.2f} psia")
        self.cell_so.setText(f"{snap.so[cell]:.4f}")
        self.cell_sw.setText(f"{snap.sw[cell]:.4f}")
        self.cell_sg.setText(f"{snap.sg[cell]:.4f}")
        self.viewer.set_selected_cell(cell)

    def _update_wells(self) -> None:
        self._clear_wells()
        result = self.state.result
        if not result or not result.snapshots:
            return
        snap = self._snapshot()
        g = result.grid
        for w in result.project.wells:
            cell = min(max(0, w.j * g.nx + w.i), g.n - 1)
            box = QWidget()
            lay = QVBoxLayout(box)
            lay.setContentsMargins(0, 2, 0, 2)
            lay.setSpacing(1)
            top = QHBoxLayout()
            top.addWidget(label(w.name, "Mono"))
            top.addStretch(1)
            top.addWidget(label(w.type[:4].upper(), "MonoFaint"))
            lay.addLayout(top)
            lay.addWidget(label(f"qo {fmt_num(snap.q_o[cell])}   qw {fmt_num(snap.q_w[cell])}   qg {fmt_num(snap.q_g[cell])}", "Faint"))
            self.well_box.addWidget(box)

    def _cell_clicked(self, cell: int) -> None:
        self.state.select_cell(cell)

    def _selection_changed(self, cell: int) -> None:
        snap = self._snapshot()
        if snap is not None:
            self._update_cell(snap)

    def _set_view_mode(self, key: str) -> None:
        self.viewer.set_top_view(key == "2d")

    def _toggle_play(self, playing: bool) -> None:
        self.b_play.setText("Pause" if playing else "Play")
        if playing:
            if self.slider.value() >= self.slider.maximum():
                self.slider.setValue(0)
            self.timer.start()
        else:
            self.timer.stop()

    def _advance(self) -> None:
        if self.slider.value() >= self.slider.maximum():
            self.timer.stop()
            self.b_play.setChecked(False)
            self.b_play.setText("Play")
            return
        self.slider.setValue(self.slider.value() + 1)

    def _export(self) -> None:
        result = self.state.result
        if not result:
            self.state.toast("No result to export.", "warn")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export snapshot CSV", "simres_snapshot.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            export_snapshot_csv(result, self.slider.value(), path)
            self.state.toast(f"Snapshot exported to {Path(path).name}.", "ok")
        except Exception as exc:
            self.state.toast(f"Export failed: {exc}", "bad")

    def on_show(self) -> None:
        self.refresh()
