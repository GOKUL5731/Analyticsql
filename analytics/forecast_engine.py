"""
forecast_engine.py — Time-series forecasting using pure NumPy.
Supports: moving average, linear regression, exponential smoothing.
"""
import numpy as np
from typing import Tuple, List


def moving_average(series: np.ndarray, window: int = 3) -> np.ndarray:
    """Simple moving average."""
    result = np.full(len(series), np.nan)
    for i in range(window - 1, len(series)):
        result[i] = np.mean(series[i - window + 1: i + 1])
    return result


def linear_forecast(series: np.ndarray, n_ahead: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Fit a linear trend and project n_ahead steps ahead.
    Returns (forecast_values, lower_bound, upper_bound).
    """
    n = len(series)
    x = np.arange(n, dtype=float)
    # Polynomial fit degree 1
    coeffs = np.polyfit(x, series, 1)
    trend_fn = np.poly1d(coeffs)

    x_future = np.arange(n, n + n_ahead, dtype=float)
    forecast  = trend_fn(x_future)

    # Simple confidence band: ±1.5 * std of residuals
    residuals = series - trend_fn(x)
    std_err   = np.std(residuals) * 1.5
    return forecast, forecast - std_err, forecast + std_err


def exponential_smoothing(series: np.ndarray, alpha: float, n_ahead: int) -> np.ndarray:
    """Single exponential smoothing, project n_ahead flat."""
    smoothed = np.zeros(len(series))
    smoothed[0] = series[0]
    for i in range(1, len(series)):
        smoothed[i] = alpha * series[i] + (1 - alpha) * smoothed[i - 1]
    last = smoothed[-1]
    return np.full(n_ahead, last)


def run_forecast(series: List[float], n_ahead: int = 6, method: str = "linear"):
    """
    Main entry point.
    Returns dict with:
        historical, forecast, lower, upper, method
    """
    arr = np.array(series, dtype=float)
    # Remove NaN
    arr = arr[~np.isnan(arr)]
    if len(arr) < 3:
        flat = np.full(n_ahead, arr[-1] if len(arr) > 0 else 0.0)
        return {
            "historical": arr.tolist(),
            "forecast":   flat.tolist(),
            "lower":      flat.tolist(),
            "upper":      flat.tolist(),
            "method":     "flat",
        }

    if method == "moving_average":
        window   = min(3, len(arr))
        ma       = moving_average(arr, window)
        last_ma  = ma[~np.isnan(ma)][-1]
        forecast = np.full(n_ahead, last_ma)
        std      = np.std(arr) * 1.0
        return {
            "historical": arr.tolist(),
            "forecast":   forecast.tolist(),
            "lower":      (forecast - std).tolist(),
            "upper":      (forecast + std).tolist(),
            "method":     "moving_average",
        }
    elif method == "exponential":
        alpha    = 0.3
        forecast = exponential_smoothing(arr, alpha, n_ahead)
        std      = np.std(arr) * 1.0
        return {
            "historical": arr.tolist(),
            "forecast":   forecast.tolist(),
            "lower":      (forecast - std).tolist(),
            "upper":      (forecast + std).tolist(),
            "method":     "exponential_smoothing",
        }
    else:  # linear (default)
        forecast, lower, upper = linear_forecast(arr, n_ahead)
        return {
            "historical": arr.tolist(),
            "forecast":   forecast.tolist(),
            "lower":      lower.tolist(),
            "upper":      upper.tolist(),
            "method":     "linear_regression",
        }
