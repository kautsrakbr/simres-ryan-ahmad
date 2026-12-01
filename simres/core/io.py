"""Project persistence and result export."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from .models import Project, PVTTable


FORMAT = "simres-blackoil"
VERSION = 1


def save_project(project: Project, path: str | Path) -> Path:
    path = Path(path)
    payload = {"format": FORMAT, "version": VERSION, "project": project.to_dict()}
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def load_project(path: str | Path) -> Project:
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "project" in data:
        data = data["project"]
    return Project.from_dict(data)


def export_history_csv(result, path: str | Path) -> Path:
    path = Path(path)
    fields = list(result.history[0].__dataclass_fields__.keys()) if result.history else []
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(fields)
        for row in result.history:
            writer.writerow([getattr(row, f) for f in fields])
    return path


def export_snapshot_csv(result, index: int, path: str | Path) -> Path:
    path = Path(path)
    if not result.snapshots:
        raise ValueError("Belum ada snapshot hasil.")
    snap = result.snapshots[max(0, min(index, len(result.snapshots) - 1))]
    grid = result.grid
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["cell", "i", "j", "k", "time_days", "pressure_psia", "so", "sw", "sg", "qo_stb_day", "qw_stb_day", "qg_scf_day"])
        for m in range(grid.n):
            writer.writerow([
                m + 1, int(grid.i[m]) + 1, int(grid.j[m]) + 1, int(grid.k[m]) + 1,
                f"{snap.time:.8g}", f"{snap.pressure[m]:.10g}",
                f"{snap.so[m]:.10g}", f"{snap.sw[m]:.10g}", f"{snap.sg[m]:.10g}",
                f"{snap.q_o[m]:.10g}", f"{snap.q_w[m]:.10g}", f"{snap.q_g[m]:.10g}",
            ])
    return path


def export_pvt_csv(table: PVTTable, path: str | Path) -> Path:
    path = Path(path)
    t = table.truncated()
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["p_psia", "Bo_rb_per_STB", "Bg_rb_per_scf", "muo_cp", "muw_cp", "mug_cp", "Rso_scf_per_STB"])
        for row in zip(t.pressure, t.bo, t.bg, t.mu_o, t.mu_w, t.mu_g, t.rso):
            writer.writerow(row)
    return path


def import_pvt_csv(path: str | Path) -> PVTTable:
    path = Path(path)
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        rows = [r for r in reader if r and any(c.strip() for c in r)]
    if not rows:
        raise ValueError("CSV kosong.")
    header = [c.strip().lower() for c in rows[0]]
    data_rows = rows[1:] if any(not _is_number(c) for c in header) else rows
    table = PVTTable(pressure=[], bo=[], bg=[], mu_o=[], mu_w=[], mu_g=[], rso=[])
    for r in data_rows:
        vals = []
        for c in r[:7]:
            try:
                vals.append(float(str(c).strip()))
            except ValueError:
                vals.append(0.0)
        while len(vals) < 7:
            vals.append(0.0)
        table.pressure.append(vals[0])
        table.bo.append(vals[1])
        table.bg.append(vals[2])
        table.mu_o.append(vals[3])
        table.mu_w.append(vals[4])
        table.mu_g.append(vals[5])
        table.rso.append(vals[6])
    if len(table.pressure) < 2:
        raise ValueError("CSV PVT butuh minimal dua baris data.")
    return table


def _is_number(text: str) -> bool:
    try:
        float(text)
        return True
    except ValueError:
        return False
