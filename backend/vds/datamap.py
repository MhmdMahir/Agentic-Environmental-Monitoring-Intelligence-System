"""Data map: what a table's columns mean, and reshaping it into one wide frame per group."""
import re
from collections.abc import Callable
from typing import Literal

import pandas as pd
from pydantic import BaseModel


Ask = Callable[[str, type[BaseModel]], BaseModel]  # (prompt, schema) -> schema instance; the only AI boundary

DATAMAP_PROMPT = """You are reading a table of time-series data. Describe its layout.
- time_column: the column holding timestamps.
- group_column: the column naming the entity that gets its own forecast model (station, sensor, site, device).
  null if every row belongs to the same entity. Pick the column a person would use to name the place
  (e.g. station_name), not a numeric id. Prefer the column that groups ALL measurements of one place together:
  a per-sensor id that differs for each measurement is NOT the group column.
- layout: "long" if one column names the measurement (e.g. parameter = pm25) and another holds its value;
  "wide" if each measurement has its own column.
- long_name_column / long_value_column: for "long" only, the measurement-name column and the value column.
Use exact column names from the table.

"""


class DataMap(BaseModel):
    time_column: str
    group_column: str | None
    layout: Literal["long", "wide"]
    long_name_column: str | None = None
    long_value_column: str | None = None


def to_wide(df: pd.DataFrame, dm: DataMap) -> pd.DataFrame:
    """One row per (time, group), one numeric column per measurement. Time is UTC, rows sorted."""
    df = df.copy()
    df[dm.time_column] = pd.to_datetime(df[dm.time_column], utc=True, format="mixed")
    keys = [dm.time_column] + ([dm.group_column] if dm.group_column else [])
    if dm.layout == "long":
        df[dm.long_value_column] = pd.to_numeric(df[dm.long_value_column], errors="coerce")
        wide = df.pivot_table(index=keys, columns=dm.long_name_column, values=dm.long_value_column,
                              aggfunc="mean").reset_index()
        wide.columns.name = None
    else:
        numeric = [c for c in df.columns if c not in keys and pd.api.types.is_numeric_dtype(df[c])]
        wide = df[keys + numeric].groupby(keys, as_index=False).mean()
    return wide.sort_values(keys).reset_index(drop=True)


def measurements(wide: pd.DataFrame, dm: DataMap) -> list[str]:
    return [c for c in wide.columns if c not in (dm.time_column, dm.group_column)
            and pd.api.types.is_numeric_dtype(wide[c])]


def groups(wide: pd.DataFrame, dm: DataMap) -> list[str]:
    return sorted(wide[dm.group_column].astype(str).unique()) if dm.group_column else []


def infer_frequency(wide: pd.DataFrame, dm: DataMap) -> pd.Timedelta:
    t = wide.groupby(dm.group_column)[dm.time_column] if dm.group_column else wide[dm.time_column]
    diffs = t.diff().dropna()
    return diffs[diffs > pd.Timedelta(0)].mode().iloc[0]


def group_frame(wide: pd.DataFrame, dm: DataMap, group: str | None, freq: pd.Timedelta) -> pd.DataFrame:
    """One group on a regular time grid; missing slots become NaN rows."""
    g = wide[wide[dm.group_column].astype(str) == group] if dm.group_column else wide
    g = g.drop(columns=[dm.group_column]) if dm.group_column else g
    return g.resample(freq, on=dm.time_column).mean(numeric_only=True).reset_index()


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")


def infer_datamap(df: pd.DataFrame, ask: Ask) -> DataMap:
    """AI reads the layout; code checks every name it gave is real before anyone relies on it."""
    info = "\n".join(f"- {c}: {df[c].dtype}, {df[c].nunique()} unique" for c in df.columns)
    dm = ask(f"{DATAMAP_PROMPT}Columns:\n{info}\n\nFirst rows:\n{df.head(20).to_csv(index=False)}", DataMap)
    named = {"time_column": dm.time_column, "group_column": dm.group_column,
             "long_name_column": dm.long_name_column, "long_value_column": dm.long_value_column}
    for field, col in named.items():
        if col is not None and col not in df.columns:
            raise ValueError(f"{field} '{col}' is not a column of the table")
    try:
        pd.to_datetime(df[dm.time_column].head(100), utc=True, format="mixed")
    except (ValueError, TypeError):
        raise ValueError(f"time_column '{dm.time_column}' does not hold timestamps")
    if dm.layout == "long" and not (dm.long_name_column and dm.long_value_column):
        raise ValueError("layout 'long' needs long_name_column and long_value_column")
    if not measurements(to_wide(df, dm), dm):
        raise ValueError("no numeric measurements found with this data map")
    return dm
