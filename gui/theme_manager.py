"""
theme_manager.py - Theme presets and persistence for the AnalyticsQL IDE.
"""
import os
import configparser

CONFIG_DIR = "config"
CONFIG_FILE = os.path.join(CONFIG_DIR, "theme.cfg")


def _build_theme(p: dict) -> str:
    return f"""
        QMainWindow {{
            background-color: {p["window_bg"]};
        }}

        QWidget {{
            color: {p["text"]};
            font-family: "Segoe UI";
            font-size: 13px;
            background: transparent;
        }}

        QMenuBar {{
            background: {p["panel_bg"]};
            color: {p["text"]};
            border: 1px solid {p["border"]};
            border-radius: 8px;
            padding: 3px;
            margin: 4px;
        }}
        QMenuBar::item {{
            padding: 6px 10px;
            border-radius: 6px;
        }}
        QMenuBar::item:selected {{
            background: {p["hover"]};
        }}
        QMenu {{
            background: {p["panel_bg"]};
            color: {p["text"]};
            border: 1px solid {p["border"]};
            padding: 4px;
        }}
        QMenu::item:selected {{
            background: {p["accent"]};
            color: {p["accent_text"]};
        }}

        QToolBar {{
            background: {p["panel_bg"]};
            border: 1px solid {p["border"]};
            border-radius: 10px;
            margin: 4px;
            spacing: 8px;
            padding: 6px;
        }}

        QPlainTextEdit, QTextEdit, QLineEdit, QTreeWidget, QListWidget, QTableWidget, QComboBox {{
            background: {p["input_bg"]};
            color: {p["text"]};
            border: 1px solid {p["border"]};
            border-radius: 8px;
            padding: 6px;
        }}
        QPlainTextEdit, QTextEdit {{
            selection-background-color: {p["selection"]};
            font-family: "Consolas";
            font-size: 13px;
        }}
        QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QTreeWidget:focus, QListWidget:focus, QTableWidget:focus, QComboBox:focus {{
            border: 1px solid {p["accent"]};
        }}
        QComboBox::drop-down {{
            border: none;
            width: 18px;
        }}

        QPushButton {{
            background: {p["button_bg"]};
            color: {p["button_text"]};
            border: 1px solid {p["button_border"]};
            border-radius: 8px;
            padding: 7px 14px;
            font-weight: 600;
        }}
        QPushButton:hover {{
            background: {p["button_hover"]};
        }}
        QPushButton:pressed {{
            background: {p["button_pressed"]};
        }}
        QPushButton#toolbarRunBtn {{
            background: {p["accent"]};
            color: {p["accent_text"]};
            border-color: {p["accent"]};
            padding: 8px 16px;
        }}
        QPushButton#toolbarRunBtn:hover {{
            background: {p["accent_hover"]};
        }}

        QHeaderView::section {{
            background: {p["panel_bg"]};
            color: {p["muted_text"]};
            border: 1px solid {p["border"]};
            padding: 6px;
            font-weight: 600;
        }}
        QTableWidget {{
            gridline-color: {p["grid"]};
            alternate-background-color: {p["alt_row"]};
        }}
        QTableWidget::item:selected, QListWidget::item:selected, QTreeWidget::item:selected {{
            background: {p["selection"]};
            color: {p["text"]};
        }}

        QTabWidget::pane {{
            border: 1px solid {p["border"]};
            border-radius: 10px;
            background: {p["panel_bg"]};
            margin-top: 4px;
        }}
        QTabBar::tab {{
            background: {p["tab_bg"]};
            color: {p["muted_text"]};
            border: 1px solid {p["border"]};
            border-bottom: none;
            border-top-left-radius: 8px;
            border-top-right-radius: 8px;
            padding: 8px 14px;
            margin-right: 4px;
        }}
        QTabBar::tab:selected {{
            color: {p["text"]};
            background: {p["tab_selected_bg"]};
            border-color: {p["accent"]};
        }}
        QTabBar::tab:hover {{
            background: {p["hover"]};
            color: {p["text"]};
        }}

        QSplitter::handle {{
            background: {p["splitter"]};
            width: 4px;
            height: 4px;
        }}
        QSplitter::handle:hover {{
            background: {p["accent"]};
        }}

        QStatusBar {{
            background: {p["status_bg"]};
            color: {p["status_text"]};
            border-top: 1px solid {p["border"]};
        }}

        QProgressBar {{
            background: {p["input_bg"]};
            color: {p["text"]};
            border: 1px solid {p["border"]};
            border-radius: 7px;
            text-align: center;
        }}
        QProgressBar::chunk {{
            background: {p["accent"]};
            border-radius: 6px;
        }}

        QScrollBar:vertical {{
            background: {p["panel_bg"]};
            width: 12px;
            border: none;
            margin: 0;
        }}
        QScrollBar::handle:vertical {{
            background: {p["scroll"]};
            border-radius: 6px;
            min-height: 22px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {p["accent"]};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QScrollBar:horizontal {{
            background: {p["panel_bg"]};
            height: 12px;
            border: none;
            margin: 0;
        }}
        QScrollBar::handle:horizontal {{
            background: {p["scroll"]};
            border-radius: 6px;
            min-width: 22px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background: {p["accent"]};
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0;
        }}
    """


THEMES = {
    "Dark": _build_theme(
        {
            "window_bg": "#11161c",
            "panel_bg": "#1b2430",
            "input_bg": "#131a24",
            "tab_bg": "#1c2733",
            "tab_selected_bg": "#111f2f",
            "text": "#d7e3f0",
            "muted_text": "#a8b9cc",
            "accent": "#2f9df5",
            "accent_hover": "#58b0f7",
            "accent_text": "#08131f",
            "button_bg": "#253446",
            "button_hover": "#30465e",
            "button_pressed": "#1f2d3d",
            "button_text": "#d7e3f0",
            "button_border": "#3a536d",
            "hover": "#213247",
            "selection": "#264766",
            "grid": "#2a3d52",
            "alt_row": "#151f2a",
            "border": "#2f4154",
            "splitter": "#2b3b4d",
            "status_bg": "#1b2430",
            "status_text": "#e2edf8",
            "scroll": "#3a516a",
        }
    ),
    "Light": _build_theme(
        {
            "window_bg": "#eef2f7",
            "panel_bg": "#ffffff",
            "input_bg": "#f8fbff",
            "tab_bg": "#edf3fa",
            "tab_selected_bg": "#ffffff",
            "text": "#1f2d3a",
            "muted_text": "#4f6478",
            "accent": "#0a8f74",
            "accent_hover": "#0b9f82",
            "accent_text": "#ffffff",
            "button_bg": "#ecf2f8",
            "button_hover": "#dce7f2",
            "button_pressed": "#d0deed",
            "button_text": "#1f2d3a",
            "button_border": "#bdd0e2",
            "hover": "#e3edf8",
            "selection": "#cfe6ff",
            "grid": "#d7e3ef",
            "alt_row": "#f3f8fd",
            "border": "#c8d7e7",
            "splitter": "#d0dde9",
            "status_bg": "#ffffff",
            "status_text": "#2b4257",
            "scroll": "#b7c9db",
        }
    ),
    "Hacker": _build_theme(
        {
            "window_bg": "#080b08",
            "panel_bg": "#0c120d",
            "input_bg": "#050905",
            "tab_bg": "#0a110a",
            "tab_selected_bg": "#061006",
            "text": "#6dff88",
            "muted_text": "#39cb56",
            "accent": "#28ff58",
            "accent_hover": "#56ff7b",
            "accent_text": "#031104",
            "button_bg": "#081308",
            "button_hover": "#0a1a0a",
            "button_pressed": "#061006",
            "button_text": "#6dff88",
            "button_border": "#1f9235",
            "hover": "#0d1f0d",
            "selection": "#12361a",
            "grid": "#1a3a20",
            "alt_row": "#070d07",
            "border": "#166628",
            "splitter": "#134d21",
            "status_bg": "#061006",
            "status_text": "#6dff88",
            "scroll": "#1b6f2e",
        }
    ),
    "Blue": _build_theme(
        {
            "window_bg": "#0b1420",
            "panel_bg": "#12243a",
            "input_bg": "#0d1b2c",
            "tab_bg": "#16304b",
            "tab_selected_bg": "#10253c",
            "text": "#d8e6f8",
            "muted_text": "#9db6d4",
            "accent": "#2da3ff",
            "accent_hover": "#59b8ff",
            "accent_text": "#061523",
            "button_bg": "#1a3654",
            "button_hover": "#20446a",
            "button_pressed": "#16314f",
            "button_text": "#d8e6f8",
            "button_border": "#2d5278",
            "hover": "#1b3b5d",
            "selection": "#244d76",
            "grid": "#2a4f72",
            "alt_row": "#102132",
            "border": "#2d4f72",
            "splitter": "#2a4c6f",
            "status_bg": "#12243a",
            "status_text": "#d8e6f8",
            "scroll": "#3b638c",
        }
    ),
}

THEME_NAMES = list(THEMES.keys())


def get_theme_qss(name: str) -> str:
    return THEMES.get(name, THEMES["Dark"])


def load_saved_theme() -> str:
    os.makedirs(CONFIG_DIR, exist_ok=True)
    cfg = configparser.ConfigParser()
    cfg.read(CONFIG_FILE)
    return cfg.get("theme", "name", fallback="Dark")


def save_theme(name: str):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    cfg = configparser.ConfigParser()
    cfg["theme"] = {"name": name}
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        cfg.write(f)
