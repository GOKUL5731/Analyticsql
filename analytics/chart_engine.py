"""
chart_engine.py — Auto-recommending chart generator using matplotlib.
Chooses chart type from data shape, generates and saves PNG.
"""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.figure import Figure

CHART_DIR = "exports"


def _setup_dark_style(fig: Figure):
    """Apply dark theme to a matplotlib figure."""
    fig.patch.set_facecolor("#1e1e1e")
    for ax in fig.axes:
        ax.set_facecolor("#2b2b2b")
        ax.tick_params(colors="#cccccc", labelsize=9)
        ax.xaxis.label.set_color("#cccccc")
        ax.yaxis.label.set_color("#cccccc")
        ax.title.set_color("#ffffff")
        for spine in ax.spines.values():
            spine.set_edgecolor("#444444")


COLORS = ["#4A90E2", "#E67E22", "#2ECC71", "#9B59B6",
          "#1ABC9C", "#E74C3C", "#F1C40F", "#3498DB"]


def bar_chart(df: pd.DataFrame, x_col: str, y_col: str, title: str, output: str) -> str:
    fig, ax = plt.subplots(figsize=(9, 5))
    x_vals  = df[x_col].astype(str).tolist()[:20]
    y_vals  = pd.to_numeric(df[y_col], errors='coerce').fillna(0).tolist()[:20]
    bars    = ax.bar(x_vals, y_vals, color=COLORS[:len(x_vals)], edgecolor="none", width=0.6)
    ax.set_xlabel(x_col.replace("_", " ").title())
    ax.set_ylabel(y_col.replace("_", " ").title())
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    plt.xticks(rotation=30, ha="right")
    # Value labels on bars
    for bar in bars:
        h = bar.get_height()
        ax.annotate(f"{h:,.0f}", xy=(bar.get_x() + bar.get_width() / 2, h),
                    xytext=(0, 4), textcoords="offset points", ha='center',
                    fontsize=8, color="#cccccc")
    _setup_dark_style(fig)
    plt.tight_layout()
    fig.savefig(output, dpi=110, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return output


def line_chart(df: pd.DataFrame, x_col: str, y_col: str, title: str, output: str) -> str:
    fig, ax = plt.subplots(figsize=(9, 5))
    x_vals  = df[x_col].astype(str).tolist()
    y_vals  = pd.to_numeric(df[y_col], errors='coerce').fillna(0).tolist()
    ax.plot(x_vals, y_vals, color="#4A90E2", linewidth=2.5, marker="o", markersize=5)
    ax.fill_between(range(len(x_vals)), y_vals, alpha=0.15, color="#4A90E2")
    ax.set_xlabel(x_col.replace("_", " ").title())
    ax.set_ylabel(y_col.replace("_", " ").title())
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    plt.xticks(range(len(x_vals)), x_vals, rotation=30, ha="right")
    _setup_dark_style(fig)
    plt.tight_layout()
    fig.savefig(output, dpi=110, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return output


def pie_chart(df: pd.DataFrame, label_col: str, value_col: str, title: str, output: str) -> str:
    fig, ax = plt.subplots(figsize=(7, 7))
    labels  = df[label_col].astype(str).tolist()[:10]
    values  = pd.to_numeric(df[value_col], errors='coerce').fillna(0).abs().tolist()[:10]
    wedges, texts, autotexts = ax.pie(
        values, labels=labels, colors=COLORS * 3,
        autopct="%1.1f%%", startangle=140,
        textprops={"color": "#cccccc", "fontsize": 9}
    )
    for at in autotexts:
        at.set_color("white")
    ax.set_title(title, fontsize=13, fontweight="bold", color="white", pad=12)
    _setup_dark_style(fig)
    fig.savefig(output, dpi=110, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return output


def scatter_chart(df: pd.DataFrame, x_col: str, y_col: str, title: str, output: str) -> str:
    fig, ax = plt.subplots(figsize=(8, 6))
    xv = pd.to_numeric(df[x_col], errors='coerce').fillna(0)
    yv = pd.to_numeric(df[y_col], errors='coerce').fillna(0)
    ax.scatter(xv, yv, alpha=0.6, color="#4A90E2", edgecolors="none", s=60)
    # Trend line
    if len(xv) > 2:
        m, b = np.polyfit(xv, yv, 1)
        xsorted = np.sort(xv)
        ax.plot(xsorted, m * xsorted + b, color="#E67E22", linewidth=1.5, linestyle="--")
    ax.set_xlabel(x_col.replace("_", " ").title())
    ax.set_ylabel(y_col.replace("_", " ").title())
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    _setup_dark_style(fig)
    plt.tight_layout()
    fig.savefig(output, dpi=110, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return output


def forecast_chart(historical: list, forecast: list,
                   lower: list, upper: list,
                   title: str, output: str) -> str:
    """Forecast line chart with confidence band."""
    fig, ax = plt.subplots(figsize=(10, 5))
    n_hist = len(historical)
    n_fore = len(forecast)
    x_hist = list(range(n_hist))
    x_fore = list(range(n_hist, n_hist + n_fore))

    ax.plot(x_hist, historical, color="#4A90E2", linewidth=2, label="Historical")
    ax.plot(x_fore, forecast,   color="#E67E22", linewidth=2, linestyle="--", label="Forecast")
    ax.fill_between(x_fore, lower, upper, alpha=0.2, color="#E67E22", label="Confidence Band")
    ax.axvline(x=n_hist - 0.5, color="#888888", linestyle=":", linewidth=1)
    ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
    ax.legend(framealpha=0.15, labelcolor="white")
    _setup_dark_style(fig)
    plt.tight_layout()
    fig.savefig(output, dpi=110, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return output


def create_chart(df: pd.DataFrame, chart_type: str = "auto",
                 output_file: str = None) -> str | None:
    """
    Main entry point.
    Chooses chart type from `chart_type` string or auto-detects from df shape.
    Returns file path of saved PNG or None on failure.
    """
    if df is None or df.empty or len(df.columns) < 1:
        return None

    os.makedirs(CHART_DIR, exist_ok=True)
    if output_file is None:
        output_file = os.path.join(CHART_DIR, "chart.png")

    cols   = df.columns.tolist()
    n_cols = len(cols)

    # Auto-detect chart type
    if chart_type == "auto" or chart_type == "table":
        num_cols = [c for c in cols if pd.to_numeric(df[c], errors='coerce').notna().sum() > len(df) * 0.5]
        cat_cols = [c for c in cols if c not in num_cols]
        if len(cat_cols) == 1 and len(num_cols) == 1:
            chart_type = "bar"
        elif len(num_cols) >= 2 and len(cat_cols) == 0:
            chart_type = "scatter"
        elif len(cat_cols) == 1 and len(num_cols) == 0:
            return None
        else:
            chart_type = "bar"

    try:
        title_parts = [c.replace("_", " ").title() for c in cols[:3]]
        title = " by ".join(title_parts[:2]) if len(title_parts) >= 2 else title_parts[0]

        if chart_type == "bar" and n_cols >= 2:
            return bar_chart(df, cols[0], cols[1], title, output_file)
        elif chart_type == "line" and n_cols >= 2:
            return line_chart(df, cols[0], cols[1], title, output_file)
        elif chart_type == "pie" and n_cols >= 2:
            return pie_chart(df, cols[0], cols[1], title, output_file)
        elif chart_type == "scatter" and n_cols >= 2:
            return scatter_chart(df, cols[0], cols[1], title, output_file)
        elif chart_type == "bar" and n_cols >= 1:
            # Single numeric column as bar
            df_temp = df.reset_index()
            return bar_chart(df_temp, df_temp.columns[0], cols[0], title, output_file)
        else:
            return bar_chart(df, cols[0], cols[-1], title, output_file)
    except Exception as e:
        print(f"Chart error: {e}")
        return None
