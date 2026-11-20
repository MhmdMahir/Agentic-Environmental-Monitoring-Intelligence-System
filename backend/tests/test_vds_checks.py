import pandas as pd
from vds_fixture import make_long_csv

from vds.checks import run_checks
from vds.datamap import DataMap, group_frame, to_wide

LONG = DataMap(time_column="datetime_utc", group_column="station_name", layout="long",
               long_name_column="parameter", long_value_column="value")


def frame(tmp_path, station):
    w = to_wide(pd.read_csv(make_long_csv(tmp_path / "l.csv")), LONG)
    return group_frame(w, LONG, station, pd.Timedelta("1h"))


def test_good_station_passes(tmp_path):
    r = run_checks(frame(tmp_path, "A"), "datetime_utc", "pm25", 24)
    assert r.ok and r.features[0] == "temperature" and "relativehumidity" not in r.features
    assert r.autocorr > 0.3 and not r.warnings


def test_sparse_station_fails_history(tmp_path):
    g = frame(tmp_path, "Sparse")
    r = run_checks(g, "datetime_utc", "pm25", 24)
    assert not r.ok and r.max_horizon_rows == g["pm25"].notna().sum() // 20


def test_gaps_warn(tmp_path):
    g = frame(tmp_path, "B")
    g.loc[g.sample(frac=0.3, random_state=0).index, "pm25"] = None
    assert any("missing" in w for w in run_checks(g, "datetime_utc", "pm25", 24).warnings)


def test_low_autocorr_warns(tmp_path):
    g = frame(tmp_path, "A")
    r = run_checks(g, "datetime_utc", "relativehumidity", 24)
    assert any("barely repeats" in w for w in r.warnings)


def test_no_correlated_feature_falls_back_to_best(tmp_path):
    g = frame(tmp_path, "A")[["datetime_utc", "pm25", "relativehumidity"]]
    r = run_checks(g, "datetime_utc", "pm25", 24)
    assert r.features == ["relativehumidity"] and any("anyway" in w for w in r.warnings)
