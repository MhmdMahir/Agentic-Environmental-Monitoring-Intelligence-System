"""Forecast hypothesis agent: user question -> hypothesis card + vds.train forecast config.

SOP: docs/vds/hypothesis-agent-sop.md. The AI is called only to read the table layout (vds.datamap)
and to turn user text into a Request (parse). Everything else is plain code.
"""
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

from vds.checks import run_checks
from vds.config import Config
from vds.datamap import Ask, DataMap, group_frame, groups, measurements, slug

SLOTS = ("horizon", "groups", "tolerance")


class Request(BaseModel):
    is_forecast: bool = True
    approved: bool = False
    target: str | None = None
    groups: list[str] = []
    horizon: str | None = None  # pandas timedelta string: "6h", "24h", "7D"
    tolerance: float | None = None  # acceptable typical error, in the target's units
    exclude_features: list[str] = []
    unknown_names: list[str] = []


class Draft(BaseModel):
    group: str | None
    card: str
    config: dict | None
    blocked_reason: str | None = None


PARSE_PROMPT = """You turn a user's message about forecasting into a structured request.
Available targets (measurements): {targets}
Available groups (places): {groups}
Current request (JSON): {current}

Return the updated request. Keep every field the message does not mention at its current value.
- is_forecast: false only if the message asks for something other than a future value (e.g. "why", "which is worst").
- target: one of the available targets. Map vague words to the closest one ("air quality", "pollution" -> the PM2.5-like target).
- groups: names from the available groups. "all"/"every" means all of them. Put names that match nothing in unknown_names.
- horizon: how far ahead, as a pandas timedelta string: "1h", "6h", "24h", "7D". "tomorrow" = "24h", "next week" = "7D".
- tolerance: a number in the target's units if the user says how close is good enough ("within 5" -> 5).
- exclude_features: measurements the user says not to use.
- approved: true only if the user accepts the hypothesis as is ("looks good", "approve", "yes").

User message: {text}"""


def parse(text: str, current: Request, targets: list[str], group_names: list[str], ask: Ask) -> Request:
    prompt = PARSE_PROMPT.format(targets=targets, groups=group_names, current=current.model_dump_json(), text=text)
    r = ask(prompt, Request)
    unknown = list(r.unknown_names)
    if r.target is not None and r.target not in targets:  # never trust a name the AI gave
        unknown.append(r.target)
        r.target = None
    unknown += [g for g in r.groups if g not in group_names]
    r.groups = [g for g in r.groups if g in group_names]
    r.unknown_names = unknown
    return r


def missing_slots(r: Request, has_groups: bool) -> list[str]:
    return [s for s in SLOTS if not getattr(r, s) and (s != "groups" or has_groups)]


def _num(x: float) -> str:
    return f"{x:g}"


def clarifying_questions(missing: list[str], target: str, d: dict, group_names: list[str] = ()) -> str:
    templates = {
        "horizon": f"How far ahead should I forecast? (default: {d['horizon']})",
        "groups": f"Which place? Options: {', '.join(group_names) or 'see data'} (default: {', '.join(d['groups'])})",
        "tolerance": f"How close does the forecast need to be to be useful — within ±{_num(d['tolerance'])} {target}? "
                     f"(default ±{_num(d['tolerance'])})",
    }
    return "\n".join(f"{i}. {templates[s]}" for i, s in enumerate(missing, 1))


def defaults(wide: pd.DataFrame, dm: DataMap, target: str) -> dict:
    counts = wide.groupby(dm.group_column)[target].count() if dm.group_column else None
    tol = 0.1 * float(wide[target].median())
    return {"horizon": "24h",
            "groups": [str(counts.idxmax())] if counts is not None else [],
            "tolerance": float(f"{tol:.2g}")}


def human(td: pd.Timedelta) -> str:
    for unit, secs in (("day", 86400), ("hour", 3600), ("minute", 60), ("second", 1)):
        n = td.total_seconds() / secs
        if n >= 1 and n == int(n):
            return f"{int(n)} {unit}{'s' if n != 1 else ''}"
    return str(td)


def build(r: Request, wide: pd.DataFrame, dm: DataMap, freq: pd.Timedelta, out_dir: Path,
          question: str) -> list[Draft]:
    """One draft per group: a card, plus a validated config unless the checks blocked it."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    horizon_rows = int(pd.Timedelta(r.horizon) // freq)
    counts = wide.groupby(dm.group_column)[r.target].count() if dm.group_column else None
    drafts = []
    for group in (r.groups or [None]):
        place = f" at {group}" if group else ""
        title = f"{r.target}{place}, {r.horizon} ahead"
        if horizon_rows < 1:
            reason = f"The data is recorded every {human(freq)}; the shortest forecast is {human(freq)} ahead."
            drafts.append(Draft(group=group, card=title, config=None, blocked_reason=reason))
            continue
        g = group_frame(wide, dm, group, freq)[[dm.time_column, *measurements(wide, dm)]]
        checks = run_checks(g, dm.time_column, r.target, horizon_rows)
        if not checks.ok:
            reason = f"Not enough history{place} to forecast {r.horizon} ahead."
            if checks.max_horizon_rows >= 1:
                reason += f" The longest it supports is about {human(freq * checks.max_horizon_rows)}."
            if counts is not None and str(counts.idxmax()) != group:
                reason += f" {counts.idxmax()} has the most data."
            drafts.append(Draft(group=group, card=title, config=None, blocked_reason=reason))
            continue

        allowed = sorted((c for c in checks.correlations if c not in r.exclude_features),
                         key=lambda c: -abs(checks.correlations[c]))
        # vds.config needs >= 1 feature: if the user excluded every good one, keep the best one left
        features = [f for f in checks.features if f in allowed] or allowed[:1] or checks.features[:1]
        top = max(features, key=lambda f: abs(checks.correlations[f]))
        lines = [
            f"We believe   : {r.target}{place} can be forecast {r.horizon} ahead",
            f"using        : past {r.target}, {', '.join(features)}",
            f"better than  : assuming {r.target} stays at its latest reading",
            f"because      : {r.target} repeats itself {r.horizon} later (correlation {checks.autocorr}); "
            f"{top} moves with it ({checks.correlations[top]})",
            f"success =    : typical error within ±{_num(r.tolerance)} {r.target} AND better than that simple guess",
        ]
        if checks.warnings:
            lines.append(f"warnings     : {'; '.join(checks.warnings)}")
        card = "\n".join(lines)

        csv = out_dir / f"{slug(group) if group else 'data'}.csv"
        g.to_csv(csv, index=False)
        config = Config.model_validate({
            "model_name": f"{slug(r.target)}-{slug(group) if group else 'all'}-{r.horizon}-forecast",
            "task": "forecast",
            "source": {"path": str(csv), "time_column": dm.time_column},
            "target": r.target,
            "features": features,
            "horizon": horizon_rows,
            "training": {"metric": "mae", "time_budget_s": 60},
            "evaluation": {"thresholds": {"mae": {"max": r.tolerance}}},
            "meta": {"prompt": question, "hypothesis": card},
        }).model_dump(mode="json", exclude_none=True)
        drafts.append(Draft(group=group, card=card, config=config))
    return drafts
