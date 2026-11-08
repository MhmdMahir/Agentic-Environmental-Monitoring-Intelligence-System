import pytest

from evals.dataset import DATASET
from evals.variants import VARIANTS

ALLOWED = {"search_inventory", "get_my_profile", "get_database_schema", "none", "any"}


def test_dataset_rows_are_well_formed():
    assert len(DATASET) >= 10
    for row in DATASET:
        assert row["inputs"]["question"].strip()
        assert row["expectations"]["expected_tool"] in ALLOWED


def test_variants_have_the_lab_knobs_and_a_baseline():
    assert "baseline" in VARIANTS
    for v in VARIANTS.values():
        assert {"model", "system_prompt", "tools"} <= set(v) <= {"model", "system_prompt", "tools", "thinking_budget"}
        assert v["tools"]
    assert VARIANTS["baseline"]["system_prompt"] is None
    assert VARIANTS["no_thinking"]["thinking_budget"] == 0


def test_check_tools():
    pytest.importorskip("mlflow")
    from evals.scorers import check_tools

    assert check_tools(["search_inventory"], "search_inventory")
    assert check_tools(["search_inventory", "search_inventory"], "search_inventory")  # repeat call is fine
    assert check_tools(["get_database_schema", "search_inventory"], "search_inventory")  # extra tool is fine
    assert not check_tools([], "search_inventory")  # never called it
    assert not check_tools(["get_my_profile"], "search_inventory")  # wrong tool
    assert check_tools([], "none")
    assert not check_tools(["search_inventory"], "none")  # none means no tool at all
    assert check_tools([], "any") and check_tools(["get_my_profile"], "any")


def test_missing_config_names_every_problem():
    from evals.run_eval import missing_config

    ok = {"OPENROUTER_API_KEY": "k", "EVAL_OWNER": "acme", "EVAL_USER": "bob"}
    assert missing_config(ok, server_up=True) == []
    bad = missing_config({"OPENROUTER_API_KEY": "", "EVAL_OWNER": "acme"}, server_up=False)
    assert len(bad) == 3
    assert any("OPENROUTER_API_KEY" in b for b in bad)
    assert any("EVAL_USER" in b for b in bad)
    assert any("MLflow" in b for b in bad)


def test_cost_scorers_read_tokens_and_tool_calls_from_the_trace():
    pytest.importorskip("mlflow")
    from types import SimpleNamespace

    from evals.scorers import tool_calls, total_tokens

    spans = [SimpleNamespace(name="search_inventory"), SimpleNamespace(name="get_my_profile")]
    trace = SimpleNamespace(
        info=SimpleNamespace(token_usage={"input_tokens": 900, "output_tokens": 100, "total_tokens": 1000}),
        search_spans=lambda span_type=None: spans,
    )
    assert total_tokens(trace=trace).value == 1000
    assert tool_calls(trace=trace).value == 2

    empty = SimpleNamespace(info=SimpleNamespace(token_usage=None), search_spans=lambda span_type=None: [])
    assert total_tokens(trace=empty).value == 0  # a trace with no recorded usage counts as 0, not a crash
    assert tool_calls(trace=empty).value == 0


def _boom(msg, exc=RuntimeError):
    raise exc(msg)


def test_wait_for_decides_what_is_worth_retrying():
    from evals.retry import wait_for

    assert wait_for(Exception("503 UNAVAILABLE. high demand"), 0) == 2
    assert wait_for(Exception("503 UNAVAILABLE"), 2) == 8
    assert wait_for(Exception("500 INTERNAL"), 9) == 30  # capped
    assert wait_for(Exception("429 RESOURCE_EXHAUSTED. Please retry in 12.5s."), 0) == 13.5  # Google's own hint
    assert wait_for(Exception("429 RESOURCE_EXHAUSTED. Please retry in 7h36m37.3s."), 0) is None  # daily quota
    assert wait_for(ValueError("bad input"), 0) is None


def test_with_retry_retries_transient_errors_only():
    from evals.retry import with_retry

    calls, slept = [], []

    def flaky():
        calls.append(1)
        return "ok" if len(calls) == 3 else _boom("503 UNAVAILABLE")

    assert with_retry(flaky, sleep=slept.append) == "ok"
    assert slept == [2, 4]

    slept.clear()
    with pytest.raises(ValueError):  # not transient: raised at once, no sleeping
        with_retry(lambda: _boom("bad input", ValueError), sleep=slept.append)
    assert slept == []

    with pytest.raises(RuntimeError):  # transient forever: gives up after `tries`
        with_retry(lambda: _boom("503 UNAVAILABLE"), tries=3, sleep=slept.append)
    assert slept == [2, 4]


def test_failures_flags_errored_rows_and_empty_scorers():
    pd = pytest.importorskip("pandas")
    from evals.run_eval import failures

    ok = pd.DataFrame({"state": ["OK", "OK"], "style/value": ["yes", "no"]})
    assert failures(ok, ["style"]) == []
    bad = pd.DataFrame({"state": ["OK", "ERROR"], "style/value": ["yes", None]})
    msgs = failures(bad, ["style", "safe"])
    assert any("1 of 2 questions errored" in m for m in msgs)
    assert any("'style'" in m and "1 of 2" in m for m in msgs)
    assert any("'safe'" in m for m in msgs)  # scorer produced no column at all


def test_cost_only_scorers_need_no_judge():
    pytest.importorskip("mlflow")
    from evals.scorers import COST_SCORERS

    assert {s.name for s in COST_SCORERS} == {"right_tool", "tool_calls", "total_tokens"}
