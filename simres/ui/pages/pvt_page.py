"""PVT table and fluid property curves."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.io import export_pvt_csv, import_pvt_csv
from ...core.models import PVTTable
from ..theme import ACCENT, BORDER, GAS, OIL, SURFACE, TEXT, TEXT_2, TEXT_3, TEXT_4, WATER
from ..widgets import FormRow, Panel, PageHeader, dspin, hline, label
from .base import SplitPage, fmt_num


HEADERS = ["p (psia)", "Bo (rb/STB)", "Bw (rb/STB)", "Bg (rb/scf)", "muo (cp)", "muw (cp)", "mug (cp)", "Rso (scf/STB)"]


def _style_plot(plot, title: str, color: str = TEXT_2) -> None:
    plot.showGrid(x=False, y=True, alpha=0.12)
    plot.setTitle(title, color=TEXT_2, size="10pt")
    for axis in ("left", "bottom"):
        ax = plot.getAxis(axis)
        ax.setPen(pg.mkPen(BORDER))
        ax.setTextPen(pg.mkPen(TEXT_3))
        ax.setStyle(tickFont=QFont("Cascadia Mono", 7))
        ax.enableAutoSIPrefix(False)
    plot.getAxis("left").setWidth(46)
    plot.getAxis("bottom").setHeight(24)
    plot.setMenuEnabled(False)
    plot.setMouseEnabled(x=False, y=False)


class PVTPage(SplitPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        header = PageHeader(
            "Fluids",
            "PVT tables",
            "SPE-1 black oil sample. Linear interpolation between pressure points; Rsw is zero.",
        )
        b_reset = QPushButton("Reset PRD data")
        b_reset.setProperty("kind", "ghost")
        b_reset.clicked.connect(self._reset)
        header.add_action(b_reset)
        b_import = QPushButton("Import CSV")
        b_import.clicked.connect(self._import)
        header.add_action(b_import)
        b_export = QPushButton("Export CSV")
        b_export.clicked.connect(self._export)
        header.add_action(b_export)
        b_apply = QPushButton("Apply table")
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
        table_panel = Panel(margins=(14, 13, 14, 14), spacing=9)
        table_panel.body.addWidget(label("BLACK-OIL TABLE", "PageKicker"))
        self.table = QTableWidget()
        self.table.setColumnCount(len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.verticalHeader().setVisible(True)
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setMinimumHeight(300)
        table_panel.add(self.table)
        tools = QHBoxLayout()
        b_add = QPushButton("Add row")
        b_add.setProperty("kind", "ghost")
        b_add.clicked.connect(self._add_row)
        b_remove = QPushButton("Remove row")
        b_remove.setProperty("kind", "ghost")
        b_remove.clicked.connect(self._remove_row)
        tools.addWidget(b_add)
        tools.addWidget(b_remove)
        tools.addStretch(1)
        self.table_note = label("", "Faint")
        tools.addWidget(self.table_note)
        table_panel.body.addLayout(tools)
        left.addWidget(table_panel)

        water = Panel(margins=(14, 13, 14, 14), spacing=9)
        water.body.addWidget(label("WATER MODEL", "PageKicker"))
        w = state.project.water
        self.bw_ref = dspin(0.5, 2.0, w.bw_ref, 4, 0.01)
        self.cw = dspin(0.0, 1e-3, w.cw, 9, 1e-6)
        self.pw_ref = dspin(0.0, 30000, w.p_ref, 1, 50.0)
        self.mu_w = dspin(0.01, 10.0, w.mu_w, 4, 0.01)
        def field_cell(text: str, widget: QWidget, unit: str) -> QWidget:
            box = QWidget()
            lay = QVBoxLayout(box)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(3)
            lay.addWidget(label(text, "MonoFaint"))
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(6)
            row.addWidget(widget, 1)
            row.addWidget(label(unit, "Unit"))
            lay.addLayout(row)
            return box

        row1 = QHBoxLayout()
        row1.setContentsMargins(0, 0, 0, 0)
        row1.setSpacing(16)
        row1.addWidget(field_cell("Bw ref", self.bw_ref, "rb/STB"), 1, Qt.AlignmentFlag.AlignTop)
        row1.addWidget(field_cell("p ref", self.pw_ref, "psia"), 1, Qt.AlignmentFlag.AlignTop)
        row2 = QHBoxLayout()
        row2.setContentsMargins(0, 0, 0, 0)
        row2.setSpacing(16)
        row2.addWidget(field_cell("cw", self.cw, "1/psi"), 1, Qt.AlignmentFlag.AlignTop)
        row2.addWidget(field_cell("mu water", self.mu_w, "cp"), 1, Qt.AlignmentFlag.AlignTop)
        water.body.addLayout(row1)
        water.body.addLayout(row2)
        water.add(label("Bw = Bw_ref / (1 + cw (p - p_ref)). Water viscosity is constant; Rsw = 0.", "Faint", wrap=True))
        left.addWidget(water)
        left.addStretch(1)
        row.addLayout(left, 3)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(10)
        plot_panel = Panel(margins=(12, 12, 12, 12), spacing=8)
        plot_panel.body.addWidget(label("CURVES", "PageKicker"))
        pg.setConfigOptions(antialias=True, background=SURFACE, foreground=TEXT_2)
        self.plots = pg.GraphicsLayoutWidget()
        self.plots.setBackground(SURFACE)
        self.plots.setMinimumHeight(420)
        self.p_bo = self.plots.addPlot(row=0, col=0)
        self.p_bg = self.plots.addPlot(row=0, col=1)
        self.p_mu = self.plots.addPlot(row=1, col=0)
        self.p_rs = self.plots.addPlot(row=1, col=1)
        _style_plot(self.p_bo, "Bo  rb/STB")
        _style_plot(self.p_bg, "Bg  rb/scf")
        _style_plot(self.p_mu, "Viscosity  cp")
        _style_plot(self.p_rs, "Rso  scf/STB")
        self.p_mu.setLabel("bottom", "p (psia)", color=TEXT_3)
        self.p_rs.setLabel("bottom", "p (psia)", color=TEXT_3)
        self.p_bg.setLogMode(y=True)
        self.p_mu.setLogMode(y=True)
        plot_panel.add(self.plots, 1)
        right.addWidget(plot_panel, 1)
        self.source_note = label(
            "Source: SPE-1 (Odeh, 1981), 9 points from 14.7 to 5014.7 psia. "
            "The group PRD uses this table with saturated-oil assumptions.",
            "Faint",
            wrap=True,
        )
        right.addWidget(self.source_note)
        row.addLayout(right, 2)
        self.root.addLayout(row, 1)

        self.table.itemChanged.connect(self._on_item_changed)
        state.projectChanged.connect(self.refresh)
        self.refresh()

    # -- table helpers --------------------------------------------------

    def _fill_table(self, pvt: PVTTable, water) -> None:
        t = pvt.truncated()
        self.table.blockSignals(True)
        self.table.setRowCount(len(t.pressure))
        for r in range(len(t.pressure)):
            p = t.pressure[r]
            bw = water.bw(p)
            vals = [p, t.bo[r], bw, t.bg[r], t.mu_o[r], t.mu_w[r], t.mu_g[r], t.rso[r]]
            for c, v in enumerate(vals):
                item = QTableWidgetItem(f"{v:.8g}" if c != 2 else f"{bw:.6g}")
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if c == 2:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    item.setForeground(QColor(TEXT_4))
                self.table.setItem(r, c, item)
        self.table.blockSignals(False)
        self.table_note.setText(f"{len(t.pressure)} points")

    def _collect(self) -> PVTTable:
        rows = self.table.rowCount()
        values = [[0.0] * rows for _ in range(8)]
        for r in range(rows):
            for c in range(8):
                item = self.table.item(r, c)
                text = "" if item is None else item.text().strip()
                if c == 2:
                    continue
                try:
                    values[c][r] = float(text)
                except ValueError:
                    raise ValueError(f"Nilai tidak valid pada baris {r + 1}, kolom {HEADERS[c]}.")
        return PVTTable(
            pressure=values[0], bo=values[1], bg=values[3],
            mu_o=values[4], mu_w=values[5], mu_g=values[6], rso=values[7],
        )

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() == 2:
            return
        try:
            pvt = self._collect()
            self._update_plots(pvt)
        except Exception:
            pass

    def _add_row(self) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        if r > 0:
            for c in range(8):
                src = self.table.item(r - 1, c)
                if src is not None:
                    self.table.setItem(r, c, QTableWidgetItem(src.text()))
        self.table_note.setText(f"{self.table.rowCount()} points")

    def _remove_row(self) -> None:
        r = self.table.currentRow()
        if r >= 0 and self.table.rowCount() > 2:
            self.table.removeRow(r)
        self.table_note.setText(f"{self.table.rowCount()} points")

    def _reset(self) -> None:
        self._fill_table(PVTTable(), self.state.project.water)
        self._on_item_changed(self.table.item(0, 0) or QTableWidgetItem())

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import PVT CSV", "", "CSV (*.csv);;All files (*)")
        if not path:
            return
        try:
            table = import_pvt_csv(path)
            self._fill_table(table, self.state.project.water)
            self._on_item_changed(self.table.item(0, 0) or QTableWidgetItem())
            self.state.toast("PVT table imported. Click Apply table to commit.", "ok")
        except Exception as exc:
            self.state.toast(f"Import failed: {exc}", "bad")

    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export PVT CSV", "pvt_spe1.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            export_pvt_csv(self._collect(), path)
            self.state.toast(f"PVT exported to {Path(path).name}.", "ok")
        except Exception as exc:
            self.state.toast(f"Export failed: {exc}", "bad")

    def apply(self) -> None:
        try:
            pvt = self._collect()
        except ValueError as exc:
            self.state.toast(str(exc), "bad")
            return
        if len(pvt.pressure) < 2:
            self.state.toast("PVT needs at least two pressure points.", "bad")
            return
        if any(pvt.pressure[i] >= pvt.pressure[i + 1] for i in range(len(pvt.pressure) - 1)):
            self.state.toast("PVT pressure must be strictly increasing.", "bad")
            return
        self.state.project.pvt = pvt
        w = self.state.project.water
        w.bw_ref = self.bw_ref.value()
        w.cw = self.cw.value()
        w.p_ref = self.pw_ref.value()
        w.mu_w = self.mu_w.value()
        self.state.notify_project_changed()
        self.state.toast("PVT table and water model applied.", "ok")

    def _update_plots(self, pvt: PVTTable) -> None:
        t = pvt.truncated()
        p = np.asarray(t.pressure)
        self.p_bo.clear()
        self.p_bg.clear()
        self.p_mu.clear()
        self.p_mu.addLegend(offset=(-8, 8), labelTextColor=TEXT_2, brush=None, pen=None)
        self.p_rs.clear()
        if len(p) < 2:
            return
        self.p_bo.plot(p, np.asarray(t.bo), pen=pg.mkPen(OIL, width=1.8))
        self.p_bg.plot(p, np.maximum(1e-12, np.asarray(t.bg)), pen=pg.mkPen(GAS, width=1.8))
        self.p_mu.plot(p, np.maximum(1e-12, np.asarray(t.mu_o)), pen=pg.mkPen(OIL, width=1.8), name="mu oil")
        self.p_mu.plot(p, np.maximum(1e-12, np.asarray(t.mu_w)), pen=pg.mkPen(WATER, width=1.8), name="mu water")
        self.p_mu.plot(p, np.maximum(1e-12, np.asarray(t.mu_g)), pen=pg.mkPen(GAS, width=1.8), name="mu gas")
        self.p_rs.plot(p, np.asarray(t.rso), pen=pg.mkPen(ACCENT, width=1.8))
        for plot in (self.p_bo, self.p_bg, self.p_mu, self.p_rs):
            plot.setXRange(float(p[0]), float(p[-1]), padding=0.02)

    def refresh(self) -> None:
        p = self.state.project
        w = p.water
        for field, value in ((self.bw_ref, w.bw_ref), (self.cw, w.cw), (self.pw_ref, w.p_ref), (self.mu_w, w.mu_w)):
            field.blockSignals(True)
            field.setValue(value)
            field.blockSignals(False)
        self._fill_table(p.pvt, w)
        try:
            self._update_plots(p.pvt)
        except Exception:
            pass
