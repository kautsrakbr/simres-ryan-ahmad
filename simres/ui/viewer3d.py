"""A software-rendered 3D grid viewer.

The reservoir is drawn as a stack of thin plates, one per layer. Only the
top faces and the four outer walls are painted, which keeps a 50 x 50 grid
interactive in pure QPainter without an OpenGL dependency.
"""

from __future__ import annotations

import math
from typing import Optional

import numpy as np
from PyQt6.QtCore import QPoint, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PyQt6.QtWidgets import QToolTip, QWidget

from .theme import (
    ACCENT,
    BG,
    BORDER,
    BORDER_STRONG,
    OIL,
    SURFACE,
    TEXT,
    TEXT_2,
    TEXT_3,
    TEXT_4,
    WATER,
    GAS,
    DANGER,
)


COLORMAPS: dict[str, list[tuple[float, str]]] = {
    "mono": [(0.0, "#181A1D"), (0.45, "#4A4F56"), (0.75, "#A9A398"), (1.0, "#F1EBDD")],
    "pressure": [(0.0, "#10151A"), (0.25, "#25333D"), (0.5, "#5D6B63"), (0.75, "#C09A5D"), (1.0, "#F5E7C4")],
    "oil": [(0.0, "#12100B"), (0.3, "#4A3418"), (0.62, "#A8752E"), (0.85, "#D6A24C"), (1.0, "#F7EBCB")],
    "water": [(0.0, "#0C1218"), (0.3, "#20394F"), (0.62, "#4E76A0"), (0.85, "#8DB3DA"), (1.0, "#E4F1FF")],
    "gas": [(0.0, "#0B1310"), (0.3, "#1E3B32"), (0.62, "#4C7D6C"), (0.85, "#8CBBA8"), (1.0, "#E3F5EC")],
    "residual": [(0.0, "#12100F"), (0.45, "#5A302A"), (0.75, "#B76553"), (1.0, "#F2D8C8")],
    "diverging": [(0.0, "#6E97C7"), (0.5, "#1A1D21"), (1.0, "#D6A24C")],
}


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _lerp_rgb(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def colormap_color(t: float, name: str = "mono", quantize: bool = True) -> QColor:
    stops = COLORMAPS.get(name, COLORMAPS["mono"])
    t = min(1.0, max(0.0, float(t)))
    rgb = _hex_to_rgb(stops[-1][1])
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t0 <= t <= t1:
            local = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            rgb = _lerp_rgb(_hex_to_rgb(c0), _hex_to_rgb(c1), local)
            break
    if quantize:
        rgb = tuple((v // 10) * 10 for v in rgb)
    return QColor(*rgb)


def fmt(value: float, unit: str = "") -> str:
    if not math.isfinite(value):
        return "-"
    a = abs(value)
    if a == 0:
        text = "0"
    elif a >= 10000:
        text = f"{value:,.0f}"
    elif a >= 100:
        text = f"{value:,.1f}"
    elif a >= 1:
        text = f"{value:,.3f}"
    elif a >= 0.001:
        text = f"{value:.4f}"
    else:
        text = f"{value:.2e}"
    return f"{text} {unit}".strip()


class GridViewer3D(QWidget):
    cellClicked = pyqtSignal(int)
    cellHovered = pyqtSignal(int)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(360, 280)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)

        self.nx = 50
        self.ny = 50
        self.nz = 1
        self.wells: list = []

        self.values: Optional[np.ndarray] = None
        self.property_name = "Property"
        self.unit = ""
        self.colormap = "mono"
        self.vmin: Optional[float] = None
        self.vmax: Optional[float] = None

        self.yaw = -37.0
        self.pitch = 54.0
        self.zoom = 1.0
        self.pan = QPointF(0.0, 0.0)
        self.selected_cell = -1
        self.hover_cell = -1
        self.layer = 0
        self.show_all_layers = True
        self.show_grid_lines = True
        self.show_wells = True
        self.placement_mode = False
        self.empty_message = "Set a grid to preview"

        self._drag_button = None
        self._drag_start = QPoint()
        self._drag_moved = False
        self._pan_start = QPointF()
        self._yaw_start = 0.0
        self._pitch_start = 0.0

        self._cell_polys: list[tuple[int, QPolygonF, int]] = []
        self._hover_text = ""
        self._last_size = (0, 0)

    # -- public API -----------------------------------------------------

    def set_grid(self, nx: int, ny: int, nz: int, wells: list | None = None) -> None:
        self.nx = max(1, int(nx))
        self.ny = max(1, int(ny))
        self.nz = max(1, int(nz))
        if wells is not None:
            self.wells = list(wells)
        self.layer = min(self.layer, self.nz - 1)
        self.update()

    def set_values(
        self,
        values: Optional[np.ndarray],
        name: str = "Property",
        unit: str = "",
        colormap: str = "mono",
        vmin: float | None = None,
        vmax: float | None = None,
    ) -> None:
        if values is None:
            self.values = None
        else:
            arr = np.asarray(values, dtype=float).ravel()
            self.values = arr if arr.size == self.nx * self.ny * self.nz else None
        self.property_name = name
        self.unit = unit
        self.colormap = colormap
        self.vmin = vmin
        self.vmax = vmax
        self.update()

    def set_layer(self, layer: int, show_all: bool = True) -> None:
        self.layer = min(max(0, int(layer)), self.nz - 1)
        self.show_all_layers = show_all
        self.update()

    def set_selected_cell(self, cell: int) -> None:
        if cell != self.selected_cell:
            self.selected_cell = int(cell)
            self.update()

    def set_wells(self, wells: list) -> None:
        self.wells = list(wells)
        self.update()

    def set_placement_mode(self, enabled: bool) -> None:
        self.placement_mode = bool(enabled)
        self.setCursor(Qt.CursorShape.CrossCursor if enabled else Qt.CursorShape.OpenHandCursor)

    def reset_view(self) -> None:
        self.yaw = -37.0
        self.pitch = 54.0
        self.zoom = 1.0
        self.pan = QPointF(0.0, 0.0)
        self.update()

    def set_top_view(self, top: bool = True) -> None:
        self.pitch = 89.5 if top else 54.0
        self.yaw = 0.0 if top else -37.0
        self.update()

    # -- projection -----------------------------------------------------

    def _project(self, xs: np.ndarray, ys: np.ndarray, z: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        cy, sy = math.cos(math.radians(self.yaw)), math.sin(math.radians(self.yaw))
        cp, sp = math.cos(math.radians(self.pitch)), math.sin(math.radians(self.pitch))
        cx = self.width() / 2.0 + self.pan.x()
        cyy = self.height() / 2.0 + self.pan.y()
        scale = min(self.width(), self.height()) * 0.82 * self.zoom
        dx = xs - 0.5
        dy = ys - 0.5
        x1 = dx * cy - dy * sy
        y1 = dx * sy + dy * cy
        zc = self._z_center()
        dz = z - zc
        sx = cx + x1 * scale
        syy = cyy + (y1 * sp - dz * cp) * scale
        depth = y1 * cp + dz * sp
        return sx, syy, depth

    def _z_layout(self) -> tuple[float, float, float]:
        if self.nz <= 1:
            return 0.0, 0.065, 0.0
        gap = 0.062
        plate = 0.042
        return 0.02, plate, gap

    def _z_center(self) -> float:
        z0, plate, gap = self._z_layout()
        top = z0 + (self.nz - 1) * gap + plate
        return (z0 + top) / 2.0

    # -- painting -------------------------------------------------------

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor(BG))
        self._draw_backdrop(p)
        if self.nx <= 0 or self.ny <= 0:
            return
        self._cell_polys = []
        z0, plate, gap = self._z_layout()
        layers = range(self.nz) if self.show_all_layers else [min(self.layer, self.nz - 1)]

        layer_list = list(layers)
        layer_depths = []
        for k in layer_list:
            zc = z0 + k * gap + plate / 2.0
            _, _, d = self._project(np.array([0.5]), np.array([0.5]), zc)
            layer_depths.append((float(d[0]), k))
        # Paint the far layer first.
        layer_depths.sort(key=lambda t: -t[0])

        for _, k in layer_depths:
            self._draw_layer(p, k, z0 + k * gap, plate, gap)

        self._draw_wells(p, z0, plate, gap)
        self._draw_hover_marker(p)
        self._draw_overlay(p)
        p.end()

    def _draw_backdrop(self, p: QPainter) -> None:
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor("#17191C"), 1))
        step = 38
        for x in range(0, w, step):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, step):
            p.drawLine(0, y, w, y)

    def _value_range(self) -> tuple[float, float]:
        if self.values is None or self.values.size == 0:
            return 0.0, 1.0
        if self.vmin is not None and self.vmax is not None and self.vmax > self.vmin:
            return float(self.vmin), float(self.vmax)
        lo = float(np.nanmin(self.values))
        hi = float(np.nanmax(self.values))
        if not math.isfinite(lo):
            lo = 0.0
        if not math.isfinite(hi):
            hi = 1.0
        if hi <= lo:
            hi = lo + 1.0
        return lo, hi

    def _cell_color(self, cell: int, k: int) -> QColor:
        if self.values is None:
            ii = cell % self.nx
            jj = (cell // self.nx) % self.ny
            shade = 0.175 + 0.015 * ((ii + jj) % 2)
            return QColor.fromRgbF(shade, shade * 1.01, shade * 1.03)
        lo, hi = self._value_range()
        t = (float(self.values[cell]) - lo) / (hi - lo)
        return colormap_color(t, self.colormap)

    def _draw_layer(self, p: QPainter, k: int, zb: float, plate: float, gap: float) -> None:
        nx, ny = self.nx, self.ny
        i = np.arange(nx * ny) % nx
        j = np.arange(nx * ny) // nx
        x0 = i / nx
        x1 = (i + 1) / nx
        y0 = j / ny
        y1 = (j + 1) / ny
        zt = zb + plate
        base = k * nx * ny

        # Four corners of each top face, projected in one vectorised pass.
        sx0, sy0, d0 = self._project(x0, y0, zt)
        sx1, sy1, d1 = self._project(x1, y0, zt)
        sx2, sy2, d2 = self._project(x1, y1, zt)
        sx3, sy3, d3 = self._project(x0, y1, zt)

        buckets: dict[tuple[int, int, int], QPainterPath] = {}
        grid_path = QPainterPath()
        polys: list[QPolygonF] = []
        for c in range(nx * ny):
            cell = base + c
            if self.values is not None and cell >= self.values.size:
                continue
            poly = QPolygonF([
                QPointF(sx0[c], sy0[c]),
                QPointF(sx1[c], sy1[c]),
                QPointF(sx2[c], sy2[c]),
                QPointF(sx3[c], sy3[c]),
            ])
            polys.append(poly)
            color = self._cell_color(cell, k)
            key = (color.red(), color.green(), color.blue())
            path = buckets.get(key)
            if path is None:
                path = QPainterPath()
                path.setFillRule(Qt.FillRule.WindingFill)
                buckets[key] = path
            path.addPolygon(poly)
            if self.show_grid_lines:
                grid_path.moveTo(poly[0])
                for pt in list(poly)[1:]:
                    grid_path.lineTo(pt)
                grid_path.closeSubpath()
            self._cell_polys.append((cell, poly, k))

        # Outer walls of this plate, darker than the top surface.
        wall = QColor("#1A1D20")
        wall.setAlpha(235)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(wall)
        for side in range(4):
            for c in range(nx if side in (0, 1) else ny):
                if side == 0:
                    idx = c
                elif side == 1:
                    idx = (ny - 1) * nx + c
                elif side == 2:
                    idx = c * nx
                else:
                    idx = c * nx + (nx - 1)
                if idx >= nx * ny:
                    continue
                if side == 0:
                    qx = [x0[idx], x1[idx]]
                    qy = [y0[idx], y0[idx]]
                elif side == 1:
                    qx = [x0[idx], x1[idx]]
                    qy = [y1[idx], y1[idx]]
                elif side == 2:
                    qx = [x0[idx], x0[idx]]
                    qy = [y0[idx], y1[idx]]
                else:
                    qx = [x1[idx], x1[idx]]
                    qy = [y0[idx], y1[idx]]
                pts = []
                for xx, yy in ((qx[0], qy[0]), (qx[1], qy[1])):
                    ux, uy, _ = self._project(np.array([xx]), np.array([yy]), zt)
                    lx, ly, _ = self._project(np.array([xx]), np.array([yy]), zb)
                    pts.append((QPointF(ux[0], uy[0]), QPointF(lx[0], ly[0])))
                poly = QPolygonF([pts[0][0], pts[1][0], pts[1][1], pts[0][1]])
                p.drawPolygon(poly)

        for (r, g, b), path in buckets.items():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(r, g, b))
            p.drawPath(path)

        if self.show_grid_lines and nx * ny <= 6000:
            pen = QPen(QColor(10, 10, 11, 150), 0.55)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(grid_path)

        # Selected cell outline
        if self.selected_cell >= base and self.selected_cell < base + nx * ny:
            idx = self.selected_cell - base
            if idx < len(polys):
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(ACCENT), 2.0))
                p.drawPolygon(polys[idx])
                ctr = polys[idx].boundingRect().center()
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(ACCENT))
                p.drawEllipse(ctr, 2.2, 2.2)

        # Well rings on this layer
        if self.show_wells:
            for w in self.wells:
                wi = int(getattr(w, "i", 0))
                wj = int(getattr(w, "j", 0))
                if not (0 <= wi < nx and 0 <= wj < ny):
                    continue
                wx = (wi + 0.5) / nx
                wy = (wj + 0.5) / ny
                sx, sy, _ = self._project(np.array([wx]), np.array([wy]), zt)
                p.setBrush(QColor(BG))
                p.setPen(QPen(QColor(ACCENT), 1.6))
                p.drawEllipse(QPointF(sx[0], sy[0]), 4.0, 4.0)
                p.setBrush(QColor(ACCENT))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(sx[0], sy[0]), 1.5, 1.5)

    def _draw_wells(self, p: QPainter, z0: float, plate: float, gap: float) -> None:
        if not self.show_wells:
            return
        for w in self.wells:
            wi = int(getattr(w, "i", 0))
            wj = int(getattr(w, "j", 0))
            if not (0 <= wi < self.nx and 0 <= wj < self.ny):
                continue
            wx = (wi + 0.5) / self.nx
            wy = (wj + 0.5) / self.ny
            if self.show_all_layers:
                z_bottom = z0
                z_top = z0 + (self.nz - 1) * gap + plate
            else:
                z_bottom = z0 + self.layer * gap
                z_top = z_bottom + plate
            bx, by, bd = self._project(np.array([wx]), np.array([wy]), z_bottom)
            tx, ty, td = self._project(np.array([wx]), np.array([wy]), z_top + 0.075)
            p.setPen(QPen(QColor(ACCENT), 2.2))
            p.drawLine(QPointF(bx[0], by[0]), QPointF(tx[0], ty[0]))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(ACCENT))
            p.drawEllipse(QPointF(tx[0], ty[0]), 3.0, 3.0)
            f = QFont("Cascadia Mono")
            f.setPixelSize(9)
            p.setFont(f)
            name = str(getattr(w, "name", "well"))
            w_text = QFontMetricsF(f).horizontalAdvance(name) + 8
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(10, 10, 11, 210))
            p.drawRoundedRect(QRectF(tx[0] + 4, ty[0] - 10, w_text, 14), 3, 3)
            p.setPen(QColor(TEXT))
            p.drawText(QPointF(tx[0] + 8, ty[0] + 1), name)

    def _draw_hover_marker(self, p: QPainter) -> None:
        if self.hover_cell < 0:
            return
        for cell, poly, _k in self._cell_polys:
            if cell == self.hover_cell:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(255, 255, 255, 210), 1.2))
                p.drawPolygon(poly)
                break

    def _draw_overlay(self, p: QPainter) -> None:
        p.setBrush(QColor(10, 10, 11, 225))
        p.setPen(QPen(QColor(BORDER), 1))
        p.drawRoundedRect(QRectF(12, 12, 210, 48), 6, 6)
        p.setPen(QColor(TEXT))
        f = QFont("Bahnschrift")
        f.setPixelSize(12)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.drawText(QRectF(22, 18, 190, 18), Qt.AlignmentFlag.AlignLeft, self.property_name)
        f2 = QFont("Cascadia Mono")
        f2.setPixelSize(9)
        p.setFont(f2)
        p.setPen(QColor(TEXT_3))
        layer_text = (f"all {self.nz} layers" if (self.show_all_layers and self.nz > 1) else f"layer {self.layer + 1}/{self.nz}")
        p.drawText(QRectF(22, 37, 190, 16), Qt.AlignmentFlag.AlignLeft, f"{layer_text}   {self.nx} x {self.ny} x {self.nz}")

        if self.values is not None:
            legend_w = 146
            legend_h = 8
            lx = self.width() - legend_w - 22
            ly = 24
            p.setBrush(QColor(10, 10, 11, 228))
            p.setPen(QPen(QColor(BORDER), 1))
            p.drawRoundedRect(QRectF(lx - 10, ly - 8, legend_w + 20, 36), 5, 5)
            lo, hi = self._value_range()
            steps = 72
            for s in range(steps):
                t = s / (steps - 1)
                col = colormap_color(t, self.colormap, quantize=False)
                p.fillRect(QRectF(lx + legend_w * s / steps, ly, legend_w / steps + 1, legend_h), col)
            p.setPen(QPen(QColor(BORDER_STRONG), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(lx, ly, legend_w, legend_h))
            p.setFont(f2)
            p.setPen(QColor(TEXT_2))
            p.drawText(QRectF(lx, ly + legend_h + 2, 100, 14), Qt.AlignmentFlag.AlignLeft, fmt(lo, self.unit))
            p.drawText(QRectF(lx + legend_w - 100, ly + legend_h + 2, 100, 14), Qt.AlignmentFlag.AlignRight, fmt(hi, self.unit))

        f3 = QFont("Cascadia Mono")
        f3.setPixelSize(9)
        p.setFont(f3)
        p.setPen(QColor(TEXT_4))
        hint = "drag orbit   scroll zoom   right-drag pan"
        if self.placement_mode:
            hint = "click a cell to place the well"
        p.drawText(QRectF(14, self.height() - 26, self.width() - 28, 16), Qt.AlignmentFlag.AlignLeft, hint)

        if self.values is None:
            p.setPen(QColor(TEXT_3))
            f4 = QFont("Bahnschrift")
            f4.setPixelSize(12)
            p.setFont(f4)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.empty_message)

    # -- interaction ----------------------------------------------------

    def _hit_test(self, pos: QPointF) -> int:
        for cell, poly, _k in reversed(self._cell_polys):
            if poly.containsPoint(pos, Qt.FillRule.OddEvenFill):
                return cell
        return -1

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_button = Qt.MouseButton.LeftButton
            self._drag_moved = False
            self._drag_start = event.position().toPoint()
            self._yaw_start = self.yaw
            self._pitch_start = self.pitch
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif event.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            self._drag_button = event.button()
            self._drag_moved = False
            self._drag_start = event.position().toPoint()
            self._pan_start = QPointF(self.pan)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        pos = event.position()
        if self._drag_button == Qt.MouseButton.LeftButton:
            delta = pos.toPoint() - self._drag_start
            if abs(delta.x()) + abs(delta.y()) > 2:
                self._drag_moved = True
            self.yaw = self._yaw_start + delta.x() * 0.45
            self.pitch = min(89.5, max(8.0, self._pitch_start - delta.y() * 0.30))
            self.update()
            return
        if self._drag_button in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            delta = pos.toPoint() - self._drag_start
            if abs(delta.x()) + abs(delta.y()) > 2:
                self._drag_moved = True
            self.pan = self._pan_start + QPointF(delta.x(), delta.y())
            self.update()
            return
        cell = self._hit_test(pos)
        if cell != self.hover_cell:
            self.hover_cell = cell
            self.cellHovered.emit(cell)
            self.update()
        if cell >= 0 and self.values is not None and cell < self.values.size:
            text = f"{self.property_name}\n{fmt(float(self.values[cell]), self.unit)}"
            QToolTip.showText(event.globalPosition().toPoint(), text, self)
        else:
            QToolTip.hideText()

    def mouseReleaseEvent(self, event):
        if self._drag_button is None:
            return
        button = self._drag_button
        self._drag_button = None
        self.setCursor(Qt.CursorShape.CrossCursor if self.placement_mode else Qt.CursorShape.OpenHandCursor)
        if button == Qt.MouseButton.LeftButton and not self._drag_moved:
            cell = self._hit_test(event.position())
            if cell >= 0:
                self.selected_cell = cell
                self.cellClicked.emit(cell)
                self.update()

    def wheelEvent(self, event):
        steps = event.angleDelta().y() / 120.0
        factor = 1.12 ** steps
        self.zoom = min(7.0, max(0.35, self.zoom * factor))
        self.update()

    def mouseDoubleClickEvent(self, event):
        self.reset_view()

    def resizeEvent(self, event):
        self.pan = QPointF(0.0, 0.0)
        super().resizeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_R:
            self.reset_view()
        elif event.key() in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self.zoom = min(7.0, self.zoom * 1.15)
            self.update()
        elif event.key() == Qt.Key.Key_Minus:
            self.zoom = max(0.35, self.zoom / 1.15)
            self.update()
        else:
            super().keyPressEvent(event)
