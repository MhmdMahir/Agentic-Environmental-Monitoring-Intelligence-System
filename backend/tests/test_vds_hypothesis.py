import pandas as pd
from vds_fixture import make_long_csv

from vds.config import Config
from vds.datamap import DataMap, infer_frequency, to_wide
from vds.hypothesis import Request, build, clarifying_questions, defaults, missing_slots, parse

LONG = DataMap(time_column="datetime_utc", group_column="station_name", layout="long",
               long_name_column="parameter", long_value_column="value")


def setup(tmp_path):
    w = to_wide(pd.read_csv(make_long_csv(tmp_path / "l.csv")), LONG)
    return w, infer_frequency(w, LONG)


def test_parse_moves_unknown_names():
    fake = lambda p, s: Request(target="pm25", groups=["Cheras"])
    r = parse("pm25 in Cheras", Request(), ["pm25"], ["A", "B"], fake)
    assert r.groups == [] and r.unknown_names == ["Cheras"]


def test_parse_rejects_hallucinated_target():
    fake = lambda p, s: Request(target="pm10", groups=["A"])
    r = parse("pm10 at A", Request(), ["pm25"], ["A"], fake)
    assert r.target is None and r.unknown_names == ["pm10"] and r.groups == ["A"]


def test_missing_slots_and_questions():
    r = Request(target="pm25", horizon="6h")
    assert missing_slots(r, has_groups=True) == ["groups", "tolerance"]
    assert missing_slots(r, has_groups=False) == ["tolerance"]
    q = clarifying_questions(["groups", "tolerance"], "pm25", {"groups": ["A"], "tolerance": 3.0, "horizon": "24h"})
    assert "1." in q and "2." in q and "MAE" not in q and "±3" in q


def test_defaults_pick_group_with_most_data(tmp_path):
    w, _ = setup(tmp_path)
    d = defaults(w, LONG, "pm25")
    assert d["horizon"] == "24h" and d["groups"] == ["B"] and d["tolerance"] == 3.0


def test_build_good_station_valid_config(tmp_path):
    w, f = setup(tmp_path)
    [d] = build(Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0), w, LONG, f, tmp_path, "q")
    c = Config.model_validate(d.config)
    assert c.horizon == 24 and c.evaluation.thresholds["mae"].max == 3.0 and c.meta.prompt == "q"
    assert c.features[0] == "temperature" and (tmp_path / "a.csv").exists()
    assert "We believe" in d.card and "24h" in d.card and "MAE" not in d.card


def test_build_respects_exclude_features(tmp_path):
    w, f = setup(tmp_path)
    r = Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0, exclude_features=["temperature"])
    [d] = build(r, w, LONG, f, tmp_path, "q")
    assert "temperature" not in d.config["features"] and d.config["features"]


def test_build_blocks_sparse_station(tmp_path):
    w, f = setup(tmp_path)
    [d] = build(Request(target="pm25", groups=["Sparse"], horizon="7D", tolerance=3.0), w, LONG, f, tmp_path, "q")
    assert d.config is None and "B" in d.blocked_reason


def test_build_blocks_horizon_below_frequency(tmp_path):
    w, f = setup(tmp_path)
    [d] = build(Request(target="pm25", groups=["A"], horizon="10min", tolerance=3.0), w, LONG, f, tmp_path, "q")
    assert d.config is None and "1 hour" in d.blocked_reason


def test_model_name_is_slugged(tmp_path):
    w, f = setup(tmp_path)
    w["station_name"] = w["station_name"].replace("A", "Taman Tun Dr. Ismail")
    r = Request(target="pm25", groups=["Taman Tun Dr. Ismail"], horizon="24h", tolerance=3.0)
    [d] = build(r, w, LONG, f, tmp_path, "q")
    assert d.config["model_name"] == "pm25-taman-tun-dr-ismail-24h-forecast"
