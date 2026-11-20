import pandas as pd
from vds_fixture import make_long_csv

from vds.config import Config
from vds.datamap import DataMap, infer_frequency, to_wide
from vds.hypothesis import Request, Session, build, clarifying_questions, defaults, missing_slots, parse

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
    assert c.features[0] == "temperature" and (tmp_path / "pm25-a-1-day-forecast.csv").exists()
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
    assert d.config["model_name"] == "pm25-taman-tun-dr-ismail-1-day-forecast"


def scripted(*objs):
    it = iter(objs)
    return lambda p, s: next(it)


def test_full_flow_ask_then_review_then_save(tmp_path):
    s = Session(make_long_csv(tmp_path / "l.csv"), tmp_path, scripted(
        LONG,
        Request(target="pm25"),
        Request(target="pm25", groups=["A"], horizon="24h"),
        Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0, approved=True)))
    assert "1." in s.respond("forecast pm25") and s.state == "asked"
    assert "We believe" in s.respond("A, 24h") and s.state == "review"
    out = s.respond("looks good")
    saved = tmp_path / "pm25-a-1-day-forecast.json"
    assert s.state == "done" and str(saved) in out
    assert Config.model_validate_json(saved.read_text()).meta.prompt == "forecast pm25"


def test_not_forecast_redirects(tmp_path):
    s = Session(make_long_csv(tmp_path / "l.csv"), tmp_path, scripted(LONG, Request(is_forecast=False)))
    assert "only build forecasts" in s.respond("why is pm25 high?") and s.state == "new"


def test_unknown_place_lists_available(tmp_path):
    s = Session(make_long_csv(tmp_path / "l.csv"), tmp_path,
                scripted(LONG, Request(target="pm25", groups=["Cheras"])))
    out = s.respond("pm25 in Cheras")
    assert "Cheras" in out and "Sparse" in out and s.state == "new"


def test_edit_rebuilds_card(tmp_path):
    s = Session(make_long_csv(tmp_path / "l.csv"), tmp_path, scripted(
        LONG,
        Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0),
        Request(target="pm25", groups=["A"], horizon="6h", tolerance=3.0)))
    s.respond("pm25 at A 24h within 3")
    card = s.respond("make it 6 hours")
    assert "6h ahead" in card and s.state == "review"


def test_all_blocked_goes_back_to_asking(tmp_path):
    s = Session(make_long_csv(tmp_path / "l.csv"), tmp_path,
                scripted(LONG, Request(target="pm25", groups=["Sparse"], horizon="7D", tolerance=3.0)))
    assert "14 days" in s.respond("pm25 at Sparse next week") and s.state == "asked"


def test_parse_keeps_fields_the_ai_dropped():
    current = Request(target="pm25", groups=["A"], horizon="6h")
    r = parse("within 5", current, ["pm25"], ["A"], lambda p, s: Request(tolerance=5.0))
    assert (r.target, r.groups, r.horizon, r.tolerance) == ("pm25", ["A"], "6h", 5.0)


def test_build_csv_has_no_missing_target(tmp_path):
    w, f = setup(tmp_path)  # station A has 5% of pm25 hours missing
    [d] = build(Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0), w, LONG, f, tmp_path, "q")
    assert pd.read_csv(d.config["source"]["path"])["pm25"].notna().all()


# --- final-review fixes ---

def test_parse_drops_unparseable_horizon():
    r = parse("tomorrow", Request(target="pm25", horizon="6h"), ["pm25"], ["A"],
              lambda p, s: Request(target="pm25", horizon="tomorrow"))
    assert r.horizon == "6h"
    r = parse("x", Request(target="pm25"), ["pm25"], ["A"], lambda p, s: Request(target="pm25", horizon="-6h"))
    assert r.horizon is None


def test_session_survives_bad_horizon(tmp_path):
    s = Session(make_long_csv(tmp_path / "l.csv"), tmp_path,
                scripted(LONG, Request(target="pm25", groups=["A"], horizon="next week", tolerance=3.0)))
    assert "How far ahead" in s.respond("pm25 at A next week")


def test_parse_lets_user_undo_exclusion():
    r = parse("use temperature again", Request(target="pm25", exclude_features=["temperature"]), ["pm25"], ["A"],
              lambda p, s: Request(target="pm25", exclude_features=[]))
    assert r.exclude_features == []


def test_parse_resets_tolerance_when_target_changes():
    r = parse("do temperature", Request(target="pm25", tolerance=5.0), ["pm25", "temperature"], ["A"],
              lambda p, s: Request(target="temperature", tolerance=5.0))
    assert r.tolerance is None


def test_unknown_place_in_review_keeps_previous_request(tmp_path):
    s = Session(make_long_csv(tmp_path / "l.csv"), tmp_path, scripted(
        LONG,
        Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0),
        Request(target="pm25", groups=["Cheras"], horizon="24h", tolerance=3.0),
        Request(target="pm25", horizon="6h", tolerance=3.0)))
    s.respond("pm25 at A 24h within 3")
    s.respond("try Cheras")
    assert "pm25 at A can be forecast 6h" in s.respond("make it 6h")


def test_csv_named_per_model_not_per_group(tmp_path):
    w, f = setup(tmp_path)
    [a] = build(Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0), w, LONG, f, tmp_path, "q")
    [b] = build(Request(target="temperature", groups=["A"], horizon="24h", tolerance=1.0), w, LONG, f, tmp_path, "q")
    assert a.config["source"]["path"] != b.config["source"]["path"]
    assert pd.read_csv(a.config["source"]["path"])["pm25"].notna().all()


def test_wide_data_does_not_overwrite_input(tmp_path):
    t = pd.date_range("2026-01-01", periods=24 * 30, freq="1h")
    src = tmp_path / "data.csv"
    pd.DataFrame({"time": t, "pm25": range(len(t)), "temp": range(len(t))}).to_csv(src, index=False)
    before = src.read_text()
    s = Session(src, tmp_path, scripted(DataMap(time_column="time", group_column=None, layout="wide"),
                                        Request(target="pm25", horizon="6h", tolerance=3.0),
                                        Request(target="pm25", horizon="6h", tolerance=3.0, approved=True)))
    assert "We believe" in s.respond("pm25 6h within 3")
    s.respond("looks good")
    assert src.read_text() == before and s.state == "done"


def test_short_history_says_days_not_shorter_horizon(tmp_path):
    w, f = setup(tmp_path)
    [d] = build(Request(target="pm25", groups=["Sparse"], horizon="1h", tolerance=3.0), w, LONG, f, tmp_path, "q")
    assert "14 days" in d.blocked_reason and "longest" not in d.blocked_reason


def test_default_tolerance_positive_when_median_zero():
    w = pd.DataFrame({"t": pd.date_range("2026-01-01", periods=100, freq="1h"), "rain": [0.0] * 90 + [5.0] * 10})
    assert defaults(w, DataMap(time_column="t", group_column=None, layout="wide"), "rain")["tolerance"] > 0


def test_approve_with_edit_rebuilds_instead_of_saving(tmp_path):
    s = Session(make_long_csv(tmp_path / "l.csv"), tmp_path, scripted(
        LONG,
        Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0),
        Request(target="pm25", groups=["A"], horizon="6h", tolerance=3.0, approved=True)))
    s.respond("pm25 at A 24h within 3")
    assert "6h ahead" in s.respond("looks good but make it 6h") and s.state == "review"


def test_model_name_normalises_horizon_and_empty_slug(tmp_path):
    w, f = setup(tmp_path)
    w["station_name"] = w["station_name"].replace("A", "北京")
    [d] = build(Request(target="pm25", groups=["北京"], horizon="24 hours", tolerance=3.0), w, LONG, f, tmp_path, "q")
    name = d.config["model_name"]
    assert " " not in name and "--" not in name and name.endswith("1-day-forecast")


def test_session_round_trips_without_ai(tmp_path):
    import json
    p = make_long_csv(tmp_path / "l.csv")
    s = Session(p, tmp_path, scripted(LONG, Request(target="pm25", groups=["A"], horizon="24h", tolerance=3.0)))
    s.respond("pm25 at A 24h within 3")
    state = json.loads(json.dumps(s.to_state()))

    def ask(prompt, schema):
        assert schema is Request, "restoring must not re-read the data map"
        return Request(target="pm25", groups=["A"], horizon="6h", tolerance=3.0)

    r = Session.from_state(p, tmp_path, ask, state)
    assert r.state == "review" and r.question == "pm25 at A 24h within 3"
    assert "6h ahead" in r.respond("make it 6h") and r.state == "review"
