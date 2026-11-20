"""Synthetic stand-in for the UCI Occupancy CSV, so VDS tests need no network."""
from pathlib import Path

import numpy as np
import pandas as pd


def make_csv(path: Path, rows: int = 600, seed: int = 0) -> Path:
    rng = np.random.default_rng(seed)
    t = pd.date_range("2015-02-04 00:00", periods=rows, freq="1min")
    phase = np.arange(rows) / 120 * 2 * np.pi  # 2-hour "day" so a small sample sees several cycles
    occ = (np.sin(phase) > 0.6).astype(int)  # ~30% occupied
    temp = 21 + 1.5 * np.sin(phase) + rng.normal(0, 0.1, rows)
    hum = 27 + rng.normal(0, 0.5, rows)
    pd.DataFrame({
        "date": t.strftime("%Y-%m-%d %H:%M:%S"),
        "Temperature": temp.round(3),
        "Humidity": hum.round(3),
        "Light": np.where(occ, 450, 0) + rng.normal(0, 5, rows).round(1),
        "CO2": (450 + 300 * occ + rng.normal(0, 20, rows)).round(1),
        "HumidityRatio": (hum * 0.00017).round(6),
        "Occupancy": occ,
    }).to_csv(path, index=False)
    return path


def make_long_csv(path: Path, days: int = 30, sparse_days: int = 5, seed: int = 0) -> Path:
    """OpenAQ-shaped long table: one row per station x parameter x hour."""
    rng = np.random.default_rng(seed)
    rows = []
    for station, n_days in [("A", days), ("B", days), ("Sparse", sparse_days)]:
        t = pd.date_range("2026-09-01", periods=n_days * 24, freq="1h")
        cycle = np.sin(np.arange(len(t)) / 24 * 2 * np.pi)
        values = {
            "pm25": 30 + 10 * cycle + rng.normal(0, 2, len(t)),
            "temperature": 28 + 3 * cycle + rng.normal(0, 0.5, len(t)),
            "relativehumidity": 75 + rng.normal(0, 5, len(t)),
        }
        for param, v in values.items():
            df = pd.DataFrame({"datetime_utc": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "station_name": station,
                               "parameter": param, "value": v.round(2), "unit": "x"})
            if station == "A" and param == "pm25":
                df = df.drop(df.sample(frac=0.05, random_state=seed).index)
            rows.append(df)
    pd.concat(rows).to_csv(path, index=False)
    return path
