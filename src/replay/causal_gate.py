"""Timestamp-aware causal telemetry gate and online alert onset detector."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.data.rcaeval_adapter import IncidentRecord


class CausalTelemetryGate:
    """Enforces strict causal prefix slicing: available_time <= decision_time."""

    def __init__(self, simulated_ingestion_delay: float = 0.0) -> None:
        if simulated_ingestion_delay < 0:
            raise ValueError("simulated_ingestion_delay must be >= 0")
        self.simulated_ingestion_delay = simulated_ingestion_delay

    def slice_prefix(self, record: IncidentRecord, decision_time: float) -> pd.DataFrame:
        """Return only telemetry records available at or before decision_time."""
        df = record.telemetry
        available_time = df["event_time"] + self.simulated_ingestion_delay
        mask = available_time <= decision_time
        return df.loc[mask].copy()


def detect_causal_alert_onset(
    record: IncidentRecord,
    min_baseline_points: int = 30,
    z_threshold: float = 4.0,
    min_anomalous_cols: int = 2,
    consecutive_steps: int = 1,
    baseline_window: int = 120,
    recent_window: int = 5,
    exclude_cumulative: bool = True,
) -> float | None:
    """Causal online alert detector scanning forward from start of telemetry.

    Uses strictly causal rolling past statistics (t_obs <= t) to avoid future leakage
    and avoid false alarms from slow non-stationary drift or cumulative '-total' counters.
    Returns the timestamp of the first triggering confirmation step, or None if missed.
    """
    df = record.telemetry
    if len(df) <= min_baseline_points:
        return None

    times = df["event_time"].to_numpy()
    feature_cols = [c for c in df.columns if c != "event_time"]
    if exclude_cumulative:
        non_cum = [c for c in feature_cols if not c.lower().endswith("total") and "-total" not in c.lower()]
        if non_cum:
            feature_cols = non_cum
    if not feature_cols:
        return None

    sub = df[feature_cols].astype(float)
    win = max(10, min(baseline_window, len(df) - 1))
    min_p = max(5, min(min_baseline_points // 2, win))
    rec_w = max(1, recent_window)

    # Strictly causal: baseline ends at idx - rec_w, recent ends at idx
    rmed = sub.rolling(win, min_periods=min_p).median().shift(rec_w)
    rmad = (sub - rmed).abs().rolling(win, min_periods=min_p).median().shift(rec_w)
    rstd = sub.rolling(win, min_periods=min_p).std().shift(rec_w)

    rmed_arr = rmed.to_numpy()
    rmad_arr = rmad.to_numpy()
    rstd_arr = rstd.to_numpy()

    scale = np.where(rmad_arr > 1e-6, 1.4826 * rmad_arr, rstd_arr)
    floor = np.maximum(1e-3, 0.05 * np.abs(rmed_arr))
    scale = np.maximum(scale, floor)

    rec_med = sub.rolling(rec_w, min_periods=1).median().to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.abs((rec_med - rmed_arr) / scale)
    n_anom = np.nansum(z >= z_threshold, axis=1)

    streak = 0
    for idx in range(min_baseline_points, len(df)):
        if int(n_anom[idx]) >= min_anomalous_cols:
            streak += 1
            if streak >= consecutive_steps:
                return float(times[idx])
        else:
            streak = 0
    return None
