"""
app.py — AnalyticsQL Compiler IDE (PyQt6)  v4.0
================================================
Clean redesign:
  • Fixed sidebar (always icon + text, 180px, no hover-expand)
  • Auto-switch to Results/Charts/Explain after every query
  • All chart types: bar, line, pie, scatter, area, heatmap, forecast
  • 3-panel layout: header | sidebar | main-stack
  • Minimal code, no duplicated panels
"""

import sys, os, time, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QPlainTextEdit, QTextEdit, QLineEdit,
    QTableWidget, QTableWidgetItem, QScrollArea, QFrame,
    QFileDialog, QMessageBox, QInputDialog, QDialog, QSplitter,
    QStackedWidget, QListWidget, QListWidgetItem, QSizePolicy,
    QStatusBar, QProgressBar, QComboBox, QMenuBar, QMenu,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize
from PyQt6.QtGui import (
    QFont, QColor, QAction, QKeySequence, QPainter, QPixmap,
)

# ── Internal modules (unchanged) ────────────────────────────
from gui.syntax_highlighter import AnalyticsHighlighter
from gui.theme_manager       import load_saved_theme, save_theme, THEME_NAMES
from gui.history_manager     import add_entry, get_all, search as search_history, delete_entry
from gui.favorites_manager   import save_favorite, load_favorite, list_favorites, delete_favorite
from gui.database_loader     import (
    load_dataset, get_all_tables, get_table_preview,
    execute_sql, preload_sample_datasets, drop_table,
)
from gui.query_engine        import execute_query, nl_to_query_only
from gui.export_engine       import export_pdf, export_excel


# ════════════════════════════════════════════════════════════
# THEME
# ════════════════════════════════════════════════════════════
THEME = {
    "bg":       "#1E1E1E",
    "sidebar":  "#252526",
    "panel":    "#2D2D30",
    "card":     "#3C3C3F",
    "blue":     "#4A90E2",
    "blue2":    "#357ABD",
    "txt":      "#FFFFFF",
    "txt2":     "#B0B0B0",
    "border":   "#454545",
    "green":    "#4CAF82",
    "orange":   "#E6A817",
    "red":      "#E05252",
    "purple":   "#9B72CF",
}

APP_QSS = """
QMainWindow, QWidget {
    background: #1E1E1E;
    color: #FFFFFF;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 12px;
}
/* Sidebar */
#Sidebar {
    background: #252526;
    border-right: 1px solid #333;
    min-width: 180px;
    max-width: 180px;
}
#SidebarTitle {
    font-size: 11px;
    font-weight: 600;
    color: #6e6e6e;
    padding: 12px 14px 4px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}
QPushButton#SbBtn {
    background: transparent;
    border: none;
    border-radius: 8px;
    color: #B0B0B0;
    text-align: left;
    padding: 9px 14px;
    font-size: 13px;
    margin: 1px 6px;
}
QPushButton#SbBtn:hover { background: #2A2D2E; color: #FFFFFF; }
QPushButton#SbBtn[active="1"] {
    background: #4A90E2;
    color: #FFFFFF;
    font-weight: 600;
}
/* Header */
#Header {
    background: #252526;
    border-bottom: 1px solid #333;
    min-height: 52px;
    max-height: 52px;
}
#AppTitle { font-size: 15px; font-weight: 700; color: #4A90E2; }
#QueryInput {
    background: #3C3C3F;
    border: 1px solid #555;
    border-radius: 8px;
    color: #FFFFFF;
    padding: 7px 14px;
    font-size: 13px;
    font-family: "Consolas", monospace;
}
#QueryInput:focus { border-color: #4A90E2; }
/* Buttons */
QPushButton {
    background: #3C3C3F;
    border: 1px solid #555;
    border-radius: 7px;
    color: #FFFFFF;
    padding: 6px 14px;
    font-size: 12px;
}
QPushButton:hover  { background: #4a4a4f; border-color: #666; }
QPushButton:pressed{ background: #555; }
QPushButton#RunBtn {
    background: #4A90E2;
    border-color: #4A90E2;
    font-weight: 700;
    padding: 6px 20px;
}
QPushButton#RunBtn:hover  { background: #357ABD; }
QPushButton#RunBtn:pressed{ background: #2868a0; }
/* Tables */
QTableWidget {
    background: #1E1E1E;
    gridline-color: #333;
    border: none;
    alternate-background-color: #252526;
    selection-background-color: #4A90E222;
    color: #B0B0B0;
}
QTableWidget::item:selected { color: #FFF; }
QHeaderView::section {
    background: #2D2D30;
    color: #888;
    border: none;
    border-bottom: 1px solid #444;
    border-right: 1px solid #333;
    padding: 5px 10px;
    font-size: 11px;
    font-weight: 600;
    text-transform: uppercase;
}
/* Editors */
QPlainTextEdit, QTextEdit {
    background: #1E1E1E;
    color: #D4D4D4;
    border: 1px solid #444;
    border-radius: 8px;
    font-family: "Consolas", "JetBrains Mono", monospace;
    font-size: 12px;
    padding: 8px;
    selection-background-color: #264F78;
}
QPlainTextEdit:focus, QTextEdit:focus { border-color: #4A90E2; }
/* Cards */
#Card {
    background: #2D2D30;
    border: 1px solid #444;
    border-radius: 12px;
    padding: 12px;
}
/* KPI */
#KpiCard {
    background: #2D2D30;
    border: 1px solid #444;
    border-radius: 12px;
    padding: 10px 14px;
}
/* Lists */
QListWidget {
    background: #252526;
    border: 1px solid #444;
    border-radius: 8px;
    color: #B0B0B0;
    outline: none;
}
QListWidget::item { padding: 6px 12px; border-bottom: 1px solid #333; }
QListWidget::item:selected { background: #4A90E222; color: #FFF; }
QListWidget::item:hover { background: #2A2D2E; }
/* LineEdit */
QLineEdit {
    background: #2D2D30;
    border: 1px solid #444;
    border-radius: 6px;
    color: #FFF;
    padding: 5px 10px;
}
QLineEdit:focus { border-color: #4A90E2; }
/* ComboBox */
QComboBox {
    background: #2D2D30;
    border: 1px solid #444;
    border-radius: 6px;
    color: #FFF;
    padding: 4px 10px;
}
QComboBox QAbstractItemView { background: #2D2D30; color: #FFF; }
/* Status */
QStatusBar {
    background: #4A90E2;
    color: #FFF;
    font-size: 11px;
    font-family: "Consolas", monospace;
}
/* ScrollBar */
QScrollBar:vertical {
    background: #252526; width: 6px;
}
QScrollBar::handle:vertical {
    background: #555; border-radius: 3px; min-height: 20px;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: #252526; height: 6px; }
QScrollBar::handle:horizontal { background: #555; border-radius: 3px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
/* Progress */
QProgressBar {
    background: #333;
    border: none;
    border-radius: 3px;
    height: 4px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk { background: #4A90E2; border-radius: 3px; }
/* MenuBar */
QMenuBar { background: #252526; color: #B0B0B0; border-bottom: 1px solid #333; }
QMenuBar::item:selected { background: #4A90E2; color: #FFF; }
QMenu { background: #2D2D30; color: #D4D4D4; border: 1px solid #444; }
QMenu::item:selected { background: #4A90E2; color: #FFF; }
"""


# ════════════════════════════════════════════════════════════
# WORKER THREAD
# ════════════════════════════════════════════════════════════
class QueryWorker(QThread):
    finished = pyqtSignal(dict)
    error    = pyqtSignal(str)
    progress = pyqtSignal(str)

    def __init__(self, query, mode="query"):
        super().__init__()
        self.query = query
        self.mode  = mode

    def run(self):
        steps = ["Lexing…", "Parsing AST…", "Semantic check…", "SQL gen…", "Executing…"]
        try:
            for s in steps:
                self.progress.emit(s)
                time.sleep(0.04)
            self.finished.emit(execute_query(self.query, self.mode))
        except Exception as e:
            self.error.emit(str(e))


class VoiceWorker(QThread):
    text_ready = pyqtSignal(str)
    status     = pyqtSignal(str)
    stopped    = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._running = False

    def run(self):
        self._running = True
        try:
            import vosk, sounddevice as sd, queue as Q
            model_dir = "models/vosk_model"
            if not os.path.exists(model_dir):
                self.status.emit("Vosk model not found at models/vosk_model/")
                return
            model = vosk.Model(model_dir)
            q     = Q.Queue()
            rec   = vosk.KaldiRecognizer(model, 16000)
            self.status.emit("Listening…")
            with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype="int16",
                                   channels=1, callback=lambda d,f,t,s: q.put(bytes(d))):
                while self._running:
                    data = q.get()
                    if rec.AcceptWaveform(data):
                        text = json.loads(rec.Result()).get("text","").strip()
                        if text:
                            self.text_ready.emit(text)
                            break
        except ImportError:
            self.status.emit("Install: pip install vosk sounddevice")
        except Exception as e:
            self.status.emit(str(e))
        finally:
            self._running = False
            self.stopped.emit()

    def stop(self): self._running = False


# ════════════════════════════════════════════════════════════
# CHART CANVAS  — all chart types
# ════════════════════════════════════════════════════════════
class ChartCanvas(FigureCanvas):
    def __init__(self):
        self.fig = Figure(figsize=(8, 4), facecolor=THEME["panel"], tight_layout=True)
        super().__init__(self.fig)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._draw_placeholder()

    # ── public entry point ──
    def render(self, result: dict):
        df        = result.get("df")
        chart_type = result.get("chart_type", "").lower()
        query_type = result.get("query_type", "").lower()

        self.fig.clear()

        if df is None or df.empty:
            self._draw_placeholder("No data to chart")
            return

        nums = df.select_dtypes(include=[float, int]).columns.tolist()
        cats = [c for c in df.columns if c not in nums]

        # pick chart type
        if not chart_type:
            if query_type in ("forecast",):     chart_type = "forecast"
            elif query_type in ("anomaly",):    chart_type = "scatter"
            elif len(cats) >= 1 and len(nums) >= 1:
                ct = cats[0].lower()
                chart_type = "line" if any(k in ct for k in ("month","year","date","time","quarter","week")) else "bar"
            elif len(nums) >= 2:                chart_type = "scatter"
            else:                               chart_type = "bar"

        dispatch = {
            "bar":      self._bar,
            "line":     self._line,
            "area":     self._area,
            "pie":      self._pie,
            "scatter":  self._scatter,
            "heatmap":  self._heatmap,
            "forecast": self._forecast,
        }
        draw_fn = dispatch.get(chart_type, self._bar)
        try:
            draw_fn(df, cats, nums, result)
        except Exception as ex:
            self._draw_placeholder(f"Chart error: {ex}")
        self.draw()

    # ── chart type renderers ──

    def _style_ax(self, ax, title=""):
        ax.set_facecolor(THEME["panel"])
        self.fig.patch.set_facecolor(THEME["panel"])
        ax.tick_params(colors=THEME["txt2"], labelsize=9)
        for sp in ax.spines.values():
            sp.set_color(THEME["border"])
        ax.grid(color=THEME["border"], linestyle="--", alpha=0.4, zorder=0)
        if title:
            ax.set_title(title, color=THEME["txt2"], fontsize=11, pad=8)

    def _bar(self, df, cats, nums, result):
        ax = self.fig.add_subplot(111)
        x  = df[cats[0]].astype(str).tolist() if cats else list(range(len(df)))
        y  = df[nums[0]].tolist() if nums else []
        colors = plt.cm.Blues(np.linspace(0.45, 0.9, len(x)))
        bars = ax.bar(x, y, color=colors, zorder=3, width=0.6, edgecolor="none")
        ax.set_xticks(range(len(x)))
        ax.set_xticklabels(x, rotation=30, ha="right")
        for b in bars:
            v = b.get_height()
            ax.text(b.get_x()+b.get_width()/2, v + max(y)*0.01 if y else 0,
                    f"{v:,.0f}", ha="center", va="bottom",
                    color=THEME["txt2"], fontsize=8)
        self._style_ax(ax, f"{nums[0] if nums else ''} by {cats[0] if cats else ''}")

    def _line(self, df, cats, nums, result):
        ax = self.fig.add_subplot(111)
        x  = df[cats[0]].astype(str).tolist() if cats else list(range(len(df)))
        xi = list(range(len(x)))
        colors = [THEME["blue"], THEME["green"], THEME["orange"], THEME["purple"]]
        for i, col in enumerate(nums[:4]):
            y = df[col].tolist()
            ax.plot(xi, y, color=colors[i % len(colors)], linewidth=2,
                    marker="o", markersize=4, label=col)
        ax.set_xticks(xi)
        ax.set_xticklabels(x, rotation=30, ha="right")
        if len(nums) > 1:
            ax.legend(facecolor=THEME["card"], edgecolor=THEME["border"],
                      labelcolor=THEME["txt2"], fontsize=9)
        self._style_ax(ax, f"Trend: {', '.join(nums[:4])}")

    def _area(self, df, cats, nums, result):
        ax = self.fig.add_subplot(111)
        x  = df[cats[0]].astype(str).tolist() if cats else list(range(len(df)))
        xi = list(range(len(x)))
        y  = df[nums[0]].tolist() if nums else []
        ax.plot(xi, y, color=THEME["blue"], linewidth=2)
        ax.fill_between(xi, y, alpha=0.25, color=THEME["blue"])
        ax.set_xticks(xi)
        ax.set_xticklabels(x, rotation=30, ha="right")
        self._style_ax(ax, f"{nums[0] if nums else ''} area")

    def _pie(self, df, cats, nums, result):
        ax     = self.fig.add_subplot(111)
        labels = df[cats[0]].astype(str).tolist() if cats else list(range(len(df)))
        values = df[nums[0]].tolist() if nums else []
        colors = plt.cm.Blues(np.linspace(0.3, 0.9, len(values)))
        wedges, texts, autotexts = ax.pie(
            values, labels=labels, colors=colors,
            autopct="%1.1f%%", startangle=90,
            textprops={"color": THEME["txt"], "fontsize": 9},
        )
        for at in autotexts:
            at.set_color(THEME["txt2"])
            at.set_fontsize(8)
        ax.set_facecolor(THEME["panel"])
        self.fig.patch.set_facecolor(THEME["panel"])
        ax.set_title(f"{nums[0] if nums else ''} distribution", color=THEME["txt2"], fontsize=11, pad=8)

    def _scatter(self, df, cats, nums, result):
        ax = self.fig.add_subplot(111)
        if len(nums) >= 2:
            x, y = df[nums[0]].tolist(), df[nums[1]].tolist()
            ax.scatter(x, y, color=THEME["blue"], alpha=0.7, edgecolors="none", s=40, zorder=3)
            ax.set_xlabel(nums[0], color=THEME["txt2"], fontsize=10)
            ax.set_ylabel(nums[1], color=THEME["txt2"], fontsize=10)
            title = f"{nums[0]} vs {nums[1]}"
        else:
            xi = list(range(len(df)))
            y  = df[nums[0]].tolist() if nums else []
            ax.scatter(xi, y, color=THEME["blue"], alpha=0.7, edgecolors="none", s=40, zorder=3)
            title = nums[0] if nums else "scatter"
        self._style_ax(ax, title)

    def _heatmap(self, df, cats, nums, result):
        ax      = self.fig.add_subplot(111)
        num_df  = df[nums] if nums else df.select_dtypes(include=[float, int])
        data    = num_df.values
        if data.size == 0:
            self._draw_placeholder("No numeric data for heatmap")
            return
        im = ax.imshow(data, cmap="Blues", aspect="auto")
        ax.set_xticks(range(len(nums)))
        ax.set_xticklabels(nums, rotation=30, ha="right", color=THEME["txt2"], fontsize=9)
        ax.set_yticks(range(min(len(df), 30)))
        ax.set_yticklabels(
            [str(df[cats[0]].iloc[i]) if cats else str(i) for i in range(min(len(df), 30))],
            color=THEME["txt2"], fontsize=8,
        )
        self.fig.colorbar(im, ax=ax)
        self._style_ax(ax, "Heatmap")
        ax.grid(False)

    def _forecast(self, df, cats, nums, result):
        ax = self.fig.add_subplot(111)
        x  = df[cats[0]].astype(str).tolist() if cats else list(range(len(df)))
        xi = list(range(len(x)))
        y  = df[nums[0]].tolist() if nums else []

        # split into historical vs forecast if flagged in df
        if "is_forecast" in df.columns:
            hist_mask = ~df["is_forecast"].astype(bool)
            fore_mask =  df["is_forecast"].astype(bool)
            ax.plot([xi[i] for i in range(len(xi)) if hist_mask.iloc[i]],
                    [y[i] for i in range(len(y))  if hist_mask.iloc[i]],
                    color=THEME["blue"], linewidth=2, marker="o", markersize=3, label="Historical")
            ax.plot([xi[i] for i in range(len(xi)) if fore_mask.iloc[i]],
                    [y[i] for i in range(len(y))  if fore_mask.iloc[i]],
                    color=THEME["orange"], linewidth=2, linestyle="--",
                    marker="o", markersize=3, label="Forecast")
            # shaded confidence
            if "upper" in df.columns and "lower" in df.columns:
                fi = [xi[i] for i in range(len(xi)) if fore_mask.iloc[i]]
                ax.fill_between(fi,
                    [df["lower"].iloc[i] for i in range(len(df)) if fore_mask.iloc[i]],
                    [df["upper"].iloc[i] for i in range(len(df)) if fore_mask.iloc[i]],
                    alpha=0.15, color=THEME["orange"])
            ax.legend(facecolor=THEME["card"], edgecolor=THEME["border"],
                      labelcolor=THEME["txt2"], fontsize=9)
        else:
            ax.plot(xi, y, color=THEME["orange"], linewidth=2,
                    linestyle="--", marker="o", markersize=3, label="Forecast")
            ax.plot(xi[:len(xi)//2], y[:len(y)//2],
                    color=THEME["blue"], linewidth=2, marker="o", markersize=3, label="Historical")
            ax.legend(facecolor=THEME["card"], edgecolor=THEME["border"],
                      labelcolor=THEME["txt2"], fontsize=9)

        ax.set_xticks(xi)
        ax.set_xticklabels(x, rotation=30, ha="right")
        self._style_ax(ax, f"Forecast: {nums[0] if nums else ''}")

    def _draw_placeholder(self, msg="Chart appears here after running a query"):
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        ax.set_facecolor(THEME["panel"])
        self.fig.patch.set_facecolor(THEME["panel"])
        ax.text(0.5, 0.5, msg, ha="center", va="center",
                color=THEME["txt2"], fontsize=12, transform=ax.transAxes)
        ax.axis("off")
        self.draw()


# ════════════════════════════════════════════════════════════
# KPI CARD
# ════════════════════════════════════════════════════════════
class KpiCard(QFrame):
    def __init__(self, label="", value="", color=None):
        super().__init__()
        self.setObjectName("KpiCard")
        self.setFixedHeight(80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        color = color or THEME["blue"]
        self.setStyleSheet(f"#KpiCard{{background:{THEME['panel']};border:1px solid {color}44;"
                           f"border-radius:12px;padding:10px 14px;}}")
        ly = QVBoxLayout(self)
        ly.setContentsMargins(12, 8, 12, 8)
        ly.setSpacing(2)
        lbl = QLabel(label.upper())
        lbl.setStyleSheet(f"font-size:10px;color:{THEME['txt2']};letter-spacing:0.06em;")
        self.val_lbl = QLabel(value)
        self.val_lbl.setStyleSheet(f"font-size:20px;font-weight:700;color:{color};"
                                   f"font-family:'Consolas';")
        ly.addWidget(lbl)
        ly.addWidget(self.val_lbl)

    def set_value(self, v): self.val_lbl.setText(str(v))


# ════════════════════════════════════════════════════════════
# SIDEBAR  — fixed 180px, always icon+text, clear selection
# ════════════════════════════════════════════════════════════
class Sidebar(QFrame):
    page_selected = pyqtSignal(str)

    ITEMS = [
        ("home",     "⌂  Home"),
        ("results",  "⊞  Results"),
        ("charts",   "▦  Charts"),
        ("sql",      "≡  SQL"),
        ("ast",      "⬡  AST"),
        ("explain",  "✦  Explain"),
        ("history",  "◷  History"),
        ("datasets", "⛁  Datasets"),
        ("export",   "↓  Export"),
    ]

    def __init__(self):
        super().__init__()
        self.setObjectName("Sidebar")
        self.setFixedWidth(180)

        ly = QVBoxLayout(self)
        ly.setContentsMargins(0, 8, 0, 8)
        ly.setSpacing(0)

        title = QLabel("MENU")
        title.setObjectName("SidebarTitle")
        ly.addWidget(title)

        self._btns: dict[str, QPushButton] = {}
        for key, label in self.ITEMS:
            btn = QPushButton(label)
            btn.setObjectName("SbBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(40)
            btn.clicked.connect(lambda _, k=key: self._select(k))
            ly.addWidget(btn)
            self._btns[key] = btn

        ly.addStretch()
        self._select("home")

    def _select(self, key: str, emit: bool = True):
        for k, b in self._btns.items():
            b.setProperty("active", "1" if k == key else "0")
            b.style().unpolish(b)
            b.style().polish(b)
        if emit:
            self.page_selected.emit(key)

    def set_active(self, key: str):
        self._select(key, emit=False)


# ════════════════════════════════════════════════════════════
# PAGES
# ════════════════════════════════════════════════════════════

# ── Home ─────────────────────────────────────────────────────
class HomePage(QWidget):
    query_requested = pyqtSignal(str)

    EXAMPLES = [
        "SELECT region, SUM(amount) FROM sales GROUP BY region ORDER BY 2 DESC",
        "SELECT category, COUNT(*) AS n, AVG(amount) AS avg FROM sales GROUP BY category",
        "FORECAST SUM(amount) FROM sales BY month FOR NEXT 6 MONTHS",
        "ANOMALY DETECT amount FROM sales",
        "SELECT c.customer_name, SUM(s.amount) AS rev FROM sales s JOIN customers c ON s.customer_id=c.id GROUP BY 1 ORDER BY 2 DESC LIMIT 10",
    ]

    def __init__(self):
        super().__init__()
        ly = QVBoxLayout(self)
        ly.setContentsMargins(32, 28, 32, 28)
        ly.setSpacing(20)

        title = QLabel("Analytics Compiler")
        title.setStyleSheet("font-size:26px;font-weight:700;color:#4A90E2;letter-spacing:-0.5px;")
        sub   = QLabel("Write a query in the header or pick an example below.")
        sub.setStyleSheet(f"font-size:13px;color:{THEME['txt2']};")
        ly.addWidget(title)
        ly.addWidget(sub)

        # Datasets
        ds_lbl = QLabel("LOADED DATASETS")
        ds_lbl.setStyleSheet(f"font-size:10px;color:{THEME['txt2']};letter-spacing:.08em;font-weight:600;margin-top:8px;")
        ly.addWidget(ds_lbl)
        self._ds_row = QHBoxLayout()
        self._ds_row.setSpacing(10)
        self._ds_row.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self._ds_placeholder = QLabel("No datasets loaded yet.")
        self._ds_placeholder.setStyleSheet(f"color:{THEME['txt2']};")
        self._ds_row.addWidget(self._ds_placeholder)
        ly.addLayout(self._ds_row)

        # Examples
        ex_lbl = QLabel("EXAMPLE QUERIES")
        ex_lbl.setStyleSheet(f"font-size:10px;color:{THEME['txt2']};letter-spacing:.08em;font-weight:600;margin-top:8px;")
        ly.addWidget(ex_lbl)
        for q in self.EXAMPLES:
            btn = QPushButton(q[:72] + ("…" if len(q)>72 else ""))
            btn.setStyleSheet(
                f"background:{THEME['panel']};border:1px solid {THEME['border']};"
                "border-radius:8px;color:#B0B0B0;text-align:left;padding:8px 14px;font-family:'Consolas';font-size:11px;"
            )
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _, _q=q: self.query_requested.emit(_q))
            ly.addWidget(btn)

        ly.addStretch()

    def refresh_datasets(self):
        # clear old
        while self._ds_row.count():
            ch = self._ds_row.takeAt(0)
            if ch.widget(): ch.widget().deleteLater()
        tables = get_all_tables()
        if not tables:
            lbl = QLabel("No datasets loaded yet.")
            lbl.setStyleSheet(f"color:{THEME['txt2']};")
            self._ds_row.addWidget(lbl)
            return
        for tbl, cols in list(tables.items())[:6]:
            card = QFrame()
            card.setObjectName("Card")
            cl   = QVBoxLayout(card)
            cl.setContentsMargins(12, 8, 12, 8)
            cl.setSpacing(2)
            cl.addWidget(QLabel(f"<b>{tbl}</b>"))
            sub = QLabel(f"{len(cols)} cols")
            sub.setStyleSheet(f"color:{THEME['txt2']};font-size:11px;")
            cl.addWidget(sub)
            self._ds_row.addWidget(card)
        self._ds_row.addStretch()


# ── Results ───────────────────────────────────────────────────
class ResultsPage(QWidget):
    def __init__(self):
        super().__init__()
        ly = QVBoxLayout(self)
        ly.setContentsMargins(16, 12, 16, 12)
        ly.setSpacing(10)

        # KPI bar
        self._kpi_bar = QHBoxLayout()
        self._kpi_bar.setSpacing(10)
        self._kpi_bar.setAlignment(Qt.AlignmentFlag.AlignLeft)
        ly.addLayout(self._kpi_bar)

        # Search + row count
        top = QHBoxLayout()
        self._search = QLineEdit()
        self._search.setPlaceholderText("Filter rows…")
        self._search.setFixedWidth(220)
        self._search.textChanged.connect(self._filter)
        self._row_lbl = QLabel()
        self._row_lbl.setStyleSheet(f"color:{THEME['txt2']};font-size:11px;")
        top.addWidget(self._search)
        top.addWidget(self._row_lbl)
        top.addStretch()
        ly.addLayout(top)

        # Table
        self._table = QTableWidget()
        self._table.setAlternatingRowColors(True)
        self._table.setSortingEnabled(True)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        ly.addWidget(self._table)

    def load(self, df: pd.DataFrame, kpis: list):
        self._update_kpis(kpis)
        self._populate(df)

    def _update_kpis(self, kpis: list):
        while self._kpi_bar.count():
            ch = self._kpi_bar.takeAt(0)
            if ch.widget(): ch.widget().deleteLater()
        colors = [THEME["blue"], THEME["green"], THEME["orange"], THEME["purple"]]
        for i, kpi in enumerate(kpis[:6]):
            card = KpiCard(kpi.get("label",""), kpi.get("value",""), colors[i % len(colors)])
            self._kpi_bar.addWidget(card)

    def _populate(self, df: pd.DataFrame):
        self._table.setSortingEnabled(False)
        self._table.clear()
        
        if df is None or df.empty:
            self._table.setRowCount(0)
            self._table.setColumnCount(0)
            self._row_lbl.setText("0 rows")
            return

        cols = list(df.columns)
        self._table.setColumnCount(len(cols))
        nrows = min(len(df), 2000)
        self._table.setRowCount(nrows)
        self._table.setHorizontalHeaderLabels([c.replace("_"," ").title() for c in cols])
        
        # Identify numeric columns for coloring
        nums = set(df.select_dtypes(include=[float,int]).columns)
        
        for ri, row in enumerate(df.head(nrows).itertuples(index=False)):
            for ci, val in enumerate(row):
                item = QTableWidgetItem(str(val) if val is not None else "")
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if cols[ci] in nums:
                    item.setForeground(QColor(THEME["blue"]))
                self._table.setItem(ri, ci, item)
        
        self._table.resizeColumnsToContents()
        self._row_lbl.setText(f"{len(df):,} rows" + (" (showing 2,000)" if len(df)>2000 else ""))
        self._table.setSortingEnabled(True)

    def _filter(self, text: str):
        text = text.lower()
        for r in range(self._table.rowCount()):
            match = any(
                text in (self._table.item(r, c).text().lower() if self._table.item(r,c) else "")
                for c in range(self._table.columnCount())
            )
            self._table.setRowHidden(r, not match)


# ── Charts ────────────────────────────────────────────────────
class ChartsPage(QWidget):
    def __init__(self):
        super().__init__()
        ly = QVBoxLayout(self)
        ly.setContentsMargins(14, 10, 14, 10)
        ly.setSpacing(8)

        # Toolbar
        tb = QHBoxLayout()
        self._type_combo = QComboBox()
        self._type_combo.addItems(["auto","bar","line","area","pie","scatter","heatmap","forecast"])
        self._type_combo.currentTextChanged.connect(self._on_type_change)
        tb.addWidget(QLabel("Chart type:"))
        tb.addWidget(self._type_combo)
        tb.addStretch()
        ex_btn = QPushButton("↓ Export PNG")
        ex_btn.setFixedHeight(28)
        ex_btn.clicked.connect(self._export)
        tb.addWidget(ex_btn)
        ly.addLayout(tb)

        self._canvas = ChartCanvas()
        ly.addWidget(self._canvas)

        self._last_result: dict = {}

    def load(self, result: dict):
        self._last_result = result
        self._type_combo.blockSignals(True)
        self._type_combo.setCurrentText(result.get("chart_type","auto") or "auto")
        self._type_combo.blockSignals(False)
        self._canvas.render(result)

    def _on_type_change(self, ct: str):
        if self._last_result:
            r = dict(self._last_result)
            r["chart_type"] = "" if ct == "auto" else ct
            self._canvas.render(r)

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Chart", "exports/chart.png", "PNG (*.png)")
        if path:
            self._canvas.fig.savefig(path, dpi=150, bbox_inches="tight")


# ── SQL ───────────────────────────────────────────────────────
class SqlPage(QWidget):
    run_sql = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        ly = QVBoxLayout(self)
        ly.setContentsMargins(16, 12, 16, 12)
        ly.setSpacing(8)

        lbl = QLabel("Generated SQL")
        lbl.setStyleSheet(f"font-size:11px;color:{THEME['txt2']};font-weight:600;")
        ly.addWidget(lbl)

        self._edit = QPlainTextEdit()
        self._edit.setFont(QFont("Consolas", 12))
        self._highlighter = AnalyticsHighlighter(self._edit.document())
        ly.addWidget(self._edit)

        run_btn = QPushButton("Execute SQL")
        run_btn.setObjectName("RunBtn")
        run_btn.clicked.connect(lambda: self.run_sql.emit(self._edit.toPlainText().strip()))
        ly.addWidget(run_btn)

    def set_sql(self, sql: str): self._edit.setPlainText(sql)
    def get_sql(self) -> str:   return self._edit.toPlainText()


# ── AST ───────────────────────────────────────────────────────
class AstPage(QWidget):
    def __init__(self):
        super().__init__()
        ly = QVBoxLayout(self)
        ly.setContentsMargins(16, 12, 16, 12)
        ly.setSpacing(8)

        lbl = QLabel("Abstract Syntax Tree")
        lbl.setStyleSheet(f"font-size:11px;color:{THEME['txt2']};font-weight:600;")
        ly.addWidget(lbl)

        # PNG area
        self._img_lbl = QLabel("AST diagram appears here")
        self._img_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_lbl.setStyleSheet(f"color:{THEME['txt2']};")
        scroll = QScrollArea()
        scroll.setWidget(self._img_lbl)
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(200)
        ly.addWidget(scroll)

        # Text tree
        lbl2 = QLabel("Text Tree")
        lbl2.setStyleSheet(f"font-size:11px;color:{THEME['txt2']};font-weight:600;")
        ly.addWidget(lbl2)
        self._text = QPlainTextEdit()
        self._text.setReadOnly(True)
        self._text.setFont(QFont("Consolas", 10))
        self._text.setMaximumHeight(220)
        ly.addWidget(self._text)

    def set_ast(self, png_path: str, text: str):
        if png_path and os.path.exists(png_path):
            self._img_lbl.setPixmap(QPixmap(png_path))
            self._img_lbl.adjustSize()
        else:
            self._img_lbl.setText("(No Graphviz diagram — text tree below)")
        self._text.setPlainText(text or "(no AST)")


# ── Explain ───────────────────────────────────────────────────
class ExplainPage(QWidget):
    def __init__(self):
        super().__init__()
        ly = QVBoxLayout(self)
        ly.setContentsMargins(24, 16, 24, 16)
        ly.setSpacing(12)

        # Explanation
        lbl = QLabel("EXPLANATION")
        lbl.setStyleSheet(f"font-size:10px;color:{THEME['txt2']};letter-spacing:.08em;font-weight:600;")
        ly.addWidget(lbl)
        self._expl = QTextEdit()
        self._expl.setReadOnly(True)
        self._expl.setMaximumHeight(120)
        self._expl.setPlaceholderText("Query explanation appears here…")
        ly.addWidget(self._expl)

        # Errors
        self._err_lbl = QLabel("ERRORS")
        self._err_lbl.setStyleSheet(f"font-size:10px;color:{THEME['red']};letter-spacing:.08em;font-weight:600;")
        self._err_box = QFrame()
        self._err_box.setObjectName("Card")
        self._err_inner = QVBoxLayout(self._err_box)
        self._err_inner.setContentsMargins(12, 10, 12, 10)
        self._err_msg = QLabel()
        self._err_msg.setWordWrap(True)
        self._err_msg.setStyleSheet(f"color:{THEME['red']};font-family:'Consolas';font-size:12px;")
        self._err_sug = QLabel()
        self._err_sug.setWordWrap(True)
        self._err_sug.setStyleSheet(f"color:{THEME['txt2']};font-size:12px;")
        self._err_inner.addWidget(self._err_msg)
        self._err_inner.addWidget(self._err_sug)
        ly.addWidget(self._err_lbl)
        ly.addWidget(self._err_box)

        # Optimization tips
        lbl2 = QLabel("OPTIMIZATION TIPS")
        lbl2.setStyleSheet(f"font-size:10px;color:{THEME['txt2']};letter-spacing:.08em;font-weight:600;")
        ly.addWidget(lbl2)
        self._opt_list = QListWidget()
        self._opt_list.setMaximumHeight(120)
        ly.addWidget(self._opt_list)

        # Corrections
        lbl3 = QLabel("AUTO-CORRECTIONS")
        lbl3.setStyleSheet(f"font-size:10px;color:{THEME['txt2']};letter-spacing:.08em;font-weight:600;")
        ly.addWidget(lbl3)
        self._corr_list = QListWidget()
        self._corr_list.setMaximumHeight(90)
        ly.addWidget(self._corr_list)

        # Suggestions
        lbl4 = QLabel("SUGGESTIONS")
        lbl4.setStyleSheet(f"font-size:10px;color:{THEME['txt2']};letter-spacing:.08em;font-weight:600;")
        ly.addWidget(lbl4)
        self._sugg_list = QListWidget()
        self._sugg_list.setMaximumHeight(90)
        ly.addWidget(self._sugg_list)

        ly.addStretch()

    def show_result(self, result: dict):
        self._expl.setPlainText(result.get("explanation",""))
        self._err_msg.setText("")
        self._err_sug.setText("")
        self._err_box.hide()
        self._err_lbl.hide()

        self._opt_list.clear()
        for tip in result.get("opt_tips",[]):
            pri = {1:"HIGH",2:"MED"}.get(tip.get("priority",3),"LOW")
            self._opt_list.addItem(f"[{pri}]  {tip['message']}")

        self._corr_list.clear()
        for c in result.get("corrections",[]):
            self._corr_list.addItem(f"✓  '{c['wrong']}' → '{c['corrected']}'  ({c['reason']})")

        self._sugg_list.clear()
        for s in result.get("suggestions",[]):
            self._sugg_list.addItem(s)

    def show_error(self, msg: str, suggestion: str = ""):
        self._err_msg.setText(msg)
        self._err_sug.setText(f"💡 Did you mean: {suggestion}" if suggestion else "")
        self._err_box.show()
        self._err_lbl.show()
        self._expl.setPlainText("")
        self._opt_list.clear()
        self._corr_list.clear()
        self._sugg_list.clear()


# ── History ───────────────────────────────────────────────────
class HistoryPage(QWidget):
    query_selected = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        ly = QVBoxLayout(self)
        ly.setContentsMargins(16, 12, 16, 12)
        ly.setSpacing(10)

        search = QLineEdit()
        search.setPlaceholderText("Search history…")
        search.textChanged.connect(self._filter)
        ly.addWidget(search)

        self._list = QListWidget()
        self._list.itemDoubleClicked.connect(
            lambda item: self.query_selected.emit(item.data(Qt.ItemDataRole.UserRole).get("query",""))
        )
        ly.addWidget(self._list)

        row = QHBoxLayout()
        del_btn = QPushButton("Delete")
        clr_btn = QPushButton("Clear All")
        del_btn.clicked.connect(self._delete)
        clr_btn.clicked.connect(self._clear)
        row.addWidget(del_btn); row.addWidget(clr_btn); row.addStretch()
        ly.addLayout(row)

        self.refresh()

    def refresh(self):
        self._list.clear()
        for e in get_all()[:200]:
            item = QListWidgetItem(f"[{e['timestamp']}]  {e['query'][:80]}")
            item.setData(Qt.ItemDataRole.UserRole, e)
            self._list.addItem(item)

    def _filter(self, text: str):
        self._list.clear()
        for e in (search_history(text) if text else get_all()[:200]):
            item = QListWidgetItem(f"[{e['timestamp']}]  {e['query'][:80]}")
            item.setData(Qt.ItemDataRole.UserRole, e)
            self._list.addItem(item)

    def _delete(self):
        item = self._list.currentItem()
        if item:
            e = item.data(Qt.ItemDataRole.UserRole)
            if e: delete_entry(e["timestamp"]); self.refresh()

    def _clear(self):
        if QMessageBox.question(self,"Clear","Clear all history?") == QMessageBox.StandardButton.Yes:
            from gui.history_manager import clear_all; clear_all(); self.refresh()


# ── Datasets ──────────────────────────────────────────────────
class DatasetsPage(QWidget):
    def __init__(self):
        super().__init__()
        ly = QVBoxLayout(self)
        ly.setContentsMargins(16, 12, 16, 12)
        ly.setSpacing(10)

        hdr = QHBoxLayout()
        hdr.addWidget(QLabel("Loaded Datasets"))
        load_btn = QPushButton("+ Load File")
        load_btn.clicked.connect(self._load_file)
        hdr.addStretch(); hdr.addWidget(load_btn)
        ly.addLayout(hdr)

        from PyQt6.QtWidgets import QTreeWidget, QTreeWidgetItem
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setAcceptDrops(True)
        ly.addWidget(self._tree)

        drop_btn = QPushButton("Drop Selected Table")
        drop_btn.clicked.connect(self._drop_table)
        ly.addWidget(drop_btn)

        self.refresh()

    def refresh(self):
        from PyQt6.QtWidgets import QTreeWidgetItem
        self._tree.clear()
        tables = get_all_tables()
        for tbl, cols in tables.items():
            from PyQt6.QtWidgets import QTreeWidgetItem as TWI
            root = TWI(self._tree, [f"  ⛁  {tbl}"])
            root.setData(0, Qt.ItemDataRole.UserRole, tbl)
            for col_name, col_type in cols:
                icon = "[#]" if col_type in ("INTEGER","REAL") else "[A]"
                child = TWI(root, [f"    {icon} {col_name}  ({col_type})"])
                child.setData(0, Qt.ItemDataRole.UserRole, f"{tbl}.{col_name}")
            root.setExpanded(True)
        if not tables:
            from PyQt6.QtWidgets import QTreeWidgetItem as TWI
            TWI(self._tree, ["(no datasets loaded)"])

    def _load_file(self):
        path, _ = QFileDialog.getOpenFileName(self,"Load Dataset","",
                   "Data Files (*.csv *.xlsx *.xls *.json *.db);;All Files (*)")
        if path: self._do_load(path)

    def _do_load(self, path: str):
        try:
            tbl, cols, _ = load_dataset(path)
            QMessageBox.information(self,"Loaded",f"Table '{tbl}' loaded — {len(cols)} columns.")
            self.refresh()
        except Exception as e:
            QMessageBox.critical(self,"Load Error",str(e))

    def _drop_table(self):
        from PyQt6.QtWidgets import QTreeWidgetItem
        item = self._tree.currentItem()
        if not item: return
        tbl = item.data(0, Qt.ItemDataRole.UserRole)
        if not tbl or "." in str(tbl): return
        if QMessageBox.question(self,"Confirm",f"Drop table '{tbl}'?") == QMessageBox.StandardButton.Yes:
            drop_table(tbl); self.refresh()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()

    def dropEvent(self, e):
        for url in e.mimeData().urls():
            p = url.toLocalFile()
            if p: self._do_load(p)


# ── Export ────────────────────────────────────────────────────
class ExportPage(QWidget):
    export_pdf_requested   = pyqtSignal()
    export_excel_requested = pyqtSignal()
    export_csv_requested   = pyqtSignal()

    def __init__(self):
        super().__init__()
        ly = QVBoxLayout(self)
        ly.setContentsMargins(24, 20, 24, 20)
        ly.setSpacing(14)

        lbl = QLabel("Export Results")
        lbl.setStyleSheet("font-size:16px;font-weight:700;")
        ly.addWidget(lbl)

        for label, sig in [
            ("Export PDF Report",  self.export_pdf_requested),
            ("Export Excel (.xlsx)", self.export_excel_requested),
            ("Export CSV",          self.export_csv_requested),
        ]:
            btn = QPushButton(label)
            btn.setFixedHeight(40)
            btn.clicked.connect(sig.emit)
            ly.addWidget(btn)

        # Favorites
        fav_lbl = QLabel("SAVED QUERIES")
        fav_lbl.setStyleSheet(f"font-size:10px;color:{THEME['txt2']};letter-spacing:.08em;font-weight:600;margin-top:10px;")
        ly.addWidget(fav_lbl)
        self._fav_list = QListWidget()
        ly.addWidget(self._fav_list)
        btn_row = QHBoxLayout()
        del_fav = QPushButton("Delete Favorite")
        del_fav.clicked.connect(self._del_fav)
        btn_row.addWidget(del_fav); btn_row.addStretch()
        ly.addLayout(btn_row)
        self.refresh_favs()
        self._fav_list.itemDoubleClicked.connect(self._use_fav)

    def refresh_favs(self):
        self._fav_list.clear()
        for fav in list_favorites():
            item = QListWidgetItem(f"★  {fav['name']}  —  {fav['preview']}")
            item.setData(Qt.ItemDataRole.UserRole, fav["name"])
            self._fav_list.addItem(item)

    def _del_fav(self):
        item = self._fav_list.currentItem()
        if item:
            name = item.data(Qt.ItemDataRole.UserRole)
            if QMessageBox.question(self,"Delete",f"Delete '{name}'?") == QMessageBox.StandardButton.Yes:
                delete_favorite(name); self.refresh_favs()

    def _use_fav(self, item):
        name  = item.data(Qt.ItemDataRole.UserRole)
        query = load_favorite(name)
        if query: self.export_pdf_requested.emit()  # just a hook; MW handles


# ════════════════════════════════════════════════════════════
# MAIN WINDOW
# ════════════════════════════════════════════════════════════
class MainWindow(QMainWindow):

    PAGE_KEYS = ["home","results","charts","sql","ast","explain","history","datasets","export"]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("AnalyticsQL Compiler  v4.0")
        self.resize(1440, 880)
        self.setStyleSheet(APP_QSS)

        self._result:  dict | None = None
        self._query:   str         = ""
        self._worker:  QueryWorker | None = None

        self._build_ui()
        self._build_menu()
        self._build_status_bar()

        QTimer.singleShot(400, self._preload)

    # ── BUILD ──────────────────────────────────────────────

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        root_ly = QVBoxLayout(root)
        root_ly.setContentsMargins(0, 0, 0, 0)
        root_ly.setSpacing(0)

        root_ly.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        root_ly.addLayout(body, stretch=1)

        # Sidebar
        self._sidebar = Sidebar()
        self._sidebar.page_selected.connect(self._go)
        body.addWidget(self._sidebar)

        # Stack
        self._stack = QStackedWidget()
        body.addWidget(self._stack, stretch=1)

        # Pages (same order as PAGE_KEYS)
        self._home_page    = HomePage()
        self._home_page.query_requested.connect(self._load_and_run)
        self._stack.addWidget(self._home_page)         # 0 home

        self._results_page = ResultsPage()
        self._stack.addWidget(self._results_page)      # 1 results

        self._charts_page  = ChartsPage()
        self._stack.addWidget(self._charts_page)       # 2 charts

        self._sql_page     = SqlPage()
        self._sql_page.run_sql.connect(self._run_raw_sql)
        self._stack.addWidget(self._sql_page)          # 3 sql

        self._ast_page     = AstPage()
        self._stack.addWidget(self._ast_page)          # 4 ast

        self._explain_page = ExplainPage()
        self._stack.addWidget(self._explain_page)      # 5 explain

        self._history_page = HistoryPage()
        self._history_page.query_selected.connect(self._load_query)
        self._stack.addWidget(self._history_page)      # 6 history

        self._datasets_page = DatasetsPage()
        self._stack.addWidget(self._datasets_page)     # 7 datasets

        self._export_page  = ExportPage()
        self._export_page.export_pdf_requested.connect(self._export_pdf)
        self._export_page.export_excel_requested.connect(self._export_excel)
        self._export_page.export_csv_requested.connect(self._export_csv)
        self._stack.addWidget(self._export_page)       # 8 export

        # Loading overlay (sits over the whole window)
        self._loading = self._make_loading_overlay()

    def _build_header(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("Header")
        ly  = QHBoxLayout(bar)
        ly.setContentsMargins(16, 0, 16, 0)
        ly.setSpacing(10)

        logo = QLabel("⬡")
        logo.setStyleSheet("font-size:22px;color:#4A90E2;")
        title = QLabel("Analytics Compiler")
        title.setObjectName("AppTitle")
        ly.addWidget(logo)
        ly.addWidget(title)
        ly.addSpacing(16)

        self._query_input = QLineEdit()
        self._query_input.setObjectName("QueryInput")
        self._query_input.setPlaceholderText("Ask your analytics question… (Ctrl+Enter to run)")
        self._query_input.setFixedHeight(36)
        self._query_input.returnPressed.connect(self._run_from_header)
        # Ctrl+Enter also works via shortcut below
        ly.addWidget(self._query_input, stretch=1)

        self._run_btn = QPushButton("▶  Run")
        self._run_btn.setObjectName("RunBtn")
        self._run_btn.setFixedHeight(36)
        self._run_btn.setShortcut(QKeySequence("Ctrl+Return"))
        self._run_btn.clicked.connect(self._run_from_header)
        ly.addWidget(self._run_btn)

        voice_btn = QPushButton("🎤")
        voice_btn.setFixedHeight(36)
        voice_btn.setToolTip("Voice input")
        voice_btn.clicked.connect(self._start_voice)
        ly.addWidget(voice_btn)

        fav_btn = QPushButton("★")
        fav_btn.setFixedHeight(36)
        fav_btn.setToolTip("Save query as favorite")
        fav_btn.clicked.connect(self._save_fav)
        ly.addWidget(fav_btn)

        return bar

    def _build_menu(self):
        mb = self.menuBar()
        file_m = mb.addMenu("File")
        file_m.addAction(self._act("Load Dataset…", lambda: self._datasets_page._load_file(), "Ctrl+O"))
        file_m.addSeparator()
        file_m.addAction(self._act("Export PDF",   self._export_pdf))
        file_m.addAction(self._act("Export Excel", self._export_excel))
        file_m.addSeparator()
        file_m.addAction(self._act("Exit", self.close, "Ctrl+Q"))

        q_m = mb.addMenu("Query")
        q_m.addAction(self._act("Run Query",      self._run_from_header, "Ctrl+Return"))
        q_m.addAction(self._act("Save Favorite",  self._save_fav,        "Ctrl+D"))
        q_m.addAction(self._act("Clear Input",    lambda: self._query_input.clear()))

        v_m = mb.addMenu("View")
        for key in self.PAGE_KEYS:
            v_m.addAction(self._act(key.title(), lambda _, k=key: self._go(k)))

        h_m = mb.addMenu("Help")
        h_m.addAction(self._act("Query Reference", self._show_help))
        h_m.addAction(self._act("About",           self._show_about))

    def _build_status_bar(self):
        self._status = QStatusBar()
        self._status.showMessage("Ready — load a dataset and write a query")
        self.setStatusBar(self._status)

    def _make_loading_overlay(self) -> QWidget:
        ov = QWidget(self)
        ov.setStyleSheet("background: rgba(30,30,30,0.78);")
        ov.hide()
        ly = QVBoxLayout(ov)
        ly.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._prog = QProgressBar()
        self._prog.setRange(0, 0)
        self._prog.setFixedWidth(300)
        self._prog.setFixedHeight(4)
        ly.addWidget(self._prog)

        self._loading_lbl = QLabel("Compiling…")
        self._loading_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._loading_lbl.setStyleSheet(f"color:{THEME['txt2']};font-size:13px;margin-top:10px;")
        ly.addWidget(self._loading_lbl)
        return ov

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._loading.setGeometry(180, 52, self.width()-180, self.height()-52-24)

    # ── NAVIGATION ─────────────────────────────────────────

    def _go(self, key: str):
        idx = self.PAGE_KEYS.index(key)
        self._stack.setCurrentIndex(idx)
        self._sidebar.set_active(key)

    # ── QUERY EXECUTION ────────────────────────────────────

    def _run_from_header(self):
        q = self._query_input.text().strip()
        if q:
            # Auto-detect mode: if doesn't start with keywords, use NL
            first = q.split()[0].upper() if q.split() else ""
            mode = "query"
            if first not in ("SELECT", "LOAD", "FORECAST", "ANOMALY", "PREDICT", "KPI", "DESC", "EXPLAIN"):
                mode = "nl"
            self._load_and_run(q, mode=mode)

    def _load_and_run(self, query: str, mode: str = "query"):
        self._query = query
        self._query_input.setText(query)
        self._start_query(query, mode)

    def _load_query(self, query: str):
        self._query = query
        self._query_input.setText(query)

    def _start_query(self, query: str, mode: str = "query"):
        if self._worker and self._worker.isRunning():
            return
        self._loading.show(); self._loading.raise_()
        self._status.showMessage(f"Running…")
        self._run_btn.setEnabled(False)

        self._worker = QueryWorker(query, mode)
        self._worker.finished.connect(self._on_done)
        self._worker.error.connect(self._on_error)
        self._worker.progress.connect(self._on_progress)
        self._worker.start()

    def _on_progress(self, msg: str):
        self._loading_lbl.setText(msg)
        self._status.showMessage(msg)

    # ── AUTO-SWITCH LOGIC ──────────────────────────────────

    def _on_done(self, result: dict):
        self._loading.hide()
        self._run_btn.setEnabled(True)
        self._result = result

        try:
            df         = result.get("df")
            query_type = result.get("query_type","").lower()
            errors     = result.get("errors",[])
            rows       = len(df) if df is not None else 0
            ms         = result.get("exec_ms", 0)

            self._status.showMessage(
                f"✓  Done — {rows:,} rows · {ms:.0f} ms · {result.get('chart_type','—')}")

            # Feed all pages
            self._sql_page.set_sql(result.get("sql",""))
            self._ast_page.set_ast(result.get("ast_png"), result.get("ast_text",""))
            self._explain_page.show_result(result)

            # Always call load, even if df is None/empty (it will clear the table)
            self._results_page.load(df, result.get("kpis",[]))
            self._charts_page.load(result)

            # ── AUTO-SWITCH ──────────────────────────────────
            if errors and not (df is not None and not df.empty):
                # Syntax / semantic error → Explain
                self._go("explain")
            elif query_type in ("forecast","anomaly") or result.get("chart_type") in ("forecast","anomaly"):
                # Forecast / anomaly → Charts
                self._go("charts")
            elif df is not None and not df.empty:
                # Has table data:
                # Also go to charts if chart data produced, else results
                chart_path = result.get("chart")
                has_chart  = (chart_path and os.path.exists(chart_path)) if chart_path else False
                if has_chart or query_type in ("forecast","anomaly"):
                    self._go("charts")
                else:
                    self._go("results")
            else:
                self._go("explain")

            # History + dataset refresh
            add_entry(query=result.get("query", self._query),
                      sql=result.get("sql",""), row_count=rows, exec_ms=ms)
            self._history_page.refresh()
            self._home_page.refresh_datasets()
            self._datasets_page.refresh()
            self._export_page.refresh_favs()

        except Exception as e:
            print(f"UI Update Error: {e}")
            self._status.showMessage(f"⚠  Update error: {e}")
        finally:
            self._query_input.setFocus()

    def _on_error(self, msg: str):
        self._loading.hide()
        self._run_btn.setEnabled(True)
        self._status.showMessage(f"✗  Error: {msg}")
        self._explain_page.show_error(msg)
        self._results_page.load(None, [])  # Clear results on crash
        self._go("explain")
        self._query_input.setFocus()

    # ── SQL CONSOLE ────────────────────────────────────────

    def _run_raw_sql(self, sql: str):
        try:
            df = execute_sql(sql)
            self._results_page.load(df, [])
            self._charts_page.load({"df": df, "chart_type":"", "kpis":[]})
            self._go("results")
            self._status.showMessage(f"SQL executed — {len(df):,} rows")
        except Exception as e:
            QMessageBox.critical(self, "SQL Error", str(e))

    # ── VOICE ──────────────────────────────────────────────

    def _start_voice(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Voice Input")
        dlg.resize(360, 160)
        ly  = QVBoxLayout(dlg)
        lbl = QLabel("Click Start and speak your query.")
        lbl.setStyleSheet(f"color:{THEME['txt2']};")
        bar = QProgressBar(); bar.setRange(0,0); bar.hide()
        btn = QPushButton("Start Listening")
        from PyQt6.QtWidgets import QDialogButtonBox
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(dlg.reject)
        ly.addWidget(lbl); ly.addWidget(bar); ly.addWidget(btn); ly.addWidget(close)

        worker = [None]

        def start():
            bar.show()
            btn.setEnabled(False)
            lbl.setText("Listening…")
            w = VoiceWorker()
            worker[0] = w
            w.text_ready.connect(lambda t: (dlg.accept(), self._load_and_run(t,"nl")))
            w.status.connect(lbl.setText)
            w.stopped.connect(lambda: (bar.hide(), btn.setEnabled(True)))
            w.start()

        btn.clicked.connect(start)
        dlg.exec()
        if worker[0]: worker[0].stop()

    # ── FAVORITES ──────────────────────────────────────────

    def _save_fav(self):
        q = self._query.strip()
        if not q: return
        name, ok = QInputDialog.getText(self, "Save Favorite", "Name:")
        if ok and name:
            save_favorite(name, q)
            self._export_page.refresh_favs()
            self._status.showMessage(f"Saved: {name}")

    # ── EXPORT ─────────────────────────────────────────────

    def _export_pdf(self):
        if not self._result:
            QMessageBox.warning(self,"Export","Run a query first."); return
        path, _ = QFileDialog.getSaveFileName(self,"Export PDF","exports/report.pdf","PDF (*.pdf)")
        if path:
            try:
                r = self._result
                p = export_pdf(r.get("df"), title="AnalyticsQL Report",
                               sql=r.get("sql",""), explanation=r.get("explanation",""),
                               chart_path=r.get("chart"), filename=path)
                self._status.showMessage(f"Exported: {p}")
            except Exception as e:
                QMessageBox.critical(self,"Export Error",str(e))

    def _export_excel(self):
        if not self._result:
            QMessageBox.warning(self,"Export","Run a query first."); return
        path, _ = QFileDialog.getSaveFileName(self,"Export Excel","exports/results.xlsx","Excel (*.xlsx)")
        if path:
            try:
                p = export_excel(self._result.get("df"), filename=path)
                self._status.showMessage(f"Exported: {p}")
            except Exception as e:
                QMessageBox.critical(self,"Export Error",str(e))

    def _export_csv(self):
        df = self._result.get("df") if self._result else None
        if df is None:
            QMessageBox.warning(self,"Export","Run a query first."); return
        path, _ = QFileDialog.getSaveFileName(self,"Export CSV","exports/results.csv","CSV (*.csv)")
        if path:
            df.to_csv(path, index=False)
            self._status.showMessage(f"Exported: {path}")

    # ── PRELOAD ────────────────────────────────────────────

    def _preload(self):
        loaded = preload_sample_datasets()
        if loaded:
            self._home_page.refresh_datasets()
            self._datasets_page.refresh()
            self._status.showMessage(f"Datasets loaded: {', '.join(loaded)}")
        else:
            self._status.showMessage("Ready — load a dataset to begin")

    # ── HELP ───────────────────────────────────────────────

    def _show_help(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Query Language Reference")
        dlg.resize(680, 480)
        ly  = QVBoxLayout(dlg)
        txt = QPlainTextEdit()
        txt.setReadOnly(True)
        txt.setFont(QFont("Consolas",10))
        txt.setPlainText("""AnalyticsQL — Query Language Reference
========================================

SELECT + GROUP BY
  SELECT region, SUM(amount) FROM sales GROUP BY region ORDER BY 2 DESC;

JOIN
  SELECT c.customer_name, SUM(s.amount)
  FROM sales s JOIN customers c ON s.customer_id=c.id
  GROUP BY 1 ORDER BY 2 DESC LIMIT 10;

WHERE + HAVING
  SELECT region, AVG(amount) FROM sales
  WHERE year=2024 GROUP BY region HAVING AVG(amount)>500;

FORECAST
  FORECAST SUM(amount) FROM sales BY month FOR NEXT 6 MONTHS;

ANOMALY DETECT
  ANOMALY DETECT amount FROM sales;

PREDICT
  PREDICT revenue USING sales;

KPI
  KPI total_sales = SUM(amount);

LOAD
  LOAD 'data.csv' AS mydata;

Aggregates: SUM  AVG  COUNT  MIN  MAX
Joins:      INNER  LEFT  RIGHT  FULL OUTER
Order:      ASC  DESC
""")
        ly.addWidget(txt); dlg.exec()

    def _show_about(self):
        QMessageBox.about(self, "About AnalyticsQL",
            "<h2>AnalyticsQL Compiler v4.0</h2>"
            "<p>Clean redesign: fixed sidebar, auto-switch views, all chart types.<br>"
            "Compiler: Lexer → Parser → AST → Semantic → SQL<br>"
            "GUI: PyQt6  ·  Charts: matplotlib  ·  DB: SQLite</p>")

    # ── UTILS ──────────────────────────────────────────────

    def _act(self, label, slot=None, shortcut=None) -> QAction:
        a = QAction(label, self)
        if slot: a.triggered.connect(slot)
        if shortcut: a.setShortcut(QKeySequence(shortcut))
        return a


# ════════════════════════════════════════════════════════════
# ENTRY POINT
# ════════════════════════════════════════════════════════════
def main():
    for d in ("exports","history","favorites","config","models","database"):
        os.makedirs(d, exist_ok=True)

    app = QApplication(sys.argv)
    app.setApplicationName("AnalyticsQL Compiler")
    app.setApplicationVersion("4.0")
    app.setFont(QFont("Segoe UI", 10))

    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()