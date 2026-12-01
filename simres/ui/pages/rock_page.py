"""Rock-fluid page: Corey relative permeability."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ...core.engine import corey_values
from ..plotting import legend, style_plot
from ..theme import ACCENT, GAS, OIL, TEXT_2, TEXT_3, WATER
from ..widgets import FormRow, Panel, PageHeader, dspin, hline, label
from .base import SplitPage, fmt_num


class RockPage(SplitPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        header = PageHeader(
            "Fluids",
            "Rock and relative permeability",
            "Corey curves with connate water, residual oil and critical gas. Capillary pressure is zero.",
        )
        b_apply = QPushButton("Apply Corey model")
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
        c = state.project.corey
        self.swc = dspin(0.0, 0.95, c.swc, 4, 0.01)
        self.sor = dspin(0.0, 0.95, c.sor, 4, 0.01)
        self.sgc = dspin(0.0, 0.95, c.sgc, 4, 0.01)
        self.krw = dspin(0.001, 1.0, c.krw_max, 4, 0.01)
        self.kro = dspin(0.001, 1.0, c.kro_max, 4, 0.01)
        self.krg = dspin(0.001, 1.0, c.krg_max, 4, 0.01)
        self.nw = dspin(0.1, 8.0, c.nw, 3, 0.1)
        self.no = dspin(0.1, 8.0, c.no, 3, 0.1)
        self.ng = dspin(0.1, 8.0, c.ng, 3, 0.1)

        form = Panel(margins=(16, 15, 16, 16), spacing=9)
        form.body.addWidget(label("SATURATION END POINTS", "PageKicker"))
        form.add(FormRow("Connate water", self.swc, "Swc"))
        form.add(FormRow("Residual oil", self.sor, "Sor"))
        form.add(FormRow("Critical gas", self.sgc, "Sgc"))
        form.add(hline())
        form.body.addWidget(label("ENDPOINT PERMEABILITY", "PageKicker"))
        form.add(FormRow("Water maximum", self.krw, "krw max"))
        form.add(FormRow("Oil maximum", self.kro, "kro max"))
        form.add(FormRow("Gas maximum", self.krg, "krg max"))
        form.add(hline())
        form.body.addWidget(label("COREY EXPONENTS", "PageKicker"))
        form.add(FormRow("Water exponent", self.nw, "nw"))
        form.add(FormRow("Oil exponent", self.no, "no"))
        form.add(FormRow("Gas exponent", self.ng, "ng"))
        left.addWidget(form)

        check = Panel(margins=(16, 14, 16, 14), spacing=6)
        check.body.addWidget(label("AT INITIAL STATE", "PageKicker"))
        self.krw_now = self._row(check, "krw", "-")
        self.kro_now = self._row(check, "kro", "-")
        self.krg_now = self._row(check, "krg", "-")
        self.check_note = label("", "Faint", wrap=True)
        check.add(self.check_note)
        left.addWidget(check)
        left.addStretch(1)
        row.addLayout(left, 0)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(12)
        p1 = Panel(margins=(12, 12, 12, 10), spacing=6)
        p1.body.addWidget(label("WATER-OIL SYSTEM", "PageKicker"))
        self.plot_w = pg.PlotWidget()
        style_plot(self.plot_w, xlabel="Sw", ylabel="kr", log_y=False)
        legend(self.plot_w)
        self.plot_w.setMinimumHeight(250)
        p1.add(self.plot_w)
        right.addWidget(p1, 1)
        p2 = Panel(margins=(12, 12, 12, 10), spacing=6)
        p2.body.addWidget(label("GAS-OIL SYSTEM", "PageKicker"))
        self.plot_g = pg.PlotWidget()
        style_plot(self.plot_g, xlabel="Sg", ylabel="kr", log_y=False)
        legend(self.plot_g)
        self.plot_g.setMinimumHeight(250)
        p2.add(self.plot_g)
        right.addWidget(p2, 1)
        self.note = label(
            "Three-phase Corey: kro falls with total liquid saturation, krw depends on Sw, krg depends on Sg. "
            "No capillary pressure and no hysteresis.",
            "Faint",
            wrap=True,
        )
        right.addWidget(self.note)
        row.addLayout(right, 1)
        self.root.addLayout(row, 1)

        for w in (self.swc, self.sor, self.sgc, self.krw, self.kro, self.krg, self.nw, self.no, self.ng):
            w.valueChanged.connect(self._update_preview)
        state.projectChanged.connect(self.refresh)
        self.refresh()

    def _row(self, panel: Panel, text: str, value: str) -> QLabel:
        lay = QHBoxLayout()
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(label(text, "MonoFaint"))
        lay.addStretch(1)
        v = label(value, "Value")
        lay.addWidget(v)
        panel.body.addLayout(lay)
        return v

    def _corey(self):
        from ...core.models import CoreySpec

        return CoreySpec(
            swc=self.swc.value(), sor=self.sor.value(), sgc=self.sgc.value(),
            krw_max=self.krw.value(), kro_max=self.kro.value(), krg_max=self.krg.value(),
            nw=self.nw.value(), no=self.no.value(), ng=self.ng.value(),
        )

    def _update_preview(self) -> None:
        c = self._corey()
        sw = np.linspace(0.0, 1.0, 240)
        sg = np.zeros_like(sw)
        kro, krw, krg = corey_values(sw, sg, c)
        self.plot_w.clear()
        legend(self.plot_w)
        self.plot_w.plot(sw, krw, pen=pg.mkPen(WATER, width=1.8), name="krw")
        self.plot_w.plot(sw, kro, pen=pg.mkPen(OIL, width=1.8), name="kro")
        init = self.state.project.initial
        line = pg.InfiniteLine(pos=init.sw0, angle=90, pen=pg.mkPen(TEXT_3, style=Qt.PenStyle.DashLine))
        self.plot_w.addItem(line)

        sgs = np.linspace(0.0, 1.0 - c.swc, 240)
        sws = np.full_like(sgs, c.swc)
        kro2, krw2, krg2 = corey_values(sws, sgs, c)
        self.plot_g.clear()
        legend(self.plot_g)
        self.plot_g.plot(sgs, krg2, pen=pg.mkPen(GAS, width=1.8), name="krg")
        self.plot_g.plot(sgs, kro2, pen=pg.mkPen(OIL, width=1.8), name="kro")
        self.plot_g.addItem(pg.InfiniteLine(pos=init.sg0, angle=90, pen=pg.mkPen(TEXT_3, style=Qt.PenStyle.DashLine)))

        swn = np.array([init.sw0])
        sgn = np.array([init.sg0])
        kro0, krw0, krg0 = corey_values(swn, sgn, c)
        self.krw_now.setText(f"{krw0[0]:.4f}")
        self.kro_now.setText(f"{kro0[0]:.4f}")
        self.krg_now.setText(f"{krg0[0]:.4f}")
        issues = []
        if c.swc + c.sor + c.sgc >= 1.0:
            issues.append("Swc + Sor + Sgc must stay below 1.")
        if init.sw0 < c.swc:
            issues.append("Initial Sw is below Swc.")
        self.check_note.setText(" ".join(issues) if issues else "Curves are admissible.")

    def apply(self) -> None:
        c = self._corey()
        if c.swc + c.sor + c.sgc >= 1.0:
            self.state.toast("Swc + Sor + Sgc must stay below 1.", "bad")
            return
        self.state.project.corey = c
        self.state.notify_project_changed()
        self.state.toast("Corey relative permeability applied.", "ok")

    def refresh(self) -> None:
        c = self.state.project.corey
        for w, v in (
            (self.swc, c.swc), (self.sor, c.sor), (self.sgc, c.sgc),
            (self.krw, c.krw_max), (self.kro, c.kro_max), (self.krg, c.krg_max),
            (self.nw, c.nw), (self.no, c.no), (self.ng, c.ng),
        ):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self._update_preview()
