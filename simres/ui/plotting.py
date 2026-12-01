"""pyqtgraph styling helpers shared by the analysis pages."""

from __future__ import annotations

from PyQt6.QtGui import QFont

import pyqtgraph as pg

from .theme import BORDER, SURFACE, TEXT_2, TEXT_3

pg.setConfigOptions(antialias=True, background=SURFACE, foreground=TEXT_2)


def style_plot(plot: pg.PlotWidget, title: str = "", log_y: bool = False, xlabel: str = "", ylabel: str = "") -> None:
    plot.setBackground(SURFACE)
    plot.showGrid(x=False, y=True, alpha=0.12)
    if title:
        plot.setTitle(title, color=TEXT_2, size="10pt")
    if log_y:
        plot.setLogMode(y=True)
    for axis in ("left", "bottom"):
        ax = plot.getAxis(axis)
        ax.setPen(pg.mkPen(BORDER))
        ax.setTextPen(pg.mkPen(TEXT_3))
        ax.setStyle(tickFont=QFont("Cascadia Mono", 7))
        ax.enableAutoSIPrefix(False)
    plot.getAxis("left").setWidth(48)
    plot.getAxis("bottom").setHeight(24)
    if xlabel:
        plot.setLabel("bottom", xlabel, color=TEXT_3, **{"font-size": "9pt"})
    if ylabel:
        plot.setLabel("left", ylabel, color=TEXT_3, **{"font-size": "9pt"})
    plot.setMenuEnabled(False)
    plot.setMouseEnabled(x=False, y=False)


def legend(plot: pg.PlotWidget) -> pg.LegendItem:
    leg = plot.addLegend(offset=(-8, 8), labelTextColor=TEXT_2, brush=None, pen=None)
    return leg
