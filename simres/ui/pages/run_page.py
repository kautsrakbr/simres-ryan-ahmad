"""Run page with live solver telemetry."""

from __future__ import annotations

import time
from datetime import datetime

import pyqtgraph as pg
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..plotting import style_plot
from ..state import AppState
from ..theme import ACCENT, BORDER, DANGER, OIL, TEXT, TEXT_2, TEXT_3, TEXT_4, WATER, GAS
from ..widgets import LogConsole, Panel, PageHeader, Pill, StatBlock, configure_table, hline, label, table_item
from ..worker import RunWorker
from .base import SplitPage, fmt_num, fmt_sci


class RunPage(SplitPage):
    def __init__(self, state: AppState, parent=None):
        super().__init__(state, parent)
        self.worker: RunWorker | None = None
        self._run_started = 0.0
        self._iter_x: list[int] = []
        self._iter_y: list[float] = []
        self._last_result = None

        header = PageHeader(
            "Simulation",
            "Run",
            "Watch the Newton loop, the timestep cuts and the material balance while the solver works.",
        )
        self.status = Pill("IDLE", "")
        header.add_action(self.status)
        self.b_run = QPushButton("Run simulation")
        self.b_run.setProperty("kind", "primary")
        self.b_run.clicked.connect(self.start_run)
        header.add_action(self.b_run)
        self.b_stop = QPushButton("Stop")
        self.b_stop.setProperty("kind", "danger")
        self.b_stop.setEnabled(False)
        self.b_stop.clicked.connect(self.stop_run)
        header.add_action(self.b_stop)
        self.root.addWidget(header)

        bar = Panel(margins=(16, 14, 16, 14), spacing=9)
        top = QHBoxLayout()
        top.setSpacing(18)
        self.st_time = StatBlock("Simulation time", "0 d")
        self.st_dt = StatBlock("Time step", "-")
        self.st_iter = StatBlock("Newton", "-")
        self.st_res = StatBlock("Residual", "-")
        self.st_cpu = StatBlock("Wall clock", "0 s")
        self.st_steps = StatBlock("Accepted steps", "0")
        for w in (self.st_time, self.st_dt, self.st_iter, self.st_res, self.st_cpu, self.st_steps):
            top.addWidget(w)
        top.addStretch(1)
        bar.body.addLayout(top)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setValue(0)
        bar.body.addWidget(self.progress)
        self.run_message = label("Ready. Validate the model, then run.", "Faint")
        bar.add(self.run_message)
        self.root.addWidget(bar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(16)
        charts = QVBoxLayout()
        charts.setContentsMargins(0, 0, 0, 0)
        charts.setSpacing(12)
        conv = Panel(margins=(12, 12, 12, 10), spacing=6)
        conv.body.addWidget(label("NONLINEAR RESIDUAL", "PageKicker"))
        self.plot = pg.PlotWidget()
        style_plot(self.plot, xlabel="cumulative Newton iteration", ylabel="normalised residual", log_y=True)
        self.plot.setMinimumHeight(230)
        self.plot.setYRange(-12, 1, padding=0.05)
        self.plot.getViewBox().enableAutoRange(axis="y", enable=False)
        conv.add(self.plot)
        charts.addWidget(conv, 1)

        ledger = Panel(margins=(12, 12, 12, 10), spacing=6)
        head = QHBoxLayout()
        head.addWidget(label("TIMESTEP LEDGER", "PageKicker"))
        head.addStretch(1)
        self.ledger_note = label("", "Faint")
        head.addWidget(self.ledger_note)
        ledger.body.addLayout(head)
        self.table = QTableWidget()
        configure_table(self.table, ["t (day)", "dt (day)", "Newton", "Linear", "residual", "balance"], stretch_last=True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(150)
        ledger.add(self.table)
        charts.addWidget(ledger, 1)
        body.addLayout(charts, 3)

        log_panel = Panel(margins=(12, 12, 12, 12), spacing=6)
        head = QHBoxLayout()
        head.addWidget(label("SOLVER LOG", "PageKicker"))
        head.addStretch(1)
        b_clear = QPushButton("Clear")
        b_clear.setProperty("kind", "micro")
        b_clear.clicked.connect(lambda: self.console.clear())
        head.addWidget(b_clear)
        log_panel.body.addLayout(head)
        self.console = LogConsole()
        self.console.setPlaceholderText("Run log will appear here.")
        log_panel.add(self.console, 1)
        body.addWidget(log_panel, 2)
        self.root.addLayout(body, 1)

        summary = Panel(margins=(16, 14, 16, 14), spacing=8)
        row = QHBoxLayout()
        row.setSpacing(20)
        self.sum_steps = StatBlock("Steps", "-")
        self.sum_retries = StatBlock("Retries", "-")
        self.sum_wall = StatBlock("Wall time", "-")
        self.sum_mb = StatBlock("Oil balance", "-")
        for w in (self.sum_steps, self.sum_retries, self.sum_wall, self.sum_mb):
            row.addWidget(w)
        row.addStretch(1)
        self.b_results = QPushButton("Open results")
        self.b_results.setEnabled(False)
        self.b_results.clicked.connect(lambda: self.navigate.emit("results"))
        row.addWidget(self.b_results)
        summary.body.addLayout(row)
        self.summary_note = label("No completed run in this session.", "Faint", wrap=True)
        summary.add(self.summary_note)
        self.root.addWidget(summary)

        state.resultChanged.connect(self.refresh)
        state.runningChanged.connect(self._running_changed)
        state.projectChanged.connect(self._mark_stale)
        self.refresh()

    # -- lifecycle ------------------------------------------------------

    def start_run(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        if self.state.running:
            return
        self._iter_x.clear()
        self._iter_y.clear()
        self._run_started = time.perf_counter()
        self.plot.clear()
        self.curve = self.plot.plot([], [], pen=pg.mkPen(ACCENT, width=1.6))
        self.plot.setYRange(-12, 1, padding=0.05)
        self.plot.getViewBox().enableAutoRange(axis="y", enable=False)
        self.table.setRowCount(0)
        self.console.clear()
        self.progress.setValue(0)
        self.b_results.setEnabled(False)
        self.state.set_running(True)
        self.status.setText("RUNNING")
        self.status.set_tone("warn")
        self.b_run.setEnabled(False)
        self.b_stop.setEnabled(True)
        self.run_message.setText("Allocating grid and starting the first time step.")
        self._log("run", f"Starting {self.state.project.grid.nx} x {self.state.project.grid.ny} x {self.state.project.grid.nz} model")
        self.worker = RunWorker(self.state.project, self)
        self.worker.event.connect(self._on_event)
        self.worker.finished_result.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.finished.connect(self._on_thread_finished)
        self.worker.start()

    def stop_run(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.worker.stop()
            self.b_stop.setEnabled(False)
            self.run_message.setText("Stopping after the current Newton iteration...")
            self._log("stop", "Stop requested")

    def _running_changed(self, running: bool) -> None:
        self.b_run.setEnabled(not running)
        self.b_stop.setEnabled(running)
        if running:
            self.status.setText("RUNNING")
            self.status.set_tone("warn")
        elif self.state.result is not None:
            self.status.setText("DONE")
            self.status.set_tone("ok")

    def _on_thread_finished(self) -> None:
        self.state.set_running(False)

    # -- events ---------------------------------------------------------

    def _log(self, kind: str, text: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        marks = {"run": ">", "step": "+", "retry": "!", "stop": "=", "done": "*", "error": "x", "iter": "·"}
        self.console.append_line(f"{ts}  {text}", marks.get(kind, "·"))

    def _on_event(self, payload: dict) -> None:
        kind = payload.get("type")
        if kind == "start":
            self._log("run", f"{payload['cells']:,} cells, {payload['unknowns']:,} unknowns, {payload['connections']:,} connections")
        elif kind == "iteration":
            self._iter_x.append(len(self._iter_x) + 1)
            self._iter_y.append(max(1e-14, float(payload.get("residual", 1.0))))
            self.curve.setData(self._iter_x, self._iter_y)
            self.plot.setYRange(-12, 1, padding=0.05)
            self.st_iter.set(str(payload.get("iteration", "-")))
            self.st_res.set(fmt_sci(payload.get("residual", 0.0)))
            self.st_dt.set(f"{payload.get('dt', 0):.4g} d")
            self.st_time.set(f"{payload.get('time', 0):.3f} d")
            elapsed = time.perf_counter() - self._run_started
            self.st_cpu.set(f"{elapsed:,.1f} s")
        elif kind == "step":
            h = payload["history"]
            self._log("step", f"t={h.time:.4g} d  dt={h.dt:.4g}  Newton={h.newton_iterations}  res={h.residual_norm:.2e}")
            self.st_time.set(f"{h.time:.4g} d")
            self.st_dt.set(f"{h.dt:.4g} d")
            self.st_iter.set(str(h.newton_iterations))
            self.st_res.set(fmt_sci(h.residual_norm))
            self._append_ledger(h)
            self.st_steps.set(str(self.table.rowCount()))
            self.progress.setValue(int(1000 * min(1.0, h.time / max(1e-9, self.state.project.solver.t_end))))
        elif kind == "retry":
            self._log("retry", f"retry at t={payload.get('time', 0):.4g} d with dt={payload.get('dt', 0):.4g}; res={payload.get('residual', 0):.2e}")
        elif kind == "error":
            self._log("error", payload.get("message", "unknown error"))
            self.run_message.setText(payload.get("message", "Run failed."))
        elif kind == "done":
            self.progress.setValue(1000)
            self._log("done", f"{payload.get('status')} in {payload.get('wall_time', 0):.2f} s; balance {fmt_sci(payload.get('mb_error', 0))}")

    def _append_ledger(self, h) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        vals = [f"{h.time:.4g}", f"{h.dt:.4g}", str(h.newton_iterations), str(h.linear_iterations), f"{h.residual_norm:.2e}", f"{h.mb_error:.1e}"]
        for c, v in enumerate(vals):
            item = table_item(v, align_right=(c > 0))
            self.table.setItem(r, c, item)
        self.table.scrollToBottom()
        self.ledger_note.setText(f"{r + 1} steps")

    def _on_finished(self, result) -> None:
        self._last_result = result
        self.state.set_result(result)
        self.state.set_running(False)
        self.b_results.setEnabled(True)
        if result.status == "completed":
            self.status.setText("DONE")
            self.status.set_tone("ok")
            self.run_message.setText(f"Completed {len(result.history)} steps in {result.wall_time:.2f} s.")
        elif result.status == "stopped":
            self.status.setText("STOPPED")
            self.status.set_tone("warn")
            self.run_message.setText(result.message or "Run stopped.")
        else:
            self.status.setText("FAILED")
            self.status.set_tone("bad")
            self.run_message.setText(result.message or "Run failed.")
        self._refresh_summary(result)

    def _on_failed(self, text: str) -> None:
        self._log("error", text.splitlines()[0] if text else "Simulation failed")
        self.status.setText("FAILED")
        self.status.set_tone("bad")
        self.run_message.setText("The solver raised an exception. See the log.")
        self.state.set_running(False)
        self.state.toast("Simulation failed. See the run log.", "bad")

    # -- refresh --------------------------------------------------------

    def _refresh_summary(self, result) -> None:
        if not result or not result.history:
            self.sum_steps.set("-")
            self.sum_retries.set("-")
            self.sum_wall.set("-")
            self.sum_mb.set("-")
            self.summary_note.setText("No completed run in this session.")
            return
        self.sum_steps.set(f"{len(result.history)}")
        self.sum_retries.set(f"{result.retried_steps}")
        self.sum_wall.set(f"{result.wall_time:.2f} s")
        self.st_cpu.set(f"{result.wall_time:,.1f} s")
        self.sum_mb.set(fmt_sci(result.material_balance_error))
        self.summary_note.setText(
            f"Final pressure {result.history[-1].avg_p:,.1f} psia; "
            f"{result.history[-1].time:g} days simulated; status {result.status}."
        )

    def refresh(self) -> None:
        result = self.state.result
        if result and not self.state.running:
            self._refresh_summary(result)
            if result.history:
                self.progress.setValue(1000)
                self.st_time.set(f"{result.history[-1].time:.4g} d")
                self.st_steps.set(str(len(result.history)))
                self.b_results.setEnabled(True)
                self.status.setText(result.status.upper())
                self.status.set_tone("ok" if result.status == "completed" else ("warn" if result.status == "stopped" else "bad"))
        elif not self.state.running:
            self.status.setText("IDLE")
            self.status.set_tone("")
            self.st_time.set("0 d")
            self.st_dt.set("-")
            self.st_iter.set("-")
            self.st_res.set("-")
            self.st_cpu.set("0 s")
            self.st_steps.set("0")
            self.run_message.setText("Ready. Validate the model, then run.")

    def _mark_stale(self) -> None:
        if self.state.result_stale and not self.state.running:
            self.run_message.setText("Model edited since this run. Run again to refresh the results.")

    def on_show(self) -> None:
        self.refresh()
