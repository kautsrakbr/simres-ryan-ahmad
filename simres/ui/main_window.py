"""Main application shell: rail, top bar, page stack and footer."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt, QTimer
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core.io import load_project as load_project_file
from ..core.io import save_project as save_project_file
from ..core.models import default_project
from .icons import app_icon, make_icon
from .pages.guide_page import GuidePage
from .pages.grid_page import GridPage
from .pages.initial_page import InitialPage
from .pages.numerics_page import NumericsPage
from .pages.overview import OverviewPage
from .pages.production_page import ProductionPage
from .pages.pvt_page import PVTPage
from .pages.results_page import ResultsPage
from .pages.rock_page import RockPage
from .pages.run_page import RunPage
from .pages.validation_page import ValidationPage
from .pages.wells_page import WellsPage
from .state import AppState
from .theme import ACCENT, BG, BG_DEEP, BORDER, BORDER_STRONG, TEXT, TEXT_2, TEXT_3, TEXT_4, WARN
from .widgets import Pill, hline, label


NAV = [
    ("MODEL", [
        ("overview", "overview", "Overview"),
        ("grid", "grid", "Grid and rock"),
        ("initial", "initial", "Initial state"),
    ]),
    ("FLUIDS", [
        ("pvt", "pvt", "PVT tables"),
        ("rock", "rock", "Rock-fluid"),
        ("wells", "wells", "Wells"),
    ]),
    ("SOLVER", [
        ("numerics", "numerics", "Numerics"),
        ("run", "run", "Run"),
    ]),
    ("ANALYSIS", [
        ("results", "results", "Field results"),
        ("production", "production", "Production"),
        ("validation", "validation", "Validation"),
    ]),
]


class RailButton(QPushButton):
    def __init__(self, icon_name: str, text: str, parent=None):
        super().__init__(text, parent)
        self.setObjectName("RailItem")
        self.icon_name = icon_name
        self.full_text = text
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(17, 17))
        self.setMinimumHeight(34)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.set_active(False)

    def set_active(self, active: bool) -> None:
        self.setChecked(active)
        color = TEXT if active else TEXT_2
        self.setIcon(make_icon(self.icon_name, color, 17))

    def set_compact(self, compact: bool) -> None:
        self.setText("" if compact else "  " + self.full_text)
        self.setToolTip(self.full_text if compact else "")


class MainWindow(QMainWindow):
    def __init__(self, state: AppState | None = None):
        super().__init__()
        self.state = state or AppState()
        self.setWindowTitle("SIMRES · Black Oil")
        self.setWindowIcon(app_icon())
        self.resize(1440, 900)
        self.setMinimumSize(1180, 760)

        self.pages: dict[str, QWidget] = {}
        self.buttons: dict[str, RailButton] = {}
        self.collapsed = False
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._reset_footer)

        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        root_lay = QHBoxLayout(root)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        self.rail = self._build_rail()
        root_lay.addWidget(self.rail)

        content = QWidget()
        content.setObjectName("Root")
        content_lay = QVBoxLayout(content)
        content_lay.setContentsMargins(0, 0, 0, 0)
        content_lay.setSpacing(0)
        content_lay.addWidget(self._build_topbar())

        self.stack = QStackedWidget()
        self.stack.setObjectName("PageHost")
        content_lay.addWidget(self.stack, 1)
        self._build_pages()
        content_lay.addWidget(self._build_footer())
        root_lay.addWidget(content, 1)

        self._wire()
        self.navigate("overview")
        self.state.projectChanged.connect(self._sync_shell)
        self.state.resultChanged.connect(self._sync_shell)
        self.state.runningChanged.connect(lambda _r: self._sync_shell())
        self.state.message.connect(self.show_toast)
        self._sync_shell()

    # -- rail -----------------------------------------------------------

    def _build_rail(self) -> QFrame:
        rail = QFrame()
        rail.setObjectName("Rail")
        rail.setFixedWidth(236)
        lay = QVBoxLayout(rail)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        brand = QWidget()
        brand_lay = QHBoxLayout(brand)
        brand_lay.setContentsMargins(16, 15, 12, 12)
        brand_lay.setSpacing(9)
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(28, 28))
        logo.setFixedSize(28, 28)
        brand_lay.addWidget(logo)
        self.brand_text = QWidget()
        bt = QVBoxLayout(self.brand_text)
        bt.setContentsMargins(0, 0, 0, 0)
        bt.setSpacing(0)
        self.wordmark = label("SIMRES", "Wordmark")
        self.wordsub = label("BLACK OIL / 3-PHASE", "WordmarkSub")
        bt.addWidget(self.wordmark)
        bt.addWidget(self.wordsub)
        brand_lay.addWidget(self.brand_text, 1)
        self.b_collapse = QPushButton("‹")
        self.b_collapse.setObjectName("RailCollapse")
        self.b_collapse.setFixedSize(24, 24)
        self.b_collapse.setToolTip("Collapse rail")
        self.b_collapse.clicked.connect(self.toggle_rail)
        brand_lay.addWidget(self.b_collapse)
        lay.addWidget(brand)
        lay.addWidget(hline())

        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setStyleSheet("background: transparent;")
        nav_wrap = QWidget()
        nav_wrap.setStyleSheet("background: transparent;")
        self.nav_lay = QVBoxLayout(nav_wrap)
        self.nav_lay.setContentsMargins(0, 4, 0, 8)
        self.nav_lay.setSpacing(0)
        self.section_labels: list[QLabel] = []
        for section, items in NAV:
            sec = label(section, "RailSection")
            self.section_labels.append(sec)
            self.nav_lay.addWidget(sec)
            for key, icon, text in items:
                b = RailButton(icon, text)
                b.clicked.connect(lambda _=False, k=key: self.navigate(k))
                self.nav_lay.addWidget(b)
                self.buttons[key] = b
        self.nav_lay.addStretch(1)
        nav_scroll.setWidget(nav_wrap)
        lay.addWidget(nav_scroll, 1)

        guide = RailButton("guide", "Guide")
        guide.clicked.connect(lambda: self.navigate("guide"))
        self.buttons["guide"] = guide
        lay.addWidget(guide)
        lay.addWidget(hline())

        self.project_chip = QFrame()
        self.project_chip.setObjectName("ProjectChip")
        chip_lay = QVBoxLayout(self.project_chip)
        chip_lay.setContentsMargins(11, 9, 11, 9)
        chip_lay.setSpacing(2)
        self.chip_name = label("", "ProjectChipName")
        self.chip_meta = label("", "ProjectChipMeta")
        chip_lay.addWidget(self.chip_name)
        chip_lay.addWidget(self.chip_meta)
        chip_wrap = QWidget()
        cw = QVBoxLayout(chip_wrap)
        cw.setContentsMargins(10, 8, 10, 10)
        cw.addWidget(self.project_chip)
        self.chip_wrap = chip_wrap
        lay.addWidget(chip_wrap)
        return rail

    def toggle_rail(self) -> None:
        self.collapsed = not self.collapsed
        target = 66 if self.collapsed else 236
        anim = QPropertyAnimation(self.rail, b"maximumWidth", self)
        anim.setDuration(170)
        anim.setStartValue(self.rail.width())
        anim.setEndValue(target)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim2 = QPropertyAnimation(self.rail, b"minimumWidth", self)
        anim2.setDuration(170)
        anim2.setStartValue(self.rail.width())
        anim2.setEndValue(target)
        anim2.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start()
        anim2.start()
        self._rail_anims = (anim, anim2)
        self.brand_text.setVisible(not self.collapsed)
        self.wordmark.setVisible(not self.collapsed)
        self.wordsub.setVisible(not self.collapsed)
        self.chip_wrap.setVisible(not self.collapsed)
        self.b_collapse.setText("›" if self.collapsed else "‹")
        self.b_collapse.setToolTip("Expand rail" if self.collapsed else "Collapse rail")
        for sec in self.section_labels:
            sec.setVisible(not self.collapsed)
        for b in self.buttons.values():
            b.set_compact(self.collapsed)
        if self.collapsed:
            for b in self.buttons.values():
                b.setStyleSheet("padding-left: 6px;")
        else:
            for b in self.buttons.values():
                b.setStyleSheet("")

    # -- top bar --------------------------------------------------------

    def _build_topbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(58)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(22, 0, 18, 0)
        lay.setSpacing(12)
        self.breadcrumb = label("SIMRES / OVERVIEW", "Breadcrumb")
        lay.addWidget(self.breadcrumb)
        lay.addStretch(1)
        self.top_pill = Pill("READY", "ok")
        lay.addWidget(self.top_pill)
        b_validate = QPushButton("Validate")
        b_validate.setProperty("kind", "ghost")
        b_validate.clicked.connect(lambda: self.navigate("validation"))
        lay.addWidget(b_validate)
        b_save = QPushButton("Save")
        b_save.clicked.connect(self.save_project)
        lay.addWidget(b_save)
        self.b_run_top = QPushButton("Run")
        self.b_run_top.setProperty("kind", "primary")
        self.b_run_top.clicked.connect(self.start_run)
        lay.addWidget(self.b_run_top)
        self.menu = QMenu()
        act_new = QAction("New project", self)
        act_new.triggered.connect(self.new_project)
        act_open = QAction("Open project...", self)
        act_open.triggered.connect(self.open_project)
        act_save_as = QAction("Save as...", self)
        act_save_as.triggered.connect(lambda: self.save_project(save_as=True))
        act_rename = QAction("Rename project...", self)
        act_rename.triggered.connect(self.rename_project)
        act_guide = QAction("Open guide", self)
        act_guide.triggered.connect(lambda: self.navigate("guide"))
        for a in (act_new, act_open, act_save_as, act_rename, act_guide):
            self.menu.addAction(a)
        b_more = QToolButton()
        b_more.setText("···")
        b_more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        b_more.setMenu(self.menu)
        b_more.setStyleSheet(
            f"QToolButton {{ background: transparent; border: 1px solid {BORDER}; border-radius: 5px; color: {TEXT_2}; padding: 4px 8px; }}"
            f"QToolButton:hover {{ background: #15171A; color: {TEXT}; }}"
        )
        lay.addWidget(b_more)
        return bar

    # -- footer ---------------------------------------------------------

    def _build_footer(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("Footer")
        bar.setFixedHeight(28)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(18, 0, 18, 0)
        lay.setSpacing(12)
        self.footer_left = label("", "MonoFaint")
        self.footer_msg = label("", "MonoFaint")
        self.footer_right = label("v0.1 · fully implicit", "MonoFaint")
        lay.addWidget(self.footer_left)
        lay.addStretch(1)
        lay.addWidget(self.footer_msg)
        lay.addStretch(1)
        lay.addWidget(self.footer_right)
        self._default_footer = ""
        return bar

    # -- pages ----------------------------------------------------------

    def _build_pages(self) -> None:
        classes = {
            "overview": OverviewPage,
            "grid": GridPage,
            "initial": InitialPage,
            "pvt": PVTPage,
            "rock": RockPage,
            "wells": WellsPage,
            "numerics": NumericsPage,
            "run": RunPage,
            "results": ResultsPage,
            "production": ProductionPage,
            "validation": ValidationPage,
            "guide": GuidePage,
        }
        for key, cls in classes.items():
            page = cls(self.state)
            page.navigate.connect(self.navigate)
            self.pages[key] = page
            self.stack.addWidget(page)

    def _wire(self) -> None:
        for keys, slot in (
            ("F5", self.start_run),
            ("Ctrl+R", self.start_run),
            ("Ctrl+S", self.save_project),
            ("Ctrl+O", self.open_project),
            ("Ctrl+N", self.new_project),
        ):
            sc = QShortcut(QKeySequence(keys), self)
            sc.activated.connect(slot)

    def navigate(self, key: str) -> None:
        if key not in self.pages:
            return
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        for k, b in self.buttons.items():
            b.set_active(k == key)
        section = "WORKSPACE"
        for sec, items in NAV:
            if any(k == key for k, _i, _t in items):
                section = sec
                break
        title = key.replace("_", " ").title()
        for k, _i, t in [x for _s, items in NAV for x in items] + [("guide", "guide", "Guide")]:
            if k == key:
                title = t
        self.breadcrumb.setText(f"SIMRES / {section} / {title.upper()}")
        if hasattr(page, "on_show"):
            page.on_show()
        if hasattr(page, "refresh") and key not in ("run", "results", "production", "validation"):
            page.refresh()

    # -- actions --------------------------------------------------------

    def start_run(self) -> None:
        self.navigate("run")
        page = self.pages.get("run")
        if page is not None:
            page.start_run()

    def save_project(self, save_as: bool = False) -> None:
        path = self.state.project_path
        if save_as or path is None:
            path_str, _ = QFileDialog.getSaveFileName(self, "Save project", str(path or "simres_project.json"), "SIMRES project (*.json);;All files (*)")
            if not path_str:
                return
            path = Path(path_str)
        try:
            save_project_file(self.state.project, path)
            self.state.project_path = path
            self.state.dirty = False
            self.show_toast(f"Project saved to {path.name}.", "ok")
            self._sync_shell()
        except Exception as exc:
            QMessageBox.critical(self, "Save failed", str(exc))

    def open_project(self) -> None:
        if self.state.running:
            QMessageBox.information(self, "Run in progress", "Stop the run before opening another project.")
            return
        path_str, _ = QFileDialog.getOpenFileName(self, "Open project", "", "SIMRES project (*.json);;All files (*)")
        if not path_str:
            return
        try:
            project = load_project_file(path_str)
        except Exception as exc:
            QMessageBox.critical(self, "Open failed", str(exc))
            return
        self.state.set_project(project, Path(path_str))
        self.navigate("overview")
        self.show_toast(f"Opened {Path(path_str).name}.", "ok")

    def new_project(self) -> None:
        if self.state.running:
            QMessageBox.information(self, "Run in progress", "Stop the run before creating a new project.")
            return
        if self.state.dirty:
            answer = QMessageBox.question(
                self,
                "Discard changes?",
                "The current model has unsaved changes. Create a new project anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.state.set_project(default_project(), None)
        self.navigate("grid")
        self.show_toast("New 50 x 50 project created.", "ok")

    def rename_project(self) -> None:
        text, ok = QInputDialog.getText(self, "Rename project", "Project name", text=self.state.project.name)
        if ok and text.strip():
            self.state.project.name = text.strip()
            self.state.notify_project_changed()
            self._sync_shell()

    def show_toast(self, text: str, tone: str = "info") -> None:
        self.footer_msg.setText(text)
        color = {"ok": "#9DBF9A", "bad": "#D97A6C", "warn": "#D9B36A"}.get(tone, TEXT_3)
        self.footer_msg.setStyleSheet(f"color: {color};")
        self._toast_timer.start(5000)

    def _reset_footer(self) -> None:
        self.footer_msg.setText(self._default_footer)
        self.footer_msg.setStyleSheet(f"color: {TEXT_4};")

    def _sync_shell(self) -> None:
        p = self.state.project
        g = p.grid
        self.chip_name.setText(p.name if len(p.name) <= 24 else p.name[:22] + "…")
        self.chip_meta.setText(f"{g.nx} x {g.ny} x {g.nz}  ·  {g.n_cells:,} cells")
        self._default_footer = "backward Euler  ·  upstream mobility  ·  no gravity"
        if not self.footer_msg.text():
            self.footer_msg.setText(self._default_footer)
        self.footer_left.setText(
            f"{g.nx} x {g.ny} x {g.nz}   ·   {g.n_cells:,} cells   ·   {g.n_unknowns:,} unknowns"
        )
        if self.state.running:
            self.top_pill.setText("RUNNING")
            self.top_pill.set_tone("warn")
            self.b_run_top.setEnabled(False)
        elif self.state.result_stale:
            self.top_pill.setText("STALE")
            self.top_pill.set_tone("warn")
            self.b_run_top.setEnabled(True)
        elif self.state.result is not None and self.state.result.status == "completed":
            self.top_pill.setText("SOLVED")
            self.top_pill.set_tone("ok")
            self.b_run_top.setEnabled(True)
        elif self.state.dirty:
            self.top_pill.setText("EDITED")
            self.top_pill.set_tone("warn")
            self.b_run_top.setEnabled(True)
        else:
            self.top_pill.setText("READY")
            self.top_pill.set_tone("ok")
            self.b_run_top.setEnabled(True)
        self.footer_right.setText(f"v0.1  ·  {'DIRTY' if self.state.dirty else 'CLEAN'}  ·  {len(p.wells)} well(s)")

    def closeEvent(self, event):
        if self.state.running:
            answer = QMessageBox.question(
                self,
                "Run in progress",
                "A simulation is running. Stop it and close the application?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            page = self.pages.get("run")
            if page is not None:
                page.stop_run()
                if page.worker is not None and not page.worker.wait(15000):
                    QMessageBox.warning(self, "Run still active", "The solver did not stop in time. Close the application again after it stops.")
                    event.ignore()
                    return
        if self.state.dirty:
            answer = QMessageBox.question(
                self,
                "Unsaved model",
                "Save the current project before closing?",
                QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if answer == QMessageBox.StandardButton.Save:
                self.save_project()
        event.accept()
