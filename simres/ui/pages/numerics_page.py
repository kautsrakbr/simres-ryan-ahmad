"""Numerical method and time-step controls."""

from __future__ import annotations

import math

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..theme import ACCENT, BORDER, TEXT_2, TEXT_3, TEXT_4
from ..widgets import (
    FormRow,
    Panel,
    PageHeader,
    SciField,
    SegmentedControl,
    StatBlock,
    dspin,
    hline,
    label,
    spin,
)
from .base import ScrollPage, fmt_num


class NumericsPage(ScrollPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        header = PageHeader(
            "Solver",
            "Numerics",
            "Fully implicit backward Euler, Newton-Raphson and a coloured finite-difference Jacobian.",
        )
        b_apply = QPushButton("Apply settings")
        b_apply.setProperty("kind", "primary")
        b_apply.clicked.connect(self.apply)
        header.add_action(b_apply)
        b_run = QPushButton("Go to run")
        b_run.clicked.connect(lambda: self.navigate.emit("run"))
        header.add_action(b_run)
        self.add(header)

        s = state.project.solver
        presets = Panel(margins=(16, 14, 16, 14), spacing=9)
        presets.body.addWidget(label("RUN PRESETS", "PageKicker"))
        row = QHBoxLayout()
        row.setSpacing(8)
        for title, end in (("Quick · 30 d", 30.0), ("Standard · 60 d", 60.0), ("Thesis · 365 d", 365.0)):
            b = QPushButton(title)
            b.clicked.connect(lambda _=False, e=end: self._preset(e))
            row.addWidget(b)
        row.addStretch(1)
        presets.body.addLayout(row)
        self.add(presets)

        columns = QHBoxLayout()
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(16)

        col1 = QVBoxLayout()
        col1.setContentsMargins(0, 0, 0, 0)
        col1.setSpacing(14)
        method = Panel(margins=(16, 15, 16, 16), spacing=9)
        method.body.addWidget(label("NONLINEAR METHOD", "PageKicker"))
        self.method = SegmentedControl([("newton", "Newton-Raphson"), ("quasi", "Quasi-Newton")], s.method)
        method.add(self.method)
        self.method_note = label("", "Faint", wrap=True)
        method.add(self.method_note)
        self.max_newton = spin(1, 200, s.max_newton)
        self.jac_refresh = spin(1, 100, s.jac_refresh)
        self.tol = SciField(s.tol)
        self.ptol = SciField(s.ptol)
        self.stol = SciField(s.stol)
        method.add(FormRow("Max iterations", self.max_newton, "iter"))
        method.add(FormRow("Jacobian refresh", self.jac_refresh, "iter"))
        method.add(FormRow("Residual tol", self.tol, "norm"))
        method.add(FormRow("Pressure tol", self.ptol, "psi"))
        method.add(FormRow("Saturation tol", self.stol, "frac"))
        method.add(hline())
        method.body.addWidget(label("NEWTON SAFEGUARDS", "PageKicker"))
        self.damp_p = dspin(0.05, 1.0, s.damping_p, 2, 0.05)
        self.damp_s = dspin(0.05, 1.0, s.damping_s, 2, 0.05)
        self.max_dp = dspin(0.001, 100000, s.max_dp, 2, 10.0)
        self.max_ds = dspin(1e-6, 1.0, s.max_ds, 5, 0.01)
        self.pert_p = dspin(1e-6, 1000, s.perturb_p, 5, 0.1)
        self.pert_s = SciField(s.perturb_s)
        method.add(FormRow("Damping p", self.damp_p, "-"))
        method.add(FormRow("Damping S", self.damp_s, "-"))
        method.add(FormRow("Max |dp|", self.max_dp, "psi"))
        method.add(FormRow("Max |dS|", self.max_ds, "frac"))
        method.add(FormRow("Perturb p", self.pert_p, "psi"))
        method.add(FormRow("Perturb S", self.pert_s, "frac"))
        col1.addWidget(method)

        col2 = QVBoxLayout()
        col2.setContentsMargins(0, 0, 0, 0)
        col2.setSpacing(14)
        linear = Panel(margins=(16, 15, 16, 16), spacing=9)
        linear.body.addWidget(label("LINEAR SOLVER", "PageKicker"))
        self.linear = SegmentedControl([("direct", "Sparse direct"), ("bicgstab", "BiCGSTAB")], s.linear_solver)
        linear.add(self.linear)
        linear.add(label("Direct LU is the default. BiCGSTAB falls back to a regularised direct solve if it stalls.", "Faint", wrap=True))
        self.lin_tol = SciField(s.linear_tol)
        self.lin_iter = spin(10, 100000, s.max_linear_iter)
        linear.add(FormRow("Linear tol", self.lin_tol, "-"))
        linear.add(FormRow("Max linear iter", self.lin_iter, "iter"))
        col2.addWidget(linear)

        time = Panel(margins=(16, 15, 16, 16), spacing=9)
        time.body.addWidget(label("TIME STEPPING", "PageKicker"))
        self.t_end = dspin(0.01, 100000, s.t_end, 2, 10.0)
        self.dt0 = dspin(1e-6, 10000, s.dt0, 4, 0.5)
        self.dt_min = dspin(1e-6, 1000, s.dt_min, 6, 0.01)
        self.dt_max = dspin(1e-6, 100000, s.dt_max, 3, 1.0)
        self.growth = dspin(1.0, 5.0, s.growth, 2, 0.1)
        self.cut = dspin(0.01, 0.999, s.cut, 3, 0.05)
        self.retries = spin(0, 50, s.max_retries)
        self.every = spin(1, 100, s.output_every)
        time.add(FormRow("End time", self.t_end, "day"))
        time.add(FormRow("Initial dt", self.dt0, "day"))
        time.add(FormRow("Minimum dt", self.dt_min, "day"))
        time.add(FormRow("Maximum dt", self.dt_max, "day"))
        time.add(FormRow("Growth", self.growth, "x"))
        time.add(FormRow("Cut", self.cut, "x"))
        time.add(FormRow("Max retries", self.retries, "step"))
        time.add(FormRow("Save every", self.every, "step"))
        col2.addWidget(time)

        envelope = Panel(margins=(16, 15, 16, 16), spacing=8)
        envelope.body.addWidget(label("COMPUTATIONAL ENVELOPE", "PageKicker"))
        stats = QHBoxLayout()
        self.st_unknowns = StatBlock("Unknowns", "-")
        self.st_nnz = StatBlock("Jacobian nnz", "-")
        self.st_evals = StatBlock("FD residual evals", "-")
        for w in (self.st_unknowns, self.st_nnz, self.st_evals):
            stats.addWidget(w)
        envelope.body.addLayout(stats)
        self.envelope_note = label("", "Faint", wrap=True)
        envelope.add(self.envelope_note)
        col2.addWidget(envelope)
        col2.addStretch(1)

        columns.addLayout(col1, 1)
        columns.addLayout(col2, 1)
        self.add_layout(columns)
        self.add_stretch(1)

        self.method.changed.connect(self._update_method_note)
        self.linear.changed.connect(self._update_method_note)
        for w in (self.max_newton, self.jac_refresh, self.t_end, self.dt0, self.dt_min, self.dt_max):
            w.valueChanged.connect(self._update_envelope)
        state.projectChanged.connect(self.refresh)
        self.refresh()

    def _update_method_note(self) -> None:
        if self.method.value() == "newton":
            self.method_note.setText("The Jacobian is rebuilt on every Newton iteration. Robust and predictable.")
            self.jac_refresh.setEnabled(False)
        else:
            self.method_note.setText("The Jacobian is frozen for the refresh interval, then rebuilt. Cheaper per iteration.")
            self.jac_refresh.setEnabled(True)
        self._update_envelope()

    def _update_envelope(self) -> None:
        p = self.state.project
        g = p.grid
        colors = 5 if g.nz == 1 else 7
        conn = g.ny * max(0, g.nx - 1) + g.nx * max(0, g.ny - 1) + max(0, g.nz - 1) * g.nx * g.ny * 2
        nnz = 9 * (g.n_cells + 2 * conn)
        self.st_unknowns.set(f"{g.n_unknowns:,}")
        self.st_nnz.set(f"{nnz:,}")
        self.st_evals.set(f"{colors * 3}")
        self.envelope_note.setText(
            f"{colors} colour classes x 3 unknowns = {colors * 3} residual evaluations per fresh Jacobian. "
            f"Matrix size {g.n_unknowns:,} x {g.n_unknowns:,}, about {nnz * 12 / 1e6:.1f} MB of nonzeros before LU fill."
        )

    def _preset(self, end: float) -> None:
        self.t_end.setValue(end)
        if end >= 365:
            self.dt_max.setValue(30.0)
            self.dt0.setValue(1.0)
        elif end >= 60:
            self.dt_max.setValue(10.0)
            self.dt0.setValue(1.0)
        else:
            self.dt_max.setValue(5.0)
            self.dt0.setValue(1.0)
        self.apply()

    def apply(self) -> None:
        p = self.state.project
        s = p.solver
        s.method = self.method.value()
        s.jac_refresh = self.jac_refresh.value()
        s.max_newton = self.max_newton.value()
        s.tol = self.tol.value()
        s.ptol = self.ptol.value()
        s.stol = self.stol.value()
        s.damping_p = self.damp_p.value()
        s.damping_s = self.damp_s.value()
        s.max_dp = self.max_dp.value()
        s.max_ds = self.max_ds.value()
        s.perturb_p = self.pert_p.value()
        s.perturb_s = self.pert_s.value()
        s.linear_solver = self.linear.value()
        s.linear_tol = self.lin_tol.value()
        s.max_linear_iter = self.lin_iter.value()
        s.t_end = self.t_end.value()
        s.dt0 = self.dt0.value()
        s.dt_min = min(self.dt_min.value(), self.dt0.value(), self.dt_max.value())
        s.dt_max = max(self.dt_max.value(), self.dt0.value())
        s.growth = self.growth.value()
        s.cut = self.cut.value()
        s.max_retries = self.retries.value()
        s.output_every = self.every.value()
        self.state.notify_project_changed()
        self._update_envelope()
        self.state.toast("Numerical settings applied.", "ok")

    def refresh(self) -> None:
        s = self.state.project.solver
        self.method.blockSignals(True)
        self.method.set_value(s.method)
        self.method.blockSignals(False)
        self.linear.set_value(s.linear_solver)
        for w, v in (
            (self.max_newton, s.max_newton), (self.jac_refresh, s.jac_refresh),
            (self.tol, s.tol), (self.ptol, s.ptol), (self.stol, s.stol),
            (self.damp_p, s.damping_p), (self.damp_s, s.damping_s),
            (self.max_dp, s.max_dp), (self.max_ds, s.max_ds),
            (self.pert_p, s.perturb_p), (self.pert_s, s.perturb_s),
            (self.lin_tol, s.linear_tol), (self.lin_iter, s.max_linear_iter),
            (self.t_end, s.t_end), (self.dt0, s.dt0), (self.dt_min, s.dt_min),
            (self.dt_max, s.dt_max), (self.growth, s.growth), (self.cut, s.cut),
            (self.retries, s.max_retries), (self.every, s.output_every),
        ):
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)
        self._update_method_note()
