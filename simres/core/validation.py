"""Input validation and post-run checks."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .models import Project


@dataclass
class Check:
    title: str
    ok: bool
    detail: str
    severity: str = "error"  # error | warning | info


def validate_project(project: Project) -> list[Check]:
    checks: list[Check] = []
    g = project.grid

    ok = g.nx >= 1 and g.ny >= 1 and g.nz >= 1
    checks.append(Check("Grid dimensions", ok, f"{g.nx} x {g.ny} x {g.nz} = {g.n_cells:,} cells"))

    ok = g.dx > 0 and g.dy > 0 and g.dz > 0
    checks.append(Check("Cell size", ok, f"dx {g.dx:g} ft, dy {g.dy:g} ft, h {g.dz:g} ft"))

    ok = 0.0 < g.phi < 1.0 and g.kx > 0 and g.ky > 0
    checks.append(Check("Rock properties", ok, f"phi {g.phi:g}, kx {g.kx:g} md, ky {g.ky:g} md"))

    init = project.initial
    total = init.sw0 + init.sg0
    ok = init.sw0 >= 0 and init.sg0 >= 0 and total <= 1.0 + 1e-9
    checks.append(Check("Initial saturations", ok, f"Sw {init.sw0:.3f} + Sg {init.sg0:.3f} + So {init.so0:.3f} = 1.000"))
    if init.sw0 < project.corey.swc:
        checks.append(Check("Sw below connate water", False, f"Sw0 {init.sw0:.3f} < Swc {project.corey.swc:.3f}; krw will be zero.", "warning"))
    if init.sg0 < project.corey.sgc:
        checks.append(Check("Sg below critical gas", False, f"Sg0 {init.sg0:.3f} < Sgc {project.corey.sgc:.3f}; krg will be zero.", "warning"))

    pvt = project.pvt.truncated()
    p = np.asarray(pvt.pressure, dtype=float)
    ok = len(p) >= 2 and np.all(np.diff(p) > 0)
    checks.append(Check("PVT pressure axis", ok, f"{len(p)} points, {p[0]:g} to {p[-1]:g} psia"))
    ok = bool(np.all(np.asarray(pvt.bo) > 0) and np.all(np.asarray(pvt.bg) > 0) and np.all(np.asarray(pvt.mu_o) > 0) and np.all(np.asarray(pvt.rso) >= 0))
    checks.append(Check("PVT values positive", ok, "Bo, Bg, mu > 0; Rso >= 0"))
    ok = p[0] <= init.p0 <= p[-1]
    checks.append(Check("Initial pressure in range", ok, f"p0 {init.p0:g} psia"))
    if np.any(np.diff(np.asarray(pvt.bo)) < 0):
        checks.append(Check("Bo monotonicity", False, "Bo decreases with pressure; check the table.", "warning"))
    if np.any(np.diff(np.asarray(pvt.bg)) > 0):
        checks.append(Check("Bg monotonicity", False, "Bg increases with pressure; check the table.", "warning"))

    c = project.corey
    ok = c.swc + c.sor + c.sgc < 1.0 and c.nw > 0 and c.no > 0 and c.ng > 0
    checks.append(Check("Corey parameters", ok, f"Swc {c.swc:g}, Sor {c.sor:g}, Sgc {c.sgc:g}"))

    ws_ok = True
    for well in project.wells:
        if not (0 <= well.i < g.nx and 0 <= well.j < g.ny):
            ws_ok = False
    checks.append(Check("Well locations", ws_ok, f"{len(project.wells)} well(s) inside {g.nx} x {g.ny} grid"))

    s = project.solver
    ok = s.dt_min <= s.dt0 <= s.dt_max and s.t_end > 0
    checks.append(Check("Time stepping", ok, f"dt {s.dt_min:g} / {s.dt0:g} / {s.dt_max:g} day, end {s.t_end:g} day"))

    return checks


def pattern_symmetry(matrix) -> tuple[bool, float]:
    if matrix is None:
        return False, 0.0
    pattern = matrix.copy()
    pattern.data = np.ones_like(pattern.data)
    diff = (pattern - pattern.T)
    nnz = max(1, pattern.nnz)
    mismatch = diff.count_nonzero() / (2.0 * nnz)
    return mismatch < 1e-12, 1.0 - min(1.0, mismatch)


def material_balance_rows(result) -> list[tuple[str, float, float, float, float]]:
    if result is None or not result.history:
        return []
    rows = []
    init = result.initial_inventory
    final = result.final_inventory
    cum = result.cumulative
    for phase, label in (("oil", "Oil"), ("water", "Water"), ("gas", "Gas")):
        i0 = init.get(phase, 0.0)
        i1 = final.get(phase, 0.0)
        produced = cum.get(phase, 0.0)
        err = (i0 - i1 - produced) / max(1.0, abs(i0))
        rows.append((label, i0, i1, produced, err))
    return rows
