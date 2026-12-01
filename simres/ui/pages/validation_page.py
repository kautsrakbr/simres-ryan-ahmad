"""Validation page: pre-run checks, Jacobian sparsity, residuals, convergence."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ...core.engine import build_grid
from ...core.validation import material_balance_rows, pattern_symmetry, validate_project
from ..plotting import style_plot
from ..theme import ACCENT, BORDER, DANGER, GAS, OIL, SUCCESS, TEXT, TEXT_2, TEXT_3, TEXT_4, WARN, WATER
from ..widgets import (
    EmptyState,
    Panel,
    PageHeader,
    Pill,
    StatBlock,
    configure_table,
    hline,
    label,
    table_item,
)
from .base import SplitPage, fmt_num, fmt_sci


class SparsityView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.matrix = None
        self.setMinimumSize(320, 320)
        self._image: QImage | None = None

    def set_matrix(self, matrix) -> None:
        self.matrix = matrix
        self._image = None
        self.update()

    def _build(self) -> None:
        if self.matrix is None:
            self._image = None
            return
        n = self.matrix.shape[0]
        if n == 0:
            self._image = None
            return
        size = 560
        coo = self.matrix.tocoo()
        rr = (coo.row.astype(np.float64) * (size - 1) / max(1, n - 1)).astype(np.int32)
        cc = (coo.col.astype(np.float64) * (size - 1) / max(1, n - 1)).astype(np.int32)
        img = np.zeros((size, size), dtype=np.uint8)
        img[rr, cc] = 235
        data = np.ascontiguousarray(img)
        qimg = QImage(data.data, size, size, size, QImage.Format.Format_Grayscale8)
        self._image = qimg.copy()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#0C0D0F"))
        if self.matrix is None:
            p.setPen(QColor(TEXT_4))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "No Jacobian available")
            return
        if self._image is None:
            self._build()
        if self._image is None:
            return
        side = min(self.width(), self.height()) - 28
        x = (self.width() - side) / 2
        y = (self.height() - side) / 2
        p.drawImage(int(x), int(y), self._image.scaled(side, side, Qt.AspectRatioMode.IgnoreAspectRatio))
        p.setPen(QPen(QColor(BORDER), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(int(x), int(y), side, side)
        p.setPen(QColor(TEXT_4))
        f = p.font()
        f.setFamily("Cascadia Mono")
        f.setPixelSize(9)
        p.setFont(f)
        p.drawText(int(x), int(y) - 6, f"{self.matrix.shape[0]:,} x {self.matrix.shape[1]:,}")
        p.drawText(int(x), int(y + side + 14), "columns")
        p.save()
        p.translate(int(x) - 8, int(y + side))
        p.rotate(-90)
        p.drawText(0, 0, "rows")
        p.restore()


class ValidationPage(SplitPage):
    def __init__(self, state, parent=None):
        super().__init__(state, parent)
        header = PageHeader(
            "Checks",
            "Validation",
            "Input checks, connectivity, the sparse Jacobian, residual balance and convergence history.",
        )
        self.overall = Pill("NOT RUN", "")
        header.add_action(self.overall)
        b_refresh = QPushButton("Re-check")
        b_refresh.clicked.connect(self.refresh)
        header.add_action(b_refresh)
        self.root.addWidget(header)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.addTab(self._summary_tab(), "Summary")
        self.tabs.addTab(self._jacobian_tab(), "Jacobian")
        self.tabs.addTab(self._residual_tab(), "Residuals")
        self.tabs.addTab(self._convergence_tab(), "Convergence")
        self.root.addWidget(self.tabs, 1)

        state.projectChanged.connect(self.refresh)
        state.resultChanged.connect(self.refresh)
        state.selectionChanged.connect(lambda _c: self._update_block())
        self.refresh()

    # -- summary --------------------------------------------------------

    def _summary_tab(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 14, 0, 0)
        lay.setSpacing(16)
        left = Panel(margins=(16, 14, 16, 16), spacing=8)
        left.body.addWidget(label("INPUT CHECKS", "PageKicker"))
        self.check_table = QTableWidget()
        configure_table(self.check_table, ["Status", "Check", "Detail"])
        self.check_table.setColumnWidth(0, 64)
        self.check_table.setColumnWidth(1, 200)
        self.check_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.check_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.check_table.setMinimumHeight(310)
        left.add(self.check_table, 1)
        self.check_note = label("", "Faint", wrap=True)
        left.add(self.check_note)
        lay.addWidget(left, 3)

        right = Panel(margins=(16, 14, 16, 16), spacing=8)
        right.body.addWidget(label("CONNECTIVITY", "PageKicker"))
        self.c_cells = self._kv(right, "Cells", "-")
        self.c_unknowns = self._kv(right, "Unknowns", "-")
        self.c_conn = self._kv(right, "Connections", "-")
        self.c_nnz = self._kv(right, "Jacobian nnz estimate", "-")
        self.c_actual = self._kv(right, "Jacobian nnz actual", "-")
        self.c_sym = self._kv(right, "Pattern symmetric", "-")
        right.add(hline())
        right.body.addWidget(label("NEIGHBOUR COUNT", "PageKicker"))
        self.c_nbr = self._kv(right, "Distribution", "-")
        right.add(hline())
        right.body.addWidget(label("MATERIAL BALANCE", "PageKicker"))
        self.mb_table = QTableWidget()
        configure_table(self.mb_table, ["Phase", "Initial", "Final", "Produced", "Error"])
        self.mb_table.setMinimumHeight(140)
        right.add(self.mb_table)
        self.run_stats = label("", "Faint", wrap=True)
        right.add(self.run_stats)
        lay.addWidget(right, 2)
        return page

    def _kv(self, panel: Panel, key: str, value: str):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(label(key, "MonoFaint"))
        row.addStretch(1)
        v = label(value, "Value")
        row.addWidget(v)
        panel.body.addLayout(row)
        return v

    # -- jacobian -------------------------------------------------------

    def _jacobian_tab(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 14, 0, 0)
        lay.setSpacing(16)
        left = Panel(margins=(12, 12, 12, 12), spacing=6)
        left.body.addWidget(label("SPARSITY PATTERN", "PageKicker"))
        self.sparsity = SparsityView()
        left.add(self.sparsity, 1)
        self.jac_note = label("", "Faint", wrap=True)
        left.add(self.jac_note)
        lay.addWidget(left, 3)

        right = Panel(margins=(16, 14, 16, 16), spacing=8)
        right.body.addWidget(label("DIAGONAL BLOCK", "PageKicker"))
        self.block_meta = label("", "MonoFaint")
        right.add(self.block_meta)
        self.block_table = QTableWidget()
        configure_table(self.block_table, ["row / col", "p", "Sw", "Sg"])
        self.block_table.setMinimumHeight(140)
        self.block_table.setMaximumHeight(180)
        self.block_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        right.add(self.block_table)
        right.add(hline())
        right.body.addWidget(label("MATRIX STATS", "PageKicker"))
        self.j_shape = self._kv(right, "Shape", "-")
        self.j_nnz = self._kv(right, "Nonzeros", "-")
        self.j_density = self._kv(right, "Density", "-")
        self.j_sym = self._kv(right, "Pattern symmetry", "-")
        self.j_evals = self._kv(right, "FD evaluations", "-")
        right.add(hline())
        right.add(label(
            "The 3 x 3 block is assembled by coloured finite differences. "
            "Each colour class can be perturbed at once because two cells in the same class are never neighbours.",
            "Faint",
            wrap=True,
        ))
        right.add_stretch(1)
        lay.addWidget(right, 2)
        return page

    # -- residuals ------------------------------------------------------

    def _residual_tab(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 14, 0, 0)
        lay.setSpacing(16)
        left = Panel(margins=(16, 14, 16, 16), spacing=10)
        left.body.addWidget(label("PHASE RESIDUALS", "PageKicker"))
        self.ro = StatBlock("Oil max", "-", "STB/day")
        self.rw = StatBlock("Water max", "-", "STB/day")
        self.rg = StatBlock("Gas max", "-", "SCF/day")
        for w in (self.ro, self.rw, self.rg):
            left.add(w)
        left.add(hline())
        self.res_note = label("", "Faint", wrap=True)
        left.add(self.res_note)
        left.add_stretch(1)
        lay.addWidget(left, 2)

        right = Panel(margins=(16, 14, 16, 16), spacing=8)
        right.body.addWidget(label("LARGEST CELL RESIDUALS", "PageKicker"))
        self.res_table = QTableWidget()
        configure_table(self.res_table, ["Block", "i", "j", "|Ro|", "|Rw|", "|Rg|"])
        self.res_table.setMinimumHeight(300)
        right.add(self.res_table, 1)
        lay.addWidget(right, 3)
        return page

    # -- convergence ----------------------------------------------------

    def _convergence_tab(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 14, 0, 0)
        lay.setSpacing(16)
        left = QVBoxLayout()
        left.setSpacing(12)
        p1 = Panel(margins=(12, 12, 12, 10), spacing=6)
        p1.body.addWidget(label("RESIDUAL PER STEP", "PageKicker"))
        self.conv_plot = pg.PlotWidget()
        style_plot(self.conv_plot, ylabel="normalised residual", xlabel="step", log_y=True)
        self.conv_plot.setMinimumHeight(220)
        p1.add(self.conv_plot)
        left.addWidget(p1, 1)
        p2 = Panel(margins=(12, 12, 12, 10), spacing=6)
        p2.body.addWidget(label("NEWTON ITERATIONS PER STEP", "PageKicker"))
        self.iter_plot = pg.PlotWidget()
        style_plot(self.iter_plot, ylabel="iterations", xlabel="step")
        self.iter_plot.setMinimumHeight(180)
        p2.add(self.iter_plot)
        left.addWidget(p2, 1)
        lay.addLayout(left, 3)

        right = Panel(margins=(12, 12, 12, 10), spacing=6)
        right.body.addWidget(label("STEP HISTORY", "PageKicker"))
        self.hist_table = QTableWidget()
        configure_table(self.hist_table, ["t", "dt", "Newton", "Linear", "residual", "balance"])
        self.hist_table.setMinimumHeight(300)
        right.add(self.hist_table, 1)
        lay.addWidget(right, 2)
        return page

    # -- refresh --------------------------------------------------------

    def refresh(self) -> None:
        project = self.state.project
        checks = validate_project(project)
        self.check_table.setRowCount(len(checks))
        failures = 0
        for r, c in enumerate(checks):
            status = "PASS" if c.ok else ("WARN" if c.severity == "warning" else "FAIL")
            if not c.ok and c.severity != "warning":
                failures += 1
            item = QTableWidgetItem(status)
            item.setForeground(QColor(SUCCESS if c.ok else (WARN if c.severity == "warning" else DANGER)))
            self.check_table.setItem(r, 0, item)
            self.check_table.setItem(r, 1, QTableWidgetItem(c.title))
            self.check_table.setItem(r, 2, QTableWidgetItem(c.detail))
        self.check_note.setText(
            f"{len(checks)} checks, {failures} blocking failure(s). Warnings do not stop the run."
        )
        self.overall.setText("READY" if failures == 0 else "CHECK INPUT")
        self.overall.set_tone("ok" if failures == 0 else "bad")

        g = project.grid
        conn = g.ny * max(0, g.nx - 1) + g.nx * max(0, g.ny - 1) + max(0, g.nz - 1) * g.nx * g.ny * 2
        self.c_cells.setText(f"{g.n_cells:,}")
        self.c_unknowns.setText(f"{g.n_unknowns:,}")
        self.c_conn.setText(f"{conn:,}")
        self.c_nnz.setText(f"{9 * (g.n_cells + 2 * conn):,}")
        try:
            gd = build_grid(project)
            counts = {}
            for n in gd.nbrs:
                counts[len(n)] = counts.get(len(n), 0) + 1
            dist = "   ".join(f"{k} nbr: {v:,}" for k, v in sorted(counts.items()))
            self.c_nbr.setText(dist)
        except Exception:
            self.c_nbr.setText("-")

        result = self.state.result
        if result and result.last_jacobian is not None:
            J = result.last_jacobian
            ok, ratio = pattern_symmetry(J)
            self.c_actual.setText(f"{J.nnz:,}")
            self.c_sym.setText(f"{'yes' if ok else 'no'}  ({ratio * 100:.2f}%)")
            self.sparsity.set_matrix(J)
            self.j_shape.setText(f"{J.shape[0]:,} x {J.shape[1]:,}")
            self.j_nnz.setText(f"{J.nnz:,}")
            density = J.nnz / max(1, J.shape[0] * J.shape[1])
            self.j_density.setText(f"{density * 100:.4f}%")
            self.j_sym.setText(f"{'yes' if ok else 'no'}  ({ratio * 100:.2f}%)")
            colors = 5 if g.nz == 1 else 7
            self.j_evals.setText(f"{colors * 3} per fresh Jacobian")
            self.jac_note.setText(
                f"Actual nonzeros {J.nnz:,}; estimate 9(N + 2Nc) = {9 * (g.n_cells + 2 * conn):,}."
            )
            self._update_block()
            self._refresh_residuals(result)
            self._refresh_convergence(result)
        else:
            self.c_actual.setText("-")
            self.c_sym.setText("no result")
            self.sparsity.set_matrix(None)
            self.j_shape.setText("-")
            self.j_nnz.setText("-")
            self.j_density.setText("-")
            self.j_sym.setText("-")
            self.j_evals.setText("-")
            self.jac_note.setText("Run the model to assemble a Jacobian.")
            self.block_meta.setText("No result")
            self.block_table.setRowCount(0)
            self.ro.set("-"); self.rw.set("-"); self.rg.set("-")
            self.res_note.setText("Run the model to inspect residual vectors.")
            self.res_table.setRowCount(0)
            for plot in (self.conv_plot, self.iter_plot):
                plot.clear()
            self.hist_table.setRowCount(0)

        rows = material_balance_rows(result)
        self.mb_table.setRowCount(len(rows))
        for r, (phase, initial, final, produced, err) in enumerate(rows):
            self.mb_table.setItem(r, 0, QTableWidgetItem(phase))
            self.mb_table.setItem(r, 1, table_item(fmt_num(initial), True))
            self.mb_table.setItem(r, 2, table_item(fmt_num(final), True))
            self.mb_table.setItem(r, 3, table_item(fmt_num(produced), True))
            item = table_item(fmt_sci(err), True)
            item.setForeground(QColor(SUCCESS if abs(err) < 1e-6 else WARN))
            self.mb_table.setItem(r, 4, item)
        self.mb_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        if result and result.history:
            self.run_stats.setText(
                f"{len(result.history)} steps, {result.retried_steps} retries, {result.wall_time:.2f} s. "
                f"Status {result.status}."
            )
        else:
            self.run_stats.setText("No completed run.")

    def _update_block(self) -> None:
        result = self.state.result
        if not result or result.last_jacobian is None:
            return
        J = result.last_jacobian
        g = result.grid
        c = min(max(0, self.state.selected_cell), g.n - 1)
        n = g.n
        idx = [c, n + c, 2 * n + c]
        try:
            block = J[idx, :][:, idx].toarray()
        except Exception:
            return
        self.block_meta.setText(f"block {c + 1:,}   ·   i {int(g.i[c]) + 1}  j {int(g.j[c]) + 1}")
        self.block_table.setRowCount(3)
        labels = ["Ro", "Rw", "Rg"]
        for r in range(3):
            self.block_table.setItem(r, 0, QTableWidgetItem(labels[r]))
            for col in range(3):
                item = QTableWidgetItem(f"{block[r, col]:.3e}")
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.block_table.setItem(r, 1 + col, item)
        self.block_table.setHorizontalHeaderLabels(["row / col", "p", "Sw", "Sg"])

    def _refresh_residuals(self, result) -> None:
        r = result.last_residual
        if r is None:
            return
        n = result.grid.n
        ro, rw, rg = r[:n], r[n:2 * n], r[2 * n:3 * n]
        self.ro.set(fmt_sci(np.max(np.abs(ro))))
        self.rw.set(fmt_sci(np.max(np.abs(rw))))
        self.rg.set(fmt_sci(np.max(np.abs(rg))))
        self.res_note.setText(
            f"Normalised norm at the last accepted step: {result.history[-1].residual_norm:.2e}. "
            f"Tolerance {result.project.solver.tol:.1e}."
        )
        mag = np.maximum.reduce([np.abs(ro), np.abs(rw), np.abs(rg)])
        order = np.argsort(mag)[-10:][::-1]
        self.res_table.setRowCount(len(order))
        g = result.grid
        for r_i, cell in enumerate(order):
            self.res_table.setItem(r_i, 0, QTableWidgetItem(f"{cell + 1:,}"))
            self.res_table.setItem(r_i, 1, QTableWidgetItem(f"{int(g.i[cell]) + 1}"))
            self.res_table.setItem(r_i, 2, QTableWidgetItem(f"{int(g.j[cell]) + 1}"))
            for c_i, arr in enumerate((ro, rw, rg)):
                self.res_table.setItem(r_i, 3 + c_i, table_item(fmt_sci(arr[cell]), True))

    def _refresh_convergence(self, result) -> None:
        h = result.history
        if not h:
            return
        steps = np.arange(1, len(h) + 1)
        res = np.array([x.residual_norm for x in h])
        iters = np.array([x.newton_iterations for x in h])
        self.conv_plot.clear()
        self.conv_plot.plot(steps, np.maximum(res, 1e-14), pen=pg.mkPen(ACCENT, width=1.7), symbol="o", symbolSize=3, symbolBrush=ACCENT, symbolPen=None)
        self.conv_plot.setXRange(1, max(2, len(h)), padding=0.02)
        self.iter_plot.clear()
        self.iter_plot.addItem(pg.BarGraphItem(x=steps, height=iters, width=0.7, brush=pg.mkBrush(110, 140, 170, 180), pen=None))
        self.iter_plot.setXRange(0.4, max(1.6, len(h) + 0.6), padding=0.02)
        self.iter_plot.setYRange(0, max(2, float(iters.max()) + 1))
        self.hist_table.setRowCount(len(h))
        for r, x in enumerate(h):
            vals = [f"{x.time:.4g}", f"{x.dt:.4g}", str(x.newton_iterations), str(x.linear_iterations), f"{x.residual_norm:.2e}", f"{x.mb_error:.1e}"]
            for c, v in enumerate(vals):
                self.hist_table.setItem(r, c, table_item(v, align_right=(c != 0)))
