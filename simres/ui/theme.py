"""Visual system for SIMRES.

A neutral near-black instrument surface, bone text, hairline borders and
muted data colours. No gradients, no glass, no coloured side stripes.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PyQt6.QtWidgets import QApplication

BG = "#0A0A0B"
BG_DEEP = "#070708"
SURFACE = "#101113"
SURFACE_2 = "#15171A"
SURFACE_3 = "#1B1E21"
BORDER = "#24272B"
BORDER_STRONG = "#34383E"
TEXT = "#EDEAE4"
TEXT_2 = "#A3A7AE"
TEXT_3 = "#747981"
TEXT_4 = "#565B62"
ACCENT = "#E8E2D6"
ACCENT_2 = "#BDB6A8"
OIL = "#D6A24C"
WATER = "#6E97C7"
GAS = "#7FAF9C"
SUCCESS = "#9DBF9A"
WARN = "#D9B36A"
DANGER = "#D97A6C"
GRID = "#2E3237"

FONT_UI = "Bahnschrift"
FONT_MONO = "Cascadia Mono"
FONT_FALLBACK = "Segoe UI"

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
ICONS = ASSETS / "icons"


def _asset(name: str) -> str:
    return (ICONS / name).as_posix()


def available_ui_font() -> str:
    families = set(QFontDatabase.families())
    for name in (FONT_UI, "Bahnschrift SemiBold", "Segoe UI Variable", FONT_FALLBACK):
        if name in families:
            return name
    return FONT_FALLBACK


def available_mono_font() -> str:
    families = set(QFontDatabase.families())
    for name in (FONT_MONO, "Cascadia Code", "Consolas"):
        if name in families:
            return name
    return "Courier New"


def ensure_fonts() -> None:
    """Offscreen Qt builds can start with an empty font database; load the
    Windows faces explicitly so the app still renders its intended type."""
    if QFontDatabase.families():
        return
    import os
    for name in ("bahnschrift.ttf", "CascadiaMono.ttf", "segoeui.ttf"):
        path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
        if os.path.exists(path):
            QFontDatabase.addApplicationFont(path)


def apply_theme(app: QApplication) -> None:
    ensure_fonts()
    ui = available_ui_font()
    mono = available_mono_font()
    app.setStyle("Fusion")
    font = QFont(ui)
    font.setPointSizeF(9.5)
    font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    app.setFont(font)

    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(BG))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.Base, QColor(SURFACE))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(SURFACE_2))
    pal.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.Button, QColor(SURFACE_2))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.Highlight, QColor("#2A2E34"))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(SURFACE_2))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(TEXT_3))
    app.setPalette(pal)
    app.setStyleSheet(stylesheet(ui, mono))


def stylesheet(ui: str, mono: str) -> str:
    up = _asset("chevron-up.png")
    down = _asset("chevron-down.png")
    check = _asset("check.png")
    dash = _asset("dash.svg")
    return f"""
    * {{
        outline: none;
    }}
    QWidget {{
        background: transparent;
        color: {TEXT};
        font-family: "{ui}";
        font-size: 13px;
    }}
    QMainWindow, QWidget#Root, QWidget#PageHost, QWidget#Page {{
        background: {BG};
    }}
    QToolTip {{
        background: {SURFACE_2};
        color: {TEXT};
        border: 1px solid {BORDER_STRONG};
        border-radius: 5px;
        padding: 5px 8px;
        font-size: 12px;
    }}

    /* ---------- shell ---------- */
    QFrame#Rail {{
        background: {BG_DEEP};
        border-right: 1px solid {BORDER};
    }}
    QFrame#RailDivider {{
        background: {BORDER};
        max-height: 1px;
        border: none;
    }}
    QFrame#TopBar {{
        background: {BG};
        border-bottom: 1px solid {BORDER};
    }}
    QFrame#Footer {{
        background: {BG};
        border-top: 1px solid {BORDER};
    }}
    QLabel#Wordmark {{
        color: {TEXT};
        font-size: 17px;
        font-weight: 600;
    }}
    QLabel#WordmarkSub {{
        color: {TEXT_3};
        font-family: "{mono}";
        font-size: 9px;
    }}
    QLabel#RailSection {{
        color: {TEXT_4};
        font-family: "{mono}";
        font-size: 9px;
        font-weight: 600;
        padding: 14px 20px 5px 20px;
    }}
    QPushButton#RailItem {{
        background: transparent;
        border: 1px solid transparent;
        border-radius: 6px;
        color: {TEXT_2};
        text-align: left;
        padding: 7px 10px;
        margin: 1px 10px;
        font-size: 13px;
    }}
    QPushButton#RailItem:hover {{
        background: {SURFACE_2};
        color: {TEXT};
    }}
    QPushButton#RailItem:checked {{
        background: {SURFACE_3};
        border: 1px solid {BORDER_STRONG};
        color: {TEXT};
        font-weight: 600;
    }}
    QPushButton#RailCollapse {{
        background: transparent;
        border: 1px solid {BORDER};
        border-radius: 5px;
        color: {TEXT_3};
        font-family: "{mono}";
        font-size: 12px;
        padding: 2px;
    }}
    QPushButton#RailCollapse:hover {{
        background: {SURFACE_2};
        color: {TEXT};
        border-color: {BORDER_STRONG};
    }}
    QFrame#ProjectChip {{
        background: {SURFACE};
        border: 1px solid {BORDER};
        border-radius: 8px;
    }}
    QLabel#ProjectChipName {{
        color: {TEXT};
        font-size: 12px;
        font-weight: 600;
    }}
    QLabel#ProjectChipMeta {{
        color: {TEXT_3};
        font-family: "{mono}";
        font-size: 9px;
    }}
    QLabel#Breadcrumb {{
        color: {TEXT_3};
        font-family: "{mono}";
        font-size: 10px;
    }}
    QLabel#PageTitle {{
        color: {TEXT};
        font-size: 27px;
        font-weight: 300;
    }}
    QLabel#PageSubtitle {{
        color: {TEXT_3};
        font-size: 12px;
    }}
    QLabel#PageKicker {{
        color: {TEXT_4};
        font-family: "{mono}";
        font-size: 9px;
    }}

    /* ---------- panels ---------- */
    QFrame#Panel {{
        background: {SURFACE};
        border: 1px solid {BORDER};
        border-radius: 9px;
    }}
    QFrame#PanelFlat {{
        background: {SURFACE};
        border: 1px solid {BORDER};
        border-radius: 0px;
    }}
    QFrame#SubPanel {{
        background: {SURFACE_2};
        border: 1px solid {BORDER};
        border-radius: 7px;
    }}
    QFrame#Inset {{
        background: {BG_DEEP};
        border: 1px solid {BORDER};
        border-radius: 7px;
    }}
    QLabel#PanelTitle {{
        color: {TEXT};
        font-size: 14px;
        font-weight: 600;
    }}
    QLabel#PanelMeta {{
        color: {TEXT_3};
        font-family: "{mono}";
        font-size: 9px;
    }}
    QLabel#SectionTitle {{
        color: {TEXT_2};
        font-family: "{mono}";
        font-size: 10px;
        font-weight: 600;
    }}
    QLabel#Muted {{
        color: {TEXT_3};
        font-size: 12px;
    }}
    QLabel#Faint {{
        color: {TEXT_4};
        font-size: 11px;
    }}
    QLabel#Mono {{
        color: {TEXT_2};
        font-family: "{mono}";
        font-size: 11px;
    }}
    QLabel#MonoFaint {{
        color: {TEXT_4};
        font-family: "{mono}";
        font-size: 10px;
    }}
    QLabel#Value {{
        color: {TEXT};
        font-family: "{mono}";
        font-size: 12px;
    }}
    QLabel#BigValue {{
        color: {TEXT};
        font-family: "{mono}";
        font-size: 24px;
        font-weight: 500;
    }}
    QLabel#Unit {{
        color: {TEXT_4};
        font-family: "{mono}";
        font-size: 9px;
    }}
    QFrame#HLine {{
        background: {BORDER};
        max-height: 1px;
        border: none;
    }}
    QFrame#VLine {{
        background: {BORDER};
        max-width: 1px;
        border: none;
    }}

    /* ---------- buttons ---------- */
    QPushButton {{
        background: {SURFACE_2};
        border: 1px solid {BORDER_STRONG};
        border-radius: 6px;
        color: {TEXT};
        padding: 6px 13px;
        font-size: 12px;
    }}
    QPushButton:hover {{
        background: {SURFACE_3};
        border-color: #454A52;
    }}
    QPushButton:pressed {{
        background: #20242A;
    }}
    QPushButton:disabled {{
        color: {TEXT_4};
        border-color: {BORDER};
        background: {SURFACE};
    }}
    QPushButton[kind="primary"] {{
        background: {ACCENT};
        border: 1px solid {ACCENT};
        color: {BG_DEEP};
        font-weight: 600;
    }}
    QPushButton[kind="primary"]:hover {{
        background: #F4EFE4;
        border-color: #F4EFE4;
    }}
    QPushButton[kind="primary"]:pressed {{
        background: {ACCENT_2};
        border-color: {ACCENT_2};
    }}
    QPushButton[kind="primary"]:disabled {{
        background: {SURFACE_3};
        color: {TEXT_4};
        border-color: {BORDER};
    }}
    QPushButton[kind="ghost"] {{
        background: transparent;
        border: 1px solid transparent;
        color: {TEXT_2};
    }}
    QPushButton[kind="ghost"]:hover {{
        background: {SURFACE_2};
        color: {TEXT};
    }}
    QPushButton[kind="danger"] {{
        background: transparent;
        border: 1px solid #5A3430;
        color: {DANGER};
    }}
    QPushButton[kind="danger"]:hover {{
        background: #2A1715;
        border-color: {DANGER};
    }}
    QPushButton[kind="micro"] {{
        background: transparent;
        border: 1px solid {BORDER};
        color: {TEXT_3};
        padding: 2px 7px;
        font-family: "{mono}";
        font-size: 10px;
        border-radius: 5px;
    }}
    QPushButton[kind="micro"]:hover {{
        color: {TEXT};
        border-color: {BORDER_STRONG};
    }}


    QPushButton[kind="segment"] {{
        background: transparent;
        border: 1px solid {BORDER};
        border-radius: 5px;
        color: {TEXT_3};
        padding: 5px 11px;
        font-size: 12px;
    }}
    QPushButton[kind="segment"]:hover {{
        color: {TEXT};
        border-color: {BORDER_STRONG};
    }}
    QPushButton[kind="segment"]:checked {{
        background: {SURFACE_3};
        border-color: {BORDER_STRONG};
        color: {TEXT};
        font-weight: 600;
    }}
    QPushButton[kind="segment"]:disabled {{
        color: {TEXT_4};
        border-color: {BORDER};
        background: transparent;
    }}
    QLabel#StatLabel {{
        color: {TEXT_4};
        font-family: "{mono}";
        font-size: 9px;
    }}
    QLabel#StatValue {{
        color: {TEXT};
        font-family: "{mono}";
        font-size: 20px;
    }}
    QLabel#StatNote {{
        color: {TEXT_3};
        font-size: 11px;
    }}

    /* ---------- inputs ---------- */
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
        background: {BG_DEEP};
        border: 1px solid {BORDER};
        border-radius: 5px;
        color: {TEXT};
        padding: 5px 8px;
        min-height: 20px;
        selection-background-color: #343941;
        selection-color: {TEXT};
        font-family: "{mono}";
        font-size: 12px;
    }}
    QLineEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover {{
        border-color: {BORDER_STRONG};
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border-color: #6D7178;
        background: #0B0C0D;
    }}
    QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
        color: {TEXT_4};
        background: {SURFACE};
    }}
    QSpinBox:disabled QLineEdit, QDoubleSpinBox:disabled QLineEdit {{
        color: {TEXT_4};
        background: {SURFACE};
    }}
    QLineEdit[invalid="true"], QDoubleSpinBox[invalid="true"] {{
        border-color: {DANGER};
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button {{
        subcontrol-origin: border;
        subcontrol-position: top right;
        width: 17px;
        border-left: 1px solid {BORDER};
        border-bottom: 1px solid {BORDER};
        border-top-right-radius: 5px;
        background: {SURFACE_2};
    }}
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        subcontrol-origin: border;
        subcontrol-position: bottom right;
        width: 17px;
        border-left: 1px solid {BORDER};
        border-top: 1px solid {BORDER};
        border-bottom-right-radius: 5px;
        background: {SURFACE_2};
    }}
    QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
    QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
        background: {SURFACE_3};
    }}
    QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{
        image: url("{up}");
        width: 8px;
        height: 8px;
    }}
    QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{
        image: url("{down}");
        width: 8px;
        height: 8px;
    }}
    QComboBox::drop-down {{
        border: none;
        width: 22px;
    }}
    QComboBox::down-arrow {{
        image: url("{down}");
        width: 9px;
        height: 9px;
    }}
    QComboBox QAbstractItemView {{
        background: {SURFACE_2};
        border: 1px solid {BORDER_STRONG};
        selection-background-color: {SURFACE_3};
        selection-color: {TEXT};
        color: {TEXT};
        padding: 4px;
        outline: none;
    }}
    QCheckBox {{
        color: {TEXT_2};
        spacing: 7px;
        font-size: 12px;
    }}
    QCheckBox::indicator {{
        width: 14px;
        height: 14px;
        border: 1px solid {BORDER_STRONG};
        border-radius: 3px;
        background: {BG_DEEP};
    }}
    QCheckBox::indicator:hover {{
        border-color: #6D7178;
    }}
    QCheckBox::indicator:checked {{
        background: {ACCENT};
        border-color: {ACCENT};
        image: url("{check}");
    }}
    QRadioButton {{
        color: {TEXT_2};
        spacing: 7px;
    }}

    /* ---------- tabs ---------- */
    QTabWidget::pane {{
        border: none;
        background: transparent;
    }}
    QTabBar {{
        background: transparent;
    }}
    QTabBar::tab {{
        background: transparent;
        color: {TEXT_3};
        border: none;
        border-bottom: 1px solid transparent;
        padding: 8px 14px;
        margin-right: 4px;
        font-size: 12px;
    }}
    QTabBar::tab:hover {{
        color: {TEXT};
    }}
    QTabBar::tab:selected {{
        color: {TEXT};
        border-bottom: 1px solid {TEXT_2};
    }}

    /* ---------- tables ---------- */
    QTableWidget, QTableView {{
        background: {SURFACE};
        alternate-background-color: #121417;
        border: 1px solid {BORDER};
        border-radius: 6px;
        gridline-color: {BORDER};
        color: {TEXT};
        selection-background-color: #2B3036;
        selection-color: {TEXT};
        font-family: "{mono}";
        font-size: 11px;
    }}
    QTableWidget::item, QTableView::item {{
        padding: 4px 6px;
        border: none;
    }}
    QTableWidget::item:selected, QTableView::item:selected {{
        background: #2B3036;
    }}
    QHeaderView::section {{
        background: {SURFACE_2};
        color: {TEXT_3};
        border: none;
        border-right: 1px solid {BORDER};
        border-bottom: 1px solid {BORDER};
        padding: 6px 7px;
        font-family: "{mono}";
        font-size: 9px;
        font-weight: 600;
    }}
    QTableCornerButton::section {{
        background: {SURFACE_2};
        border: none;
    }}

    /* ---------- lists ---------- */
    QListWidget {{
        background: {BG_DEEP};
        border: 1px solid {BORDER};
        border-radius: 6px;
        color: {TEXT_2};
        padding: 4px;
        outline: none;
    }}
    QListWidget::item {{
        padding: 7px 8px;
        border-radius: 4px;
        margin: 1px 0;
    }}
    QListWidget::item:hover {{
        background: {SURFACE_2};
        color: {TEXT};
    }}
    QListWidget::item:selected {{
        background: {SURFACE_3};
        color: {TEXT};
    }}

    /* ---------- scrollbars ---------- */
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 9px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: #30343A;
        border-radius: 3px;
        min-height: 28px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: #484D55;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 9px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: #30343A;
        border-radius: 3px;
        min-width: 28px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: #484D55;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0;
    }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: transparent;
    }}

    /* ---------- sliders ---------- */
    QSlider::groove:horizontal {{
        height: 2px;
        background: {BORDER_STRONG};
        border-radius: 1px;
    }}
    QSlider::sub-page:horizontal {{
        background: {TEXT_2};
        border-radius: 1px;
    }}
    QSlider::handle:horizontal {{
        width: 11px;
        height: 11px;
        margin: -5px 0;
        border-radius: 6px;
        background: {ACCENT};
        border: 1px solid {ACCENT};
    }}
    QSlider::handle:horizontal:hover {{
        background: #FFFFFF;
    }}
    QSlider::groove:vertical {{
        width: 2px;
        background: {BORDER_STRONG};
    }}
    QSlider::handle:vertical {{
        height: 11px;
        width: 11px;
        margin: 0 -5px;
        border-radius: 6px;
        background: {ACCENT};
    }}

    /* ---------- progress ---------- */
    QProgressBar {{
        background: {SURFACE_2};
        border: 1px solid {BORDER};
        border-radius: 4px;
        text-align: center;
        color: {TEXT_2};
        font-family: "{mono}";
        font-size: 9px;
        max-height: 10px;
    }}
    QProgressBar::chunk {{
        background: {ACCENT_2};
        border-radius: 3px;
    }}

    /* ---------- console ---------- */
    QPlainTextEdit#Console {{
        background: {BG_DEEP};
        border: 1px solid {BORDER};
        border-radius: 6px;
        color: #B9BEC6;
        font-family: "{mono}";
        font-size: 11px;
        padding: 8px;
        selection-background-color: #2C3138;
    }}
    QTextBrowser#GuideBody {{
        background: {SURFACE};
        border: 1px solid {BORDER};
        border-radius: 8px;
        color: {TEXT_2};
        padding: 22px 26px;
        font-size: 13px;
        selection-background-color: #2C3138;
    }}

    /* ---------- misc ---------- */
    QLabel#Pill {{
        border-radius: 9px;
        padding: 3px 9px;
        font-family: "{mono}";
        font-size: 9px;
        font-weight: 600;
        border: 1px solid {BORDER_STRONG};
        color: {TEXT_2};
        background: {SURFACE_2};
    }}
    QLabel#Pill[tone="ok"] {{
        color: {SUCCESS};
        border-color: #34463A;
        background: #111814;
    }}
    QLabel#Pill[tone="warn"] {{
        color: {WARN};
        border-color: #4A3E28;
        background: #17140E;
    }}
    QLabel#Pill[tone="bad"] {{
        color: {DANGER};
        border-color: #4A2E2A;
        background: #17100F;
    }}
    QLabel#Pill[tone="accent"] {{
        color: {BG_DEEP};
        background: {ACCENT};
        border-color: {ACCENT};
    }}
    QMenu {{
        background: {SURFACE_2};
        border: 1px solid {BORDER_STRONG};
        color: {TEXT};
        padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 18px;
        border-radius: 4px;
    }}
    QMenu::item:selected {{
        background: {SURFACE_3};
    }}
    QSplitter::handle {{
        background: {BORDER};
    }}
    QSplitter::handle:horizontal {{
        width: 1px;
    }}
    QSplitter::handle:vertical {{
        height: 1px;
    }}
    """
