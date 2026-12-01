"""Black-oil engine: grid, PVT, Corey relperm, residual, sparse Jacobian,
Newton iteration and time-step control.

The formulation follows the TM6110 PRD:
  unknowns per cell: p, Sw, Sg with So = 1 - Sw - Sg
  fully implicit backward Euler, two-point flux, upstream mobility
  no gravity, no capillary pressure
  Newton-Raphson with a numerical (colored finite-difference) Jacobian
  Rso is active, Rsw = 0
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import bicgstab, splu

from .constants import FT3_PER_BBL, MIN_PRESSURE, TRANSMISSIBILITY_FACTOR
from .models import Project


class SimulationError(RuntimeError):
    pass


@dataclass
class GridData:
    nx: int
    ny: int
    nz: int
    n: int
    i: np.ndarray
    j: np.ndarray
    k: np.ndarray
    vb: float
    conn_a: np.ndarray
    conn_b: np.ndarray
    conn_t: np.ndarray
    nbrs: list[list[int]]
    colors: np.ndarray
    color_cells: list[np.ndarray]

    @property
    def conn_count(self) -> int:
        return int(self.conn_a.size)

    @property
    def nnz_estimate(self) -> int:
        return int(9 * (self.n + 2 * self.conn_count))


@dataclass
class Snapshot:
    time: float
    pressure: np.ndarray
    sw: np.ndarray
    sg: np.ndarray
    so: np.ndarray
    q_o: np.ndarray
    q_w: np.ndarray
    q_g: np.ndarray
    newton_iterations: int
    residual_norm: float
    dt: float
    mb_error: float


@dataclass
class StepHistory:
    time: float
    dt: float
    newton_iterations: int
    linear_iterations: int
    residual_norm: float
    max_residual: float
    q_o: float
    q_w: float
    q_g: float
    cum_o: float
    cum_w: float
    cum_g: float
    avg_p: float
    min_p: float
    max_p: float
    mb_error: float
    elapsed: float


@dataclass
class RunResult:
    project: Project
    grid: GridData
    snapshots: list[Snapshot] = field(default_factory=list)
    history: list[StepHistory] = field(default_factory=list)
    status: str = "not_started"
    message: str = ""
    wall_time: float = 0.0
    initial_inventory: dict[str, float] = field(default_factory=dict)
    final_inventory: dict[str, float] = field(default_factory=dict)
    cumulative: dict[str, float] = field(default_factory=dict)
    initial_state: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
    last_jacobian: sparse.csr_matrix | None = None
    last_residual: np.ndarray | None = None
    converged_steps: int = 0
    retried_steps: int = 0

    @property
    def final(self) -> Snapshot | None:
        return self.snapshots[-1] if self.snapshots else None

    @property
    def material_balance_error(self) -> float:
        if not self.history:
            return 0.0
        return self.history[-1].mb_error


@dataclass
class Context:
    project: Project
    grid: GridData
    pvt_p: np.ndarray
    pvt_bo: np.ndarray
    pvt_bg: np.ndarray
    pvt_muo: np.ndarray
    pvt_muw: np.ndarray
    pvt_mug: np.ndarray
    pvt_rso: np.ndarray
    bw_ref: float
    cw: float
    pw_ref: float
    mu_w_const: float
    corey: object
    wells: list
    solver: object
    vb: float
    phi: float
    cf: float
    pref: float


# ---------------------------------------------------------------------------
# Grid


def build_grid(project: Project) -> GridData:
    g = project.grid
    nx, ny, nz = max(1, g.nx), max(1, g.ny), max(1, g.nz)
    n = nx * ny * nz
    idx = np.arange(n, dtype=np.int64)
    k = idx // (nx * ny)
    rem = idx % (nx * ny)
    j = rem // nx
    i = rem % nx
    vb = g.dx * g.dy * g.dz

    a_parts: list[np.ndarray] = []
    b_parts: list[np.ndarray] = []
    t_parts: list[np.ndarray] = []

    mask = i < nx - 1
    if np.any(mask):
        a = idx[mask]
        b = a + 1
        t = TRANSMISSIBILITY_FACTOR * g.kx * (g.dy * g.dz) / g.dx
        a_parts.append(a); b_parts.append(b); t_parts.append(np.full(a.shape, t))

    mask = j < ny - 1
    if np.any(mask):
        a = idx[mask]
        b = a + nx
        t = TRANSMISSIBILITY_FACTOR * g.ky * (g.dx * g.dz) / g.dy
        a_parts.append(a); b_parts.append(b); t_parts.append(np.full(a.shape, t))

    if nz > 1:
        mask = k < nz - 1
        if np.any(mask):
            a = idx[mask]
            b = a + nx * ny
            t = TRANSMISSIBILITY_FACTOR * g.kz * (g.dx * g.dy) / g.dz
            a_parts.append(a); b_parts.append(b); t_parts.append(np.full(a.shape, t))

    conn_a = np.concatenate(a_parts) if a_parts else np.array([], dtype=np.int64)
    conn_b = np.concatenate(b_parts) if b_parts else np.array([], dtype=np.int64)
    conn_t = np.concatenate(t_parts) if t_parts else np.array([], dtype=float)

    nbrs: list[list[int]] = [[] for _ in range(n)]
    for aa, bb in zip(conn_a, conn_b):
        nbrs[int(aa)].append(int(bb))
        nbrs[int(bb)].append(int(aa))

    if nz == 1:
        colors = (i + 2 * j) % 5
        n_colors = 5
    else:
        colors = (i + 2 * j + 4 * k) % 7
        n_colors = 7
    color_cells = [np.where(colors == c)[0] for c in range(n_colors)]

    return GridData(
        nx=nx, ny=ny, nz=nz, n=n,
        i=i, j=j, k=k, vb=vb,
        conn_a=conn_a, conn_b=conn_b, conn_t=conn_t,
        nbrs=nbrs, colors=colors, color_cells=color_cells,
    )


def build_context(project: Project) -> Context:
    pvt = project.pvt.truncated()
    if len(pvt.pressure) < 2:
        raise SimulationError("Tabel PVT minimal butuh dua titik tekanan.")
    p_order = np.asarray(pvt.pressure, dtype=float)
    if np.any(np.diff(p_order) <= 0):
        raise SimulationError("Tekanan pada tabel PVT harus naik monoton.")
    return Context(
        project=project,
        grid=build_grid(project),
        pvt_p=p_order,
        pvt_bo=np.asarray(pvt.bo, dtype=float),
        pvt_bg=np.asarray(pvt.bg, dtype=float),
        pvt_muo=np.asarray(pvt.mu_o, dtype=float),
        pvt_muw=np.asarray(pvt.mu_w, dtype=float),
        pvt_mug=np.asarray(pvt.mu_g, dtype=float),
        pvt_rso=np.asarray(pvt.rso, dtype=float),
        bw_ref=project.water.bw_ref,
        cw=project.water.cw,
        pw_ref=project.water.p_ref,
        mu_w_const=project.water.mu_w,
        corey=project.corey,
        wells=list(project.wells),
        solver=project.solver,
        vb=project.grid.dx * project.grid.dy * project.grid.dz,
        phi=project.grid.phi,
        cf=project.grid.cf,
        pref=project.grid.pref,
    )


# ---------------------------------------------------------------------------
# Properties


def _interp(x: np.ndarray, xp: np.ndarray, fp: np.ndarray) -> np.ndarray:
    return np.interp(x, xp, fp)


def corey_values(sw: np.ndarray, sg: np.ndarray, corey) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    so = 1.0 - sw - sg
    swc, sor, sgc = corey.swc, corey.sor, corey.sgc
    den_w = max(1e-9, 1.0 - swc - sor)
    den_g = max(1e-9, 1.0 - swc - sgc - sor)
    swn = np.clip((sw - swc) / den_w, 0.0, 1.0)
    son = np.clip((so - sor) / den_w, 0.0, 1.0)
    sgn = np.clip((sg - sgc) / den_g, 0.0, 1.0)
    krw = corey.krw_max * np.power(swn, corey.nw)
    kro = corey.kro_max * np.power(son, corey.no)
    krg = corey.krg_max * np.power(sgn, corey.ng)
    return kro, krw, krg


def cell_properties(ctx: Context, p: np.ndarray, sw: np.ndarray, sg: np.ndarray) -> dict[str, np.ndarray]:
    bo = np.maximum(1e-9, _interp(p, ctx.pvt_p, ctx.pvt_bo)) * FT3_PER_BBL
    bg = np.maximum(1e-12, _interp(p, ctx.pvt_p, ctx.pvt_bg)) * FT3_PER_BBL
    muo = np.maximum(1e-9, _interp(p, ctx.pvt_p, ctx.pvt_muo))
    mug = np.maximum(1e-9, _interp(p, ctx.pvt_p, ctx.pvt_mug))
    rso = np.maximum(0.0, _interp(p, ctx.pvt_p, ctx.pvt_rso))
    bw = ctx.bw_ref / np.maximum(1e-12, 1.0 + ctx.cw * (p - ctx.pw_ref)) * FT3_PER_BBL
    muw = np.full_like(p, ctx.mu_w_const)
    kro, krw, krg = corey_values(sw, sg, ctx.corey)
    mo = kro / (muo * bo)
    mw = krw / (muw * bw)
    mg = krg / (mug * bg)
    vp = ctx.vb * ctx.phi * (1.0 + ctx.cf * (p - ctx.pref))
    return {
        "bo": bo, "bw": bw, "bg": bg,
        "muo": muo, "muw": muw, "mug": mug,
        "rso": rso, "kro": kro, "krw": krw, "krg": krg,
        "mo": mo, "mw": mw, "mg": mg, "vp": vp,
    }


def well_rates(ctx: Context, props: dict[str, np.ndarray], p: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    g = ctx.grid
    q_o = np.zeros(g.n)
    q_w = np.zeros(g.n)
    q_g = np.zeros(g.n)
    mo, mw, mg = props["mo"], props["mw"], props["mg"]
    rso = props["rso"]
    gs = ctx.project.grid
    re = 0.14 * np.sqrt(gs.dx ** 2 + gs.dy ** 2)

    for well in ctx.wells:
        cell = int(well.j) * g.nx + int(well.i)
        if cell < 0 or cell >= g.n:
            continue
        if well.type == "injection":
            if well.inject_phase == "gas":
                q_g[cell] -= max(0.0, well.rate)
            else:
                q_w[cell] -= max(0.0, well.rate)
            continue

        if well.control == "bhp" or well.control == "rate_bhp":
            wi = 0.0
            if re > max(well.rw, 1e-6):
                wi = (
                    TRANSMISSIBILITY_FACTOR
                    * 2.0 * np.pi
                    * np.sqrt(max(1e-9, gs.kx * gs.ky))
                    * gs.dz
                    / (np.log(re / max(well.rw, 1e-6)) + well.skin)
                )
            dpw = max(0.0, float(p[cell] - well.bhp))
            qo_capacity = max(0.0, wi * float(mo[cell]) * dpw)
            if well.control == "rate_bhp":
                qo = min(max(0.0, well.rate), qo_capacity)
            else:
                qo = qo_capacity
            safe_mo = max(1e-14, float(mo[cell]))
            qw = qo * float(mw[cell]) / safe_mo
            qg = qo * (float(mg[cell]) / safe_mo + float(rso[cell]))
        else:
            qo = max(0.0, well.rate)
            safe_mo = max(1e-14, float(mo[cell]))
            qw = qo * min(20.0, float(mw[cell]) / safe_mo)
            qg = qo * (min(20.0, float(mg[cell]) / safe_mo) + float(rso[cell]))
        q_o[cell] += qo
        q_w[cell] += qw
        q_g[cell] += qg
    return q_o, q_w, q_g


def inventory(ctx: Context, p: np.ndarray, sw: np.ndarray, sg: np.ndarray) -> dict[str, float]:
    props = cell_properties(ctx, p, sw, sg)
    so = np.clip(1.0 - sw - sg, 0.0, 1.0)
    oil = float(np.sum(props["vp"] * so / props["bo"]))
    water = float(np.sum(props["vp"] * sw / props["bw"]))
    gas = float(np.sum(props["vp"] * (sg / props["bg"] + props["rso"] * so / props["bo"])))
    return {"oil": oil, "water": water, "gas": gas}


# ---------------------------------------------------------------------------
# Residual


@dataclass
class ResidualInfo:
    r: np.ndarray
    ro: np.ndarray
    rw: np.ndarray
    rg: np.ndarray
    acc_o: np.ndarray
    acc_w: np.ndarray
    acc_g: np.ndarray
    influx_o: np.ndarray
    influx_w: np.ndarray
    influx_g: np.ndarray
    q_o: np.ndarray
    q_w: np.ndarray
    q_g: np.ndarray
    norm: float
    max_residual: float
    scale: float


def residual_arrays(
    ctx: Context,
    state: tuple[np.ndarray, np.ndarray, np.ndarray],
    prev: tuple[np.ndarray, np.ndarray, np.ndarray],
    dt: float,
) -> ResidualInfo:
    p, sw, sg = state
    p0, sw0, sg0 = prev
    g = ctx.grid
    dt = max(1e-12, float(dt))
    props = cell_properties(ctx, p, sw, sg)
    props0 = cell_properties(ctx, p0, sw0, sg0)
    so = 1.0 - sw - sg
    so0 = 1.0 - sw0 - sg0

    dp = p[g.conn_a] - p[g.conn_b]
    up = np.where(dp >= 0.0, g.conn_a, g.conn_b)
    qo_c = g.conn_t * props["mo"][up] * dp
    qw_c = g.conn_t * props["mw"][up] * dp
    qg_c = g.conn_t * (props["mg"][up] + props["rso"][up] * props["mo"][up]) * dp

    def net(v: np.ndarray) -> np.ndarray:
        return (
            np.bincount(g.conn_b, weights=v, minlength=g.n)
            - np.bincount(g.conn_a, weights=v, minlength=g.n)
        )

    influx_o = net(qo_c)
    influx_w = net(qw_c)
    influx_g = net(qg_c)

    acc_o = (props["vp"] * so / props["bo"] - props0["vp"] * so0 / props0["bo"]) / dt
    acc_w = (props["vp"] * sw / props["bw"] - props0["vp"] * sw0 / props0["bw"]) / dt
    acc_g = (
        props["vp"] * (sg / props["bg"] + props["rso"] * so / props["bo"])
        - props0["vp"] * (sg0 / props0["bg"] + props0["rso"] * so0 / props0["bo"])
    ) / dt

    q_o, q_w, q_g = well_rates(ctx, props, p)
    ro = influx_o - acc_o - q_o
    rw = influx_w - acc_w - q_w
    rg = influx_g - acc_g - q_g
    r = np.concatenate((ro, rw, rg))

    scale = max(
        float(np.max(np.abs(acc_o))) if acc_o.size else 0.0,
        float(np.max(np.abs(acc_w))) if acc_w.size else 0.0,
        float(np.max(np.abs(acc_g))) if acc_g.size else 0.0,
        float(np.max(np.abs(influx_o))) if influx_o.size else 0.0,
        float(np.max(np.abs(influx_w))) if influx_w.size else 0.0,
        float(np.max(np.abs(influx_g))) if influx_g.size else 0.0,
        float(np.max(np.abs(q_o))) if q_o.size else 0.0,
        float(np.max(np.abs(q_w))) if q_w.size else 0.0,
        float(np.max(np.abs(q_g))) if q_g.size else 0.0,
        1.0,
    )
    max_res = float(np.max(np.abs(r))) if r.size else 0.0
    return ResidualInfo(
        r=r, ro=ro, rw=rw, rg=rg,
        acc_o=acc_o, acc_w=acc_w, acc_g=acc_g,
        influx_o=influx_o, influx_w=influx_w, influx_g=influx_g,
        q_o=q_o, q_w=q_w, q_g=q_g,
        norm=max_res / scale, max_residual=max_res, scale=scale,
    )


# ---------------------------------------------------------------------------
# Jacobian


def assemble_jacobian(
    ctx: Context,
    state: tuple[np.ndarray, np.ndarray, np.ndarray],
    prev: tuple[np.ndarray, np.ndarray, np.ndarray],
    dt: float,
    base: ResidualInfo | None = None,
) -> sparse.csr_matrix:
    g = ctx.grid
    n = g.n
    base = base or residual_arrays(ctx, state, prev, dt)
    r0 = base.r
    cfg = ctx.solver
    deltas = (max(1e-6, cfg.perturb_p), max(1e-9, cfg.perturb_s), max(1e-9, cfg.perturb_s))

    rows: list[int] = []
    cols: list[int] = []
    vals: list[float] = []

    for cells in g.color_cells:
        if cells.size == 0:
            continue
        for var in range(3):
            delta = deltas[var]
            p = state[0].copy()
            sw = state[1].copy()
            sg = state[2].copy()
            if var == 0:
                p[cells] += delta
            elif var == 1:
                sw[cells] += delta
            else:
                sg[cells] += delta
            pert = residual_arrays(ctx, (p, sw, sg), prev, dt)
            diff = (pert.r - r0) / delta
            for cell in cells:
                cell = int(cell)
                row_cells = [cell]
                row_cells.extend(g.nbrs[cell])
                col = var * n + cell
                for rc in row_cells:
                    rows.append(rc); cols.append(col); vals.append(float(diff[rc]))
                    rows.append(n + rc); cols.append(col); vals.append(float(diff[n + rc]))
                    rows.append(2 * n + rc); cols.append(col); vals.append(float(diff[2 * n + rc]))

    if not vals:
        return sparse.csr_matrix((3 * n, 3 * n))
    return sparse.coo_matrix((vals, (rows, cols)), shape=(3 * n, 3 * n)).tocsr()


# ---------------------------------------------------------------------------
# Linear solve and Newton


def solve_linear(J: sparse.csr_matrix, rhs: np.ndarray, cfg) -> tuple[np.ndarray, int, str]:
    n = J.shape[0]
    # The assembled matrix keeps the full structural pattern (including exact
    # zeros) so the symmetry test sees every stencil entry. The factorisation
    # itself does not need those stored zeros.
    try:
        J = J.copy()
        J.eliminate_zeros()
    except Exception:
        pass
    if cfg.linear_solver == "bicgstab":
        count = [0]

        def cb(_xk):
            count[0] += 1

        try:
            dx, info = bicgstab(J, rhs, rtol=cfg.linear_tol, maxiter=cfg.max_linear_iter, callback=cb)
            if info == 0 and np.all(np.isfinite(dx)):
                return dx, max(1, count[0]), "bicgstab"
        except Exception:
            pass
    try:
        lu = splu(J.tocsc())
        dx = lu.solve(rhs)
        if np.all(np.isfinite(dx)):
            return dx, 1, "direct"
    except Exception:
        pass
    try:
        reg = J + sparse.eye(n, format="csr") * 1e-8
        lu = splu(reg.tocsc())
        dx = lu.solve(rhs)
        if np.all(np.isfinite(dx)):
            return dx, 1, "direct-regularized"
    except Exception as exc:
        raise SimulationError(f"Solver linear gagal: {exc}") from exc
    raise SimulationError("Solver linear menghasilkan solusi tidak valid.")


def apply_correction(state, dx: np.ndarray, n: int, cfg):
    p, sw, sg = state
    dp = np.clip(dx[:n], -cfg.max_dp, cfg.max_dp) * cfg.damping_p
    dsw = np.clip(dx[n:2 * n], -cfg.max_ds, cfg.max_ds) * cfg.damping_s
    dsg = np.clip(dx[2 * n:3 * n], -cfg.max_ds, cfg.max_ds) * cfg.damping_s
    p_new = np.clip(p + dp, MIN_PRESSURE, 25000.0)
    sw_new = np.clip(sw + dsw, 0.0, 1.0)
    sg_new = np.clip(sg + dsg, 0.0, 1.0)
    total = sw_new + sg_new
    over = total > 1.0
    if np.any(over):
        sw_new[over] /= total[over]
        sg_new[over] /= total[over]
    return p_new, sw_new, sg_new, float(np.max(np.abs(dp))) if dp.size else 0.0, float(max(np.max(np.abs(dsw)), np.max(np.abs(dsg)))) if dsw.size else 0.0


def solve_timestep(
    ctx: Context,
    prev: tuple[np.ndarray, np.ndarray, np.ndarray],
    dt: float,
    time_end: float,
    on_iteration: Optional[Callable[[dict], None]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
):
    cfg = ctx.solver
    n = ctx.grid.n
    state = (prev[0].copy(), prev[1].copy(), prev[2].copy())
    last_j: sparse.csr_matrix | None = None
    since_refresh = 0
    linear_iters_total = 0
    last_info: ResidualInfo | None = None
    converged = False
    used_iterations = 0
    last_max_dp = 0.0
    last_max_ds = 0.0

    for iteration in range(1, cfg.max_newton + 1):
        if should_stop is not None and should_stop():
            break
        info = residual_arrays(ctx, state, prev, dt)
        last_info = info
        used_iterations = iteration
        if on_iteration is not None:
            on_iteration({
                "type": "iteration",
                "time": time_end,
                "dt": dt,
                "iteration": iteration,
                "residual": info.norm,
                "max_residual": info.max_residual,
            })
        if info.norm <= cfg.tol:
            converged = True
            break

        needs = last_j is None
        if cfg.method == "quasi":
            needs = last_j is None or since_refresh >= max(1, cfg.jac_refresh)
        else:
            needs = True
        if needs:
            last_j = assemble_jacobian(ctx, state, prev, dt, base=info)
            since_refresh = 0
        since_refresh += 1
        if last_j is None:
            break
        try:
            dx, lin_iters, _method = solve_linear(last_j, -info.r, cfg)
        except SimulationError:
            break
        linear_iters_total += lin_iters
        p_new, sw_new, sg_new, last_max_dp, last_max_ds = apply_correction(state, dx, n, cfg)
        state = (p_new, sw_new, sg_new)
        if last_max_dp <= cfg.ptol and last_max_ds <= cfg.stol:
            # Corrections are already at machine-level; evaluate once more below.
            pass

    if last_info is None:
        last_info = residual_arrays(ctx, state, prev, dt)
    return state, converged, used_iterations, linear_iters_total, last_j, last_info, last_max_dp, last_max_ds


# ---------------------------------------------------------------------------
# Runner


def initial_state(ctx: Context) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = ctx.grid.n
    p = np.full(n, float(ctx.project.initial.p0))
    sw = np.full(n, float(ctx.project.initial.sw0))
    sg = np.full(n, float(ctx.project.initial.sg0))
    total = sw + sg
    over = total > 1.0
    if np.any(over):
        sw[over] /= total[over]
        sg[over] /= total[over]
    return p, sw, sg


def run_simulation(
    project: Project,
    progress: Optional[Callable[[dict], None]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> RunResult:
    started = time.perf_counter()
    ctx = build_context(project)
    g = ctx.grid
    prev = initial_state(ctx)
    result = RunResult(project=project, grid=g, status="running", initial_state=prev)
    result.initial_inventory = inventory(ctx, *prev)
    cumulative = {"oil": 0.0, "water": 0.0, "gas": 0.0}

    def emit(payload: dict) -> None:
        if progress is not None:
            progress(payload)

    emit({
        "type": "start",
        "cells": g.n,
        "unknowns": 3 * g.n,
        "connections": g.conn_count,
        "t_end": project.solver.t_end,
    })

    initial = Snapshot(
        time=0.0,
        pressure=prev[0].copy(), sw=prev[1].copy(), sg=prev[2].copy(),
        so=np.clip(1.0 - prev[1] - prev[2], 0.0, 1.0),
        q_o=np.zeros(g.n), q_w=np.zeros(g.n), q_g=np.zeros(g.n),
        newton_iterations=0, residual_norm=0.0, dt=0.0, mb_error=0.0,
    )
    result.snapshots.append(initial)

    t = 0.0
    dt = min(max(project.solver.dt0, project.solver.dt_min), project.solver.dt_max, project.solver.t_end)
    retry_total = 0
    status = "completed"
    message = ""

    while t < project.solver.t_end - 1e-12:
        if should_stop is not None and should_stop():
            status = "stopped"
            message = "Run dihentikan oleh pengguna."
            break
        remaining = project.solver.t_end - t
        trial = min(dt, remaining)
        accepted = False
        state = prev
        info = None
        iters = 0
        lin_iters = 0
        last_j = None

        for retry in range(project.solver.max_retries + 1):
            if should_stop is not None and should_stop():
                break
            state, conv, iters, lin_iters, last_j, info, _, _ = solve_timestep(
                ctx, prev, trial, t + trial, progress, should_stop
            )
            if conv:
                accepted = True
                break
            retry_total += 1
            trial *= project.solver.cut
            emit({
                "type": "retry",
                "time": t + trial,
                "dt": trial,
                "iteration": iters,
                "residual": info.norm if info else 0.0,
            })
            if trial < project.solver.dt_min:
                break

        if not accepted:
            status = "failed"
            message = (
                f"Time step gagal konvergen pada t = {t:.3f} hari "
                f"(dt minimum {project.solver.dt_min:g} hari)."
            )
            emit({"type": "error", "message": message})
            break

        assert info is not None
        p, sw, sg = state
        so = np.clip(1.0 - sw - sg, 0.0, 1.0)
        result.last_residual = info.r
        if last_j is not None:
            result.last_jacobian = last_j
        cumulative["oil"] += float(np.sum(info.q_o)) * trial
        cumulative["water"] += float(np.sum(info.q_w)) * trial
        cumulative["gas"] += float(np.sum(info.q_g)) * trial
        final_inv = inventory(ctx, p, sw, sg)
        denom = max(1.0, abs(result.initial_inventory["oil"]))
        mb = (
            result.initial_inventory["oil"] - final_inv["oil"] - cumulative["oil"]
        ) / denom

        snap = Snapshot(
            time=t + trial,
            pressure=p.copy(), sw=sw.copy(), sg=sg.copy(), so=so.copy(),
            q_o=info.q_o.copy(), q_w=info.q_w.copy(), q_g=info.q_g.copy(),
            newton_iterations=iters, residual_norm=info.norm, dt=trial, mb_error=mb,
        )
        result.snapshots.append(snap)
        elapsed = time.perf_counter() - started
        hist = StepHistory(
            time=t + trial,
            dt=trial,
            newton_iterations=iters,
            linear_iterations=lin_iters,
            residual_norm=info.norm,
            max_residual=info.max_residual,
            q_o=float(np.sum(info.q_o)),
            q_w=float(np.sum(info.q_w)),
            q_g=float(np.sum(info.q_g)),
            cum_o=cumulative["oil"],
            cum_w=cumulative["water"],
            cum_g=cumulative["gas"],
            avg_p=float(np.mean(p)),
            min_p=float(np.min(p)),
            max_p=float(np.max(p)),
            mb_error=mb,
            elapsed=elapsed,
        )
        result.history.append(hist)
        result.converged_steps += 1
        emit({"type": "step", "history": hist, "snapshot_index": len(result.snapshots) - 1})

        t += trial
        prev = (p.copy(), sw.copy(), sg.copy())
        dt = min(project.solver.dt_max, max(project.solver.dt_min, trial * project.solver.growth))

    result.final_inventory = inventory(ctx, *prev)
    result.cumulative = cumulative
    result.retried_steps = retry_total
    result.wall_time = time.perf_counter() - started
    if status == "completed" and not result.history:
        status = "failed"
        message = message or "Tidak ada time step yang berhasil."
    result.status = status
    result.message = message
    emit({
        "type": "done",
        "status": status,
        "message": message,
        "steps": len(result.history),
        "wall_time": result.wall_time,
        "mb_error": result.material_balance_error,
    })
    return result
