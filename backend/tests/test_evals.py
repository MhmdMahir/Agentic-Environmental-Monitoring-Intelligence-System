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

    ok = {"GOOGLE_API_KEY": "k", "EVAL_OWNER": "acme", "EVAL_USER": "bob"}
    assert missing_config(ok, server_up=True) == []
    bad = missing_config({"GOOGLE_API_KEY": "", "EVAL_OWNER": "acme"}, server_up=False)
    assert len(bad) == 3
    assert any("GOOGLE_API_KEY" in b for b in bad)
    assert any("EVAL_USER" in b for b in bad)
    assert any("MLflow" in b for b in bad)
