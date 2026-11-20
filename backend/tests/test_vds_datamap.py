import pandas as pd
import pytest
from vds_fixture import make_long_csv

from vds.datamap import (DataMap, group_frame, groups, infer_datamap, infer_frequency, measurements, slug,
                         to_wide)

LONG = DataMap(time_column="datetime_utc", group_column="station_name", layout="long",
               long_name_column="parameter", long_value_column="value")


def test_to_wide_pivots_long(tmp_path):
    w = to_wide(pd.read_csv(make_long_csv(tmp_path / "l.csv")), LONG)
    assert set(measurements(w, LONG)) == {"pm25", "temperature", "relativehumidity"}
    assert set(groups(w, LONG)) == {"A", "B", "Sparse"}
    assert str(w["datetime_utc"].dt.tz) == "UTC"


def test_to_wide_averages_duplicates(tmp_path):
    df = pd.read_csv(make_long_csv(tmp_path / "l.csv"))
    first = df.iloc[0]
    dup = df.iloc[[0]].assign(value=first["value"] + 10)
    w = to_wide(pd.concat([df, dup]), LONG)
    row = w[(w.station_name == first.station_name) & (w.datetime_utc == pd.Timestamp(first.datetime_utc))]
    assert row[first.parameter].item() == pytest.approx(first["value"] + 5)


def test_to_wide_handles_mixed_time_formats():
    df = pd.DataFrame({"t": ["2026-01-01 01:00:00+00:00", "2026-01-01T00:00:00Z"], "x": [2.0, 1.0]})
    w = to_wide(df, DataMap(time_column="t", group_column=None, layout="wide"))
    assert w["t"].is_monotonic_increasing and len(w) == 2 and w["x"].tolist() == [1.0, 2.0]


def test_frequency_and_group_frame_resample(tmp_path):
    w = to_wide(pd.read_csv(make_long_csv(tmp_path / "l.csv")), LONG)
    f = infer_frequency(w, LONG)
    assert f == pd.Timedelta("1h")
    g = group_frame(w, LONG, "A", f)
    assert "station_name" not in g.columns
    assert g["datetime_utc"].diff().dropna().eq(f).all()
    assert 0.03 < g["pm25"].isna().mean() < 0.07


def test_slug():
    assert slug("Taman Tun Dr. Ismail") == "taman-tun-dr-ismail"


def test_infer_datamap_returns_valid_map(tmp_path):
    df = pd.read_csv(make_long_csv(tmp_path / "l.csv"))
    assert infer_datamap(df, lambda prompt, schema: LONG) == LONG


def test_infer_datamap_prompt_shows_columns(tmp_path):
    df = pd.read_csv(make_long_csv(tmp_path / "l.csv"))
    seen = {}
    infer_datamap(df, lambda p, s: seen.setdefault("p", p) and LONG)
    assert "station_name" in seen["p"] and "parameter" in seen["p"]


def test_infer_datamap_rejects_hallucinated_column(tmp_path):
    df = pd.read_csv(make_long_csv(tmp_path / "l.csv"))
    with pytest.raises(ValueError, match="site"):
        infer_datamap(df, lambda p, s: LONG.model_copy(update={"group_column": "site"}))


def test_infer_datamap_rejects_unparseable_time(tmp_path):
    df = pd.read_csv(make_long_csv(tmp_path / "l.csv"))
    with pytest.raises(ValueError, match="time_column"):
        infer_datamap(df, lambda p, s: LONG.model_copy(update={"time_column": "parameter"}))
