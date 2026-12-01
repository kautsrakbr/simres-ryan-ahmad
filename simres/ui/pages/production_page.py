"""Production forecast and pressure history."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFileDialog, QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ...core.io import export_history_csv
from ..plotting import legend, style_plot
from ..theme import ACCENT, ACCENT_2, BORDER, GAS, OIL, TEXT_2, TEXT_3, WATER
from ..widgets import EmptyState, Panel, PageHeader, Pill, StatBlock, label
from .base import SplitPage, fmt_num, fmt_sci


class ProductionPage(SplitPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        header = PageHeader(
            "Analysis",
            "Production",
            "Rates, cumulative volumes and pressure from the accepted timesteps.",
        )
        self.status = Pill("NO RESULT", "")
        header.add_action(self.status)
        b_export = QPushButton("Export history CSV")
        b_export.clicked.connect(self._export)
        header.add_action(b_export)
        self.root.addWidget(header)

        self.stats_panel = Panel(margins=(16, 13, 16, 13), spacing=8)
        row = QHBoxLayout()
        row.setSpacing(20)
        self.st_oil = StatBlock("Cumulative oil", "-", "STB")
        self.st_water = StatBlock("Cumulative water", "-", "STB")
        self.st_gas = StatBlock("Cumulative gas", "-", "SCF")
        self.st_p = StatBlock("Final pressure", "-", "psia")
        self.st_mb = StatBlock("Balance error", "-")
        for w in (self.st_oil, self.st_water, self.st_gas, self.st_p, self.st_mb):
            row.addWidget(w)
        row.addStretch(1)
        self.stats_panel.body.addLayout(row)
        self.root.addWidget(self.stats_panel)

        self.grid_host = QWidget()
        grid = QGridLayout(self.grid_host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(14)
        self.p_rates = self._plot("OIL AND WATER RATE", "STB/day", "time (day)")
        self.p_gas = self._plot("GAS RATE", "scf/day", "time (day)")
        self.p_cum = self._plot("CUMULATIVE PRODUCTION", "volume", "time (day)")
        self.p_press = self._plot("PRESSURE", "psia", "time (day)")
        grid.addWidget(self.p_rates[0], 0, 0)
        grid.addWidget(self.p_gas[0], 0, 1)
        grid.addWidget(self.p_cum[0], 1, 0)
        grid.addWidget(self.p_press[0], 1, 1)
        self.root.addWidget(self.grid_host, 1)

        self.empty = EmptyState(
            "No production history",
            "Run the simulator to generate rates, cumulative volumes and pressure.",
            self._make_run_button(),
            "production",
        )
        self.root.addWidget(self.empty, 1)
        self.empty.hide()

        state.resultChanged.connect(self.refresh)
        self.refresh()

    def _plot(self, title: str, ylabel: str, xlabel: str):
        panel = Panel(margins=(12, 12, 12, 10), spacing=6)
        panel.body.addWidget(label(title, "PageKicker"))
        plot = pg.PlotWidget()
        style_plot(plot, xlabel=xlabel, ylabel=ylabel)
        plot.setMinimumHeight(220)
        panel.add(plot, 1)
        return panel, plot

    def _make_run_button(self) -> QPushButton:
        b = QPushButton("Open run page")
        b.setProperty("kind", "primary")
        b.clicked.connect(lambda: self.navigate.emit("run"))
        return b

    def _export(self) -> None:
        result = self.state.result
        if not result or not result.history:
            self.state.toast("No history to export.", "warn")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export history CSV", "simres_history.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            export_history_csv(result, path)
            self.state.toast(f"History exported to {Path(path).name}.", "ok")
        except Exception as exc:
            self.state.toast(f"Export failed: {exc}", "bad")

    def refresh(self) -> None:
        result = self.state.result
        ok = bool(result and result.history)
        self.stats_panel.setVisible(ok)
        self.grid_host.setVisible(ok)
        self.empty.setVisible(not ok)
        if not ok:
            self.status.setText("NO RESULT")
            self.status.set_tone("")
            return
        self.status.setText(result.status.upper())
        self.status.set_tone("ok" if result.status == "completed" else "warn")
        h = result.history
        t = np.array([r.time for r in h])
        qo = np.array([r.q_o for r in h])
        qw = np.array([r.q_w for r in h])
        qg = np.array([r.q_g for r in h])
        co = np.array([r.cum_o for r in h])
        cw = np.array([r.cum_w for r in h])
        avg = np.array([r.avg_p for r in h])
        pmin = np.array([r.min_p for r in h])
        pmax = np.array([r.max_p for r in h])

        self.st_oil.set(fmt_num(co[-1]))
        self.st_water.set(fmt_num(cw[-1]))
        self.st_gas.set(fmt_num(h[-1].cum_g))
        self.st_p.set(f"{avg[-1]:,.1f}")
        self.st_mb.set(fmt_sci(result.material_balance_error))

        self.p_rates[1].clear(); legend(self.p_rates[1])
        self.p_rates[1].plot(t, qo, pen=pg.mkPen(OIL, width=1.8), name="qo")
        self.p_rates[1].plot(t, qw, pen=pg.mkPen(WATER, width=1.8), name="qw")
        self.p_gas[1].clear(); legend(self.p_gas[1])
        self.p_gas[1].plot(t, qg, pen=pg.mkPen(GAS, width=1.8), name="qg")
        self.p_cum[1].clear(); legend(self.p_cum[1])
        self.p_cum[1].plot(t, co, pen=pg.mkPen(OIL, width=1.8), name="oil")
        self.p_cum[1].plot(t, cw, pen=pg.mkPen(WATER, width=1.8), name="water")
        self.p_press[1].clear()
        c1 = self.p_press[1].plot(t, pmin, pen=pg.mkPen(BORDER, width=1))
        c2 = self.p_press[1].plot(t, pmax, pen=pg.mkPen(BORDER, width=1))
        fill = pg.FillBetweenItem(c1, c2, brush=pg.mkBrush(52, 56, 62, 60))
        self.p_press[1].addItem(fill)
        self.p_press[1].plot(t, avg, pen=pg.mkPen(ACCENT, width=1.9), name="average p")
        legend(self.p_press[1])
        for panel, plot in ((self.p_rates[0], self.p_rates[1]), (self.p_gas[0], self.p_gas[1]), (self.p_cum[0], self.p_cum[1]), (self.p_press[0], self.p_press[1])):
            plot.setXRange(float(t[0]), float(t[-1]) if len(t) > 1 else float(t[0]) + 1.0, padding=0.02)
