"""
ml_engine.py — Lightweight ML: anomaly detection (z-score) and k-means clustering.
Pure NumPy — no sklearn required.
"""
import numpy as np
import pandas as pd
from typing import List, Tuple


# ---- Anomaly Detection (Z-Score) ----

def anomaly_detect_zscore(df: pd.DataFrame, column: str, threshold: float = 2.5) -> pd.DataFrame:
    """
    Flag rows where column value deviates more than `threshold` standard deviations.
    Adds 'anomaly_score' and 'is_anomaly' columns to a copy of df.
    """
    result = df.copy()
    vals   = pd.to_numeric(result[column], errors='coerce').fillna(0).values.astype(float)
    mean   = np.mean(vals)
    std    = np.std(vals)
    if std == 0:
        result['anomaly_score'] = 0.0
        result['is_anomaly']    = False
        return result
    scores = np.abs((vals - mean) / std)
    result['anomaly_score'] = np.round(scores, 3)
    result['is_anomaly']    = scores > threshold
    return result


# ---- K-Means Clustering (pure NumPy) ----

def kmeans(X: np.ndarray, k: int, max_iter: int = 100) -> Tuple[np.ndarray, np.ndarray]:
    """
    Simple k-means clustering.
    Returns (labels, centroids).
    """
    n = X.shape[0]
    if n < k:
        k = n
    # Initialize centroids by choosing k random points
    rng       = np.random.default_rng(42)
    idx       = rng.choice(n, k, replace=False)
    centroids = X[idx].copy().astype(float)
    labels    = np.zeros(n, dtype=int)

    for _ in range(max_iter):
        # Assignment step
        dists = np.array([np.linalg.norm(X - c, axis=1) for c in centroids])
        new_labels = np.argmin(dists, axis=0)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        # Update step
        for i in range(k):
            members = X[labels == i]
            if len(members) > 0:
                centroids[i] = members.mean(axis=0)
    return labels, centroids


def cluster_dataframe(df: pd.DataFrame, numeric_cols: List[str], k: int = 3) -> pd.DataFrame:
    """
    Cluster rows by numeric columns.
    Adds 'cluster' column to a copy of df.
    """
    result = df.copy()
    data   = result[numeric_cols].fillna(0).values.astype(float)
    # Normalize
    col_std = data.std(axis=0)
    col_std[col_std == 0] = 1.0
    data_norm = (data - data.mean(axis=0)) / col_std

    labels, _ = kmeans(data_norm, k)
    result['cluster'] = labels
    return result


def run_anomaly(df: pd.DataFrame, column: str) -> dict:
    """Convenience wrapper — returns summary dict."""
    result_df = anomaly_detect_zscore(df, column)
    n_anomalies = int(result_df['is_anomaly'].sum())
    return {
        "dataframe":   result_df,
        "n_anomalies": n_anomalies,
        "column":      column,
        "summary":     f"Found {n_anomalies} anomalies in '{column}' out of {len(df)} rows.",
    }
