"""Typed model configuration for the simulator.

The numbers here are taken from the TM6110 PRD (Group 4, SPE-1 / Odeh 1981
PVT sample and the Corey rock parameters) so the app starts from the same
dataset that is used in the thesis. Every field can be edited in the UI.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


# SPE-1 (Odeh, 1981) black-oil table used by the group PRD.
PVT_PRESSURE = [14.7, 264.7, 514.7, 1014.7, 2014.7, 2514.7, 3014.7, 4014.7, 5014.7]
PVT_BO = [1.062, 1.150, 1.207, 1.295, 1.435, 1.500, 1.565, 1.695, 1.827]
PVT_BG = [0.16660, 0.02100, 0.01150, 0.00520, 0.00220, 0.00150, 0.0010863, 0.00078, 0.000649]
PVT_MU_O = [1.040, 0.975, 0.910, 0.830, 0.695, 0.641, 0.594, 0.510, 0.449]
PVT_RSO = [1.0, 90.5, 180.0, 371.0, 636.0, 775.0, 930.0, 1270.0, 1618.0]


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _i(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


@dataclass
class GridSpec:
    nx: int = 50
    ny: int = 50
    nz: int = 1
    dx: float = 100.0
    dy: float = 100.0
    dz: float = 50.0
    phi: float = 0.20
    kx: float = 100.0
    ky: float = 100.0
    kz: float = 100.0
    cf: float = 3.0e-6
    pref: float = 3000.0

    @property
    def n_cells(self) -> int:
        return max(1, self.nx) * max(1, self.ny) * max(1, self.nz)

    @property
    def n_unknowns(self) -> int:
        return 3 * self.n_cells

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "GridSpec":
        data = data or {}
        return cls(
            nx=max(1, _i(data.get("nx"), 50)),
            ny=max(1, _i(data.get("ny"), 50)),
            nz=max(1, _i(data.get("nz"), 1)),
            dx=max(1e-6, _f(data.get("dx"), 100.0)),
            dy=max(1e-6, _f(data.get("dy"), 100.0)),
            dz=max(1e-6, _f(data.get("dz"), 50.0)),
            phi=min(0.999, max(1e-6, _f(data.get("phi"), 0.20))),
            kx=max(1e-6, _f(data.get("kx"), 100.0)),
            ky=max(1e-6, _f(data.get("ky"), 100.0)),
            kz=max(1e-6, _f(data.get("kz"), 100.0)),
            cf=max(0.0, _f(data.get("cf"), 3e-6)),
            pref=_f(data.get("pref"), 3000.0),
        )


@dataclass
class InitialState:
    p0: float = 3000.0
    sw0: float = 0.25
    sg0: float = 0.05

    @property
    def so0(self) -> float:
        return max(0.0, 1.0 - self.sw0 - self.sg0)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "InitialState":
        data = data or {}
        return cls(
            p0=_f(data.get("p0"), 3000.0),
            sw0=_f(data.get("sw0"), 0.25),
            sg0=_f(data.get("sg0"), 0.05),
        )


@dataclass
class PVTTable:
    pressure: list[float] = field(default_factory=lambda: list(PVT_PRESSURE))
    bo: list[float] = field(default_factory=lambda: list(PVT_BO))
    bg: list[float] = field(default_factory=lambda: list(PVT_BG))
    mu_o: list[float] = field(default_factory=lambda: list(PVT_MU_O))
    mu_w: list[float] = field(default_factory=lambda: [0.5] * len(PVT_PRESSURE))
    mu_g: list[float] = field(default_factory=lambda: [0.0080, 0.0090, 0.0098, 0.0112, 0.0145, 0.0178, 0.0227, 0.0272, 0.0309])
    rso: list[float] = field(default_factory=lambda: list(PVT_RSO))

    @property
    def rows(self) -> int:
        return min(len(self.pressure), len(self.bo), len(self.bg), len(self.mu_o), len(self.mu_w), len(self.mu_g), len(self.rso))

    def truncated(self) -> "PVTTable":
        n = self.rows
        return PVTTable(
            pressure=self.pressure[:n],
            bo=self.bo[:n],
            bg=self.bg[:n],
            mu_o=self.mu_o[:n],
            mu_w=self.mu_w[:n],
            mu_g=self.mu_g[:n],
            rso=self.rso[:n],
        )

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "PVTTable":
        if not data:
            return cls()
        return cls(
            pressure=[_f(v) for v in data.get("pressure", PVT_PRESSURE)],
            bo=[_f(v) for v in data.get("bo", PVT_BO)],
            bg=[_f(v) for v in data.get("bg", PVT_BG)],
            mu_o=[_f(v) for v in data.get("mu_o", PVT_MU_O)],
            mu_w=[_f(v, 0.5) for v in data.get("mu_w", [0.5] * len(PVT_PRESSURE))],
            mu_g=[_f(v, 0.02) for v in data.get("mu_g", [0.02] * len(PVT_PRESSURE))],
            rso=[_f(v) for v in data.get("rso", PVT_RSO)],
        )


@dataclass
class WaterSpec:
    bw_ref: float = 1.01
    cw: float = 3.0e-6
    p_ref: float = 3000.0
    mu_w: float = 0.5

    def bw(self, pressure: float) -> float:
        return self.bw_ref / max(1e-12, 1.0 + self.cw * (pressure - self.p_ref))

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "WaterSpec":
        data = data or {}
        return cls(
            bw_ref=max(1e-6, _f(data.get("bw_ref"), 1.01)),
            cw=max(0.0, _f(data.get("cw"), 3e-6)),
            p_ref=_f(data.get("p_ref"), 3000.0),
            mu_w=max(1e-6, _f(data.get("mu_w"), 0.5)),
        )


@dataclass
class CoreySpec:
    swc: float = 0.20
    sor: float = 0.20
    sgc: float = 0.05
    krw_max: float = 0.40
    kro_max: float = 0.90
    krg_max: float = 0.80
    nw: float = 2.0
    no: float = 2.0
    ng: float = 2.0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "CoreySpec":
        data = data or {}
        return cls(
            swc=min(0.95, max(0.0, _f(data.get("swc"), 0.20))),
            sor=min(0.95, max(0.0, _f(data.get("sor"), 0.20))),
            sgc=min(0.95, max(0.0, _f(data.get("sgc"), 0.05))),
            krw_max=min(1.0, max(1e-6, _f(data.get("krw_max"), 0.40))),
            kro_max=min(1.0, max(1e-6, _f(data.get("kro_max"), 0.90))),
            krg_max=min(1.0, max(1e-6, _f(data.get("krg_max"), 0.80))),
            nw=max(0.1, _f(data.get("nw"), 2.0)),
            no=max(0.1, _f(data.get("no"), 2.0)),
            ng=max(0.1, _f(data.get("ng"), 2.0)),
        )


@dataclass
class WellSpec:
    name: str = "PROD-1"
    i: int = 24
    j: int = 24
    type: str = "production"          # production | injection
    control: str = "oil_rate"         # oil_rate | bhp | rate_bhp
    rate: float = 500.0               # STB/day for oil/water, scf/day for gas injection
    bhp: float = 1000.0               # psia
    inject_phase: str = "water"       # water | gas
    rw: float = 0.25                  # ft
    skin: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "WellSpec":
        data = data or {}
        return cls(
            name=str(data.get("name", "PROD-1")),
            i=_i(data.get("i"), 24),
            j=_i(data.get("j"), 24),
            type=str(data.get("type", "production")),
            control=str(data.get("control", "oil_rate")),
            rate=_f(data.get("rate"), 500.0),
            bhp=_f(data.get("bhp"), 1000.0),
            inject_phase=str(data.get("inject_phase", "water")),
            rw=max(1e-4, _f(data.get("rw"), 0.25)),
            skin=_f(data.get("skin"), 0.0),
        )


@dataclass
class SolverSpec:
    t_end: float = 60.0
    dt0: float = 1.0
    dt_min: float = 0.01
    dt_max: float = 10.0
    growth: float = 1.5
    cut: float = 0.5
    max_retries: int = 6
    max_newton: int = 30
    tol: float = 1e-7
    ptol: float = 1e-3
    stol: float = 1e-4
    method: str = "newton"            # newton | quasi
    jac_refresh: int = 1
    damping_p: float = 1.0
    damping_s: float = 1.0
    max_dp: float = 500.0
    max_ds: float = 0.10
    perturb_p: float = 1.0
    perturb_s: float = 1e-5
    linear_solver: str = "direct"     # direct | bicgstab
    linear_tol: float = 1e-8
    max_linear_iter: int = 2000
    output_every: int = 1

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict | None) -> "SolverSpec":
        data = data or {}
        d = cls()
        return cls(
            t_end=max(0.01, _f(data.get("t_end"), d.t_end)),
            dt0=max(1e-6, _f(data.get("dt0"), d.dt0)),
            dt_min=max(1e-6, _f(data.get("dt_min"), d.dt_min)),
            dt_max=max(1e-6, _f(data.get("dt_max"), d.dt_max)),
            growth=max(1.0, _f(data.get("growth"), d.growth)),
            cut=min(0.999, max(0.01, _f(data.get("cut"), d.cut))),
            max_retries=max(0, _i(data.get("max_retries"), d.max_retries)),
            max_newton=max(1, _i(data.get("max_newton"), d.max_newton)),
            tol=max(1e-12, _f(data.get("tol"), d.tol)),
            ptol=max(1e-9, _f(data.get("ptol"), d.ptol)),
            stol=max(1e-9, _f(data.get("stol"), d.stol)),
            method=str(data.get("method", d.method)),
            jac_refresh=max(1, _i(data.get("jac_refresh"), d.jac_refresh)),
            damping_p=min(1.0, max(0.05, _f(data.get("damping_p"), d.damping_p))),
            damping_s=min(1.0, max(0.05, _f(data.get("damping_s"), d.damping_s))),
            max_dp=max(1e-3, _f(data.get("max_dp"), d.max_dp)),
            max_ds=min(1.0, max(1e-6, _f(data.get("max_ds"), d.max_ds))),
            perturb_p=max(1e-6, _f(data.get("perturb_p"), d.perturb_p)),
            perturb_s=max(1e-9, _f(data.get("perturb_s"), d.perturb_s)),
            linear_solver=str(data.get("linear_solver", d.linear_solver)),
            linear_tol=max(1e-14, _f(data.get("linear_tol"), d.linear_tol)),
            max_linear_iter=max(10, _i(data.get("max_linear_iter"), d.max_linear_iter)),
            output_every=max(1, _i(data.get("output_every"), d.output_every)),
        )


@dataclass
class Project:
    name: str = "SPE-1 Black Oil"
    description: str = "50 x 50 x 1 black-oil model with one central producer."
    grid: GridSpec = field(default_factory=GridSpec)
    initial: InitialState = field(default_factory=InitialState)
    pvt: PVTTable = field(default_factory=PVTTable)
    water: WaterSpec = field(default_factory=WaterSpec)
    corey: CoreySpec = field(default_factory=CoreySpec)
    wells: list[WellSpec] = field(default_factory=lambda: [WellSpec(i=24, j=24)])
    solver: SolverSpec = field(default_factory=SolverSpec)

    def __post_init__(self) -> None:
        if not self.wells:
            self.wells = [WellSpec(i=(self.grid.nx - 1) // 2, j=(self.grid.ny - 1) // 2)]

    def center_cell(self) -> tuple[int, int]:
        return (max(0, (self.grid.nx - 1) // 2), max(0, (self.grid.ny - 1) // 2))

    def ensure_wells_inside_grid(self) -> None:
        cx, cy = self.center_cell()
        for well in self.wells:
            well.i = min(max(0, well.i), self.grid.nx - 1)
            well.j = min(max(0, well.j), self.grid.ny - 1)
        if not self.wells:
            self.wells.append(WellSpec(i=cx, j=cy))

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "grid": self.grid.to_dict(),
            "initial": self.initial.to_dict(),
            "pvt": self.pvt.to_dict(),
            "water": self.water.to_dict(),
            "corey": self.corey.to_dict(),
            "wells": [w.to_dict() for w in self.wells],
            "solver": self.solver.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "Project":
        data = data or {}
        p = cls(
            name=str(data.get("name", "SPE-1 Black Oil")),
            description=str(data.get("description", "")),
            grid=GridSpec.from_dict(data.get("grid")),
            initial=InitialState.from_dict(data.get("initial")),
            pvt=PVTTable.from_dict(data.get("pvt")),
            water=WaterSpec.from_dict(data.get("water")),
            corey=CoreySpec.from_dict(data.get("corey")),
            wells=[WellSpec.from_dict(w) for w in data.get("wells", [])] or [WellSpec()],
            solver=SolverSpec.from_dict(data.get("solver")),
        )
        if not data.get("wells"):
            cx, cy = p.center_cell()
            p.wells = [WellSpec(i=cx, j=cy)]
        p.ensure_wells_inside_grid()
        return p


def default_project() -> Project:
    p = Project()
    cx, cy = p.center_cell()
    p.wells = [WellSpec(i=cx, j=cy, name="PROD-1", type="production", control="oil_rate", rate=500.0)]
    return p
