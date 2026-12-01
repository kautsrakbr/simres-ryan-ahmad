"""Hand-drawn line icons, rendered with QPainter so the rail stays consistent."""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _pen(color: str, width: float = 1.35) -> QPen:
    pen = QPen(QColor(color))
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def make_icon(name: str, color: str = "#A3A7AE", size: int = 18) -> QIcon:
    scale = 2
    pix = QPixmap(size * scale, size * scale)
    pix.setDevicePixelRatio(float(scale))
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(scale, scale)
    p.setPen(_pen(color))
    p.setBrush(Qt.BrushStyle.NoBrush)
    s = float(size)
    c = s / 2.0

    if name == "overview":
        p.drawRoundedRect(QRectF(3, 3, s - 6, s - 6), 2.0, 2.0)
        p.drawLine(QPointF(3, 7.2), QPointF(s - 3, 7.2))
        p.drawLine(QPointF(7.2, 7.2), QPointF(7.2, s - 3))
    elif name == "grid":
        for t in (5.0, 9.0, 13.0):
            p.drawLine(QPointF(3, t), QPointF(s - 3, t))
        for t in (5.0, 9.0, 13.0):
            p.drawLine(QPointF(t, 3), QPointF(t, s - 3))
    elif name == "initial":
        path = QPainterPath(QPointF(c, 2.6))
        path.cubicTo(QPointF(c + 5.4, 8.2), QPointF(s - 3, 10.2), QPointF(s - 3, 12.0))
        path.cubicTo(QPointF(s - 3, 15.0), QPointF(13.4, s - 2.2), QPointF(c, s - 2.2))
        path.cubicTo(QPointF(4.6, s - 2.2), QPointF(3, 15.0), QPointF(3, 12.0))
        path.cubicTo(QPointF(3, 10.2), QPointF(c - 5.4, 8.2), QPointF(c, 2.6))
        p.drawPath(path)
    elif name == "pvt":
        path = QPainterPath(QPointF(7, 2.6))
        path.lineTo(7, 7.2)
        path.lineTo(3.4, 14.2)
        path.cubicTo(QPointF(2.4, 16.2), QPointF(4.0, 16.4), QPointF(5.6, 16.4))
        path.lineTo(12.4, 16.4)
        path.cubicTo(QPointF(14.0, 16.4), QPointF(15.6, 16.2), QPointF(14.6, 14.2))
        path.lineTo(11, 7.2)
        path.lineTo(11, 2.6)
        p.drawPath(path)
        p.drawLine(QPointF(6.0, 2.6), QPointF(12.0, 2.6))
        p.drawLine(QPointF(5.0, 12.6), QPointF(13.0, 12.6))
    elif name == "rock":
        path = QPainterPath(QPointF(3, 13.6))
        path.cubicTo(QPointF(5.2, 6.2), QPointF(7.0, 6.2), QPointF(8.4, 10.8))
        path.cubicTo(QPointF(9.8, 15.0), QPointF(11.4, 15.0), QPointF(13.2, 8.6))
        path.cubicTo(QPointF(13.9, 6.0), QPointF(14.5, 5.4), QPointF(15.0, 5.4))
        p.drawPath(path)
    elif name == "wells":
        p.drawLine(QPointF(c, 2.4), QPointF(c, s - 2.4))
        p.drawLine(QPointF(c - 4.4, 5.0), QPointF(c + 4.4, 5.0))
        p.drawLine(QPointF(c - 3.2, 5.0), QPointF(c, 9.4))
        p.drawLine(QPointF(c + 3.2, 5.0), QPointF(c, 9.4))
        p.drawLine(QPointF(c - 2.6, s - 3.0), QPointF(c, s - 1.2))
        p.drawLine(QPointF(c + 2.6, s - 3.0), QPointF(c, s - 1.2))
    elif name == "numerics":
        nodes = [QPointF(4.2, 12.8), QPointF(4.2, 5.2), QPointF(c, 9.0), QPointF(s - 4.0, 4.4), QPointF(s - 4.0, 13.6)]
        p.drawLine(nodes[0], nodes[2])
        p.drawLine(nodes[1], nodes[2])
        p.drawLine(nodes[2], nodes[3])
        p.drawLine(nodes[2], nodes[4])
        p.setBrush(QColor(color))
        for n in nodes:
            p.drawEllipse(n, 1.25, 1.25)
        p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "run":
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        path = QPainterPath(QPointF(6.2, 3.6))
        path.lineTo(15.0, 9.0)
        path.lineTo(6.2, 14.4)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "stop":
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(5.2, 5.2, 7.6, 7.6), 1.2, 1.2)
    elif name == "results":
        pts = [QPointF(c, 2.4), QPointF(s - 3.2, 5.8), QPointF(s - 3.2, 12.2), QPointF(c, 15.6), QPointF(3.2, 12.2), QPointF(3.2, 5.8)]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            p.drawLine(a, b)
        p.drawLine(pts[0], pts[3])
        p.drawLine(pts[1], QPointF(c, 9.0))
        p.drawLine(pts[5], QPointF(c, 9.0))
        p.drawLine(pts[4], QPointF(c, 9.0))
    elif name == "production":
        p.drawLine(QPointF(3, 3), QPointF(3, s - 3))
        p.drawLine(QPointF(3, s - 3), QPointF(s - 3, s - 3))
        path = QPainterPath(QPointF(4.6, 12.4))
        path.lineTo(7.4, 9.0)
        path.lineTo(9.8, 10.6)
        path.lineTo(13.8, 5.4)
        p.drawPath(path)
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(13.8, 5.4), 1.3, 1.3)
        p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "validation":
        p.drawEllipse(QPointF(c, c), s / 2 - 2.0, s / 2 - 2.0)
        p.drawLine(QPointF(6.0, 9.2), QPointF(8.2, 11.4))
        p.drawLine(QPointF(8.2, 11.4), QPointF(12.4, 6.6))
    elif name == "guide":
        path = QPainterPath(QPointF(3.2, 4.0))
        path.cubicTo(QPointF(5.4, 2.8), QPointF(7.4, 2.8), QPointF(c, 4.4))
        path.cubicTo(QPointF(10.6, 2.8), QPointF(12.6, 2.8), QPointF(s - 3.2, 4.0))
        path.lineTo(QPointF(s - 3.2, 14.4))
        path.cubicTo(QPointF(12.6, 13.2), QPointF(10.6, 13.2), QPointF(c, 14.8))
        path.cubicTo(QPointF(7.4, 13.2), QPointF(5.4, 13.2), QPointF(3.2, 14.4))
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(c, 4.4), QPointF(c, 14.8))
    elif name == "save":
        p.drawRoundedRect(QRectF(3.2, 3.2, s - 6.4, s - 6.4), 1.6, 1.6)
        p.drawRect(QRectF(5.6, 3.2, 6.8, 4.2))
        p.drawRect(QRectF(5.6, 11.2, 6.8, 4.2))
    elif name == "open":
        path = QPainterPath(QPointF(3.0, 6.0))
        path.lineTo(3.0, 14.0)
        path.lineTo(15.0, 14.0)
        path.lineTo(15.0, 6.6)
        path.lineTo(8.8, 6.6)
        path.lineTo(7.6, 4.6)
        path.lineTo(3.0, 4.6)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "plus":
        p.drawLine(QPointF(c, 4.4), QPointF(c, s - 4.4))
        p.drawLine(QPointF(4.4, c), QPointF(s - 4.4, c))
    elif name == "minus":
        p.drawLine(QPointF(4.4, c), QPointF(s - 4.4, c))
    elif name == "reset":
        path = QPainterPath()
        path.arcMoveTo(QRectF(4.0, 4.0, 10.0, 10.0), 40)
        path.arcTo(QRectF(4.0, 4.0, 10.0, 10.0), 40, 285)
        p.drawPath(path)
        p.drawLine(QPointF(12.8, 3.0), QPointF(13.3, 5.8))
        p.drawLine(QPointF(13.3, 5.8), QPointF(10.5, 6.2))
    elif name == "camera":
        p.drawRoundedRect(QRectF(3.0, 5.4, s - 6, s - 8.4), 1.8, 1.8)
        p.drawEllipse(QPointF(c, 10.2), 3.1, 3.1)
        p.drawLine(QPointF(6.4, 5.4), QPointF(7.4, 3.6))
        p.drawLine(QPointF(7.4, 3.6), QPointF(10.8, 3.6))
        p.drawLine(QPointF(10.8, 3.6), QPointF(11.7, 5.4))
    elif name == "layers":
        p.drawLine(QPointF(c, 3.2), QPointF(s - 3.2, 6.4))
        p.drawLine(QPointF(s - 3.2, 6.4), QPointF(c, 9.6))
        p.drawLine(QPointF(c, 9.6), QPointF(3.2, 6.4))
        p.drawLine(QPointF(3.2, 6.4), QPointF(c, 3.2))
        p.drawLine(QPointF(3.2, 10.2), QPointF(c, 13.4))
        p.drawLine(QPointF(c, 13.4), QPointF(s - 3.2, 10.2))
    elif name == "play":
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        path = QPainterPath(QPointF(6.4, 4.4))
        path.lineTo(14.0, 9.0)
        path.lineTo(6.4, 13.6)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "pause":
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(5.8, 4.6, 2.2, 9.0), 0.8, 0.8)
        p.drawRoundedRect(QRectF(10.6, 4.6, 2.2, 9.0), 0.8, 0.8)
    elif name == "cube":
        pts = [QPointF(c, 2.6), QPointF(s - 3.4, 5.6), QPointF(s - 3.4, 12.0), QPointF(c, 15.0), QPointF(3.4, 12.0), QPointF(3.4, 5.6)]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            p.drawLine(a, b)
        p.drawLine(pts[0], QPointF(c, 8.8))
        p.drawLine(pts[1], QPointF(c, 8.8))
        p.drawLine(pts[5], QPointF(c, 8.8))
        p.drawLine(QPointF(3.4, 5.6), QPointF(c, 8.8))
        p.drawLine(QPointF(s - 3.4, 5.6), QPointF(c, 8.8))
    elif name == "warning":
        p.drawLine(QPointF(c, 3.4), QPointF(s - 2.6, s - 3.4))
        p.drawLine(QPointF(s - 2.6, s - 3.4), QPointF(2.6, s - 3.4))
        p.drawLine(QPointF(2.6, s - 3.4), QPointF(c, 3.4))
        p.drawLine(QPointF(c, 7.4), QPointF(c, 11.2))
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(c, 13.2), 0.8, 0.8)
        p.setBrush(Qt.BrushStyle.NoBrush)
    else:
        p.drawEllipse(QPointF(c, c), 5.0, 5.0)
        p.drawEllipse(QPointF(c, c), 1.4, 1.4)

    p.end()
    return QIcon(pix)


def app_icon() -> QIcon:
    scale = 2
    size = 64
    pix = QPixmap(size * scale, size * scale)
    pix.setDevicePixelRatio(float(scale))
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(QColor("#101113"))
    p.setPen(_pen("#34383E", 1.4))
    p.drawRoundedRect(QRectF(2, 2, 60, 60), 12, 12)
    p.setPen(_pen("#E8E2D6", 1.6))
    for t in (20, 32, 44):
        p.drawLine(QPointF(14, t), QPointF(50, t))
    for t in (20, 32, 44):
        p.drawLine(QPointF(t, 14), QPointF(t, 50))
    p.setBrush(QColor("#D6A24C"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(32, 32), 4.5, 4.5)
    p.end()
    return QIcon(pix)
