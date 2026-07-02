"""
insight_engine.py — KPI extraction and data insights from query results.
"""
import pandas as pd
import numpy as np
from typing import Dict, List


def generate_kpis(df: pd.DataFrame) -> List[Dict]:
    """
    Extract KPI cards from result dataframe.
    Each KPI is a dict: {label, value, icon, delta (optional)}.
    """
    kpis = []
    if df is None or df.empty:
        return kpis

    numeric_cols = [c for c in df.columns
                    if pd.to_numeric(df[c], errors='coerce').notna().sum() > 0]
    text_cols    = [c for c in df.columns if c not in numeric_cols]

    for col in numeric_cols[:4]:  # max 4 KPI cards
        series = pd.to_numeric(df[col], errors='coerce').dropna()
        if series.empty:
            continue

        total   = series.sum()
        average = series.mean()
        maximum = series.max()
        minimum = series.min()
        count   = len(df)

        kpis.append({"label": f"Total {col.replace('_',' ').title()}",
                      "value": f"{total:,.2f}", "icon": "∑"})
        kpis.append({"label": f"Avg {col.replace('_',' ').title()}",
                      "value": f"{average:,.2f}", "icon": "~"})
        kpis.append({"label": f"Max {col.replace('_',' ').title()}",
                      "value": f"{maximum:,.2f}", "icon": "▲"})
        kpis.append({"label": "Row Count", "value": f"{count:,}", "icon": "#"})
        break  # one numeric column is enough for KPI cards

    return kpis


def generate_insights(df: pd.DataFrame) -> str:
    """Generate human-readable text insights."""
    if df is None or df.empty:
        return "No data returned."

    lines = []
    rows  = len(df)
    lines.append(f"📊 {rows} row{'s' if rows != 1 else ''} returned.")

    numeric_cols = [c for c in df.columns
                    if pd.to_numeric(df[c], errors='coerce').notna().sum() > len(df) * 0.5]
    text_cols    = [c for c in df.columns if c not in numeric_cols]

    for col in numeric_cols[:2]:
        series = pd.to_numeric(df[col], errors='coerce').dropna()
        if series.empty:
            continue
        max_idx = series.idxmax()
        min_idx = series.idxmin()

        label_col = text_cols[0] if text_cols else None
        max_label = df.loc[max_idx, label_col] if label_col else max_idx
        min_label = df.loc[min_idx, label_col] if label_col else min_idx

        lines.append(f"▲ Highest {col.replace('_',' ')}: {max_label} = {series[max_idx]:,.2f}")
        lines.append(f"▼ Lowest  {col.replace('_',' ')}: {min_label} = {series[min_idx]:,.2f}")
        lines.append(f"~ Average {col.replace('_',' ')}: {series.mean():,.2f}")
        lines.append(f"∑ Total   {col.replace('_',' ')}: {series.sum():,.2f}")

        # Trend direction
        if len(series) >= 3:
            diff = series.iloc[-1] - series.iloc[0]
            trend = "📈 upward" if diff > 0 else ("📉 downward" if diff < 0 else "→ flat")
            lines.append(f"Trend: {trend} ({diff:+,.2f})")

    return "\n".join(lines)
