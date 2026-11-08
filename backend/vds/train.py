"""VDS training script: config -> registered candidate model in MLflow."""
import pandas as pd

from vds.config import Config


def extract(config: Config) -> pd.DataFrame:
    s = config.source
    df = pd.read_csv(s.path, usecols=[s.time_column, *config.features, config.target])
    df[s.time_column] = pd.to_datetime(df[s.time_column])
    if s.time_range:
        df = df[df[s.time_column].between(s.time_range.start, s.time_range.end)]
    if df.empty:
        raise ValueError(f"no rows in {s.path} for time_range {s.time_range}")
    df = df.sort_values(s.time_column).reset_index(drop=True)
    return df[[s.time_column, *config.features, config.target]]


def split(df: pd.DataFrame, config: Config) -> tuple[pd.DataFrame, pd.DataFrame]:
    n_test = round(len(df) * config.split.test_ratio)
    gap = config.horizon if config.task == "forecast" else 0
    return df.iloc[: len(df) - n_test - gap], df.iloc[len(df) - n_test:]
