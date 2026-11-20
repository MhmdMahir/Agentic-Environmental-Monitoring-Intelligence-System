"""Forecast hypothesis agent: user question -> hypothesis card + vds.train forecast config.

SOP: docs/vds/hypothesis-agent-sop.md. The AI is called only to read the table layout (vds.datamap)
and to turn user text into a Request (parse). Everything else is plain code.
"""
import argparse
import json
import hashlib
from pathlib import Path
from typing import Literal

import pandas as pd
from pydantic import BaseModel

from vds.checks import MIN_DAYS, run_checks
from vds.config import Config
from vds.datamap import Ask, DataMap, group_frame, groups, infer_datamap, infer_frequency, measurements, slug, to_wide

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
    # The AI can change these but never silently blank them. exclude_features is not merged:
    # an empty list is a legitimate "use everything again".
    for field in ("target", "groups", "horizon"):
        if not getattr(r, field):
            setattr(r, field, getattr(current, field))
    if r.tolerance is None:
        r.tolerance = current.tolerance
    if r.horizon is not None and not valid_horizon(r.horizon):
        r.horizon = current.horizon if current.horizon and valid_horizon(current.horizon) else None
    if current.target and r.target != current.target and r.tolerance == current.tolerance:
        r.tolerance = None  # the old tolerance is in the old target's units
    unknown = list(r.unknown_names)
    if r.target is not None and r.target not in targets:  # never trust a name the AI gave
        unknown.append(r.target)
        r.target = None
    unknown += [g for g in r.groups if g not in group_names]
    r.groups = [g for g in r.groups if g in group_names]
    r.unknown_names = unknown
    return r


def valid_horizon(h: str) -> bool:
    try:
        return pd.Timedelta(h) > pd.Timedelta(0)
    except ValueError:
        return False


def missing_slots(r: Request, has_groups: bool) -> list[str]:
    empty = {"horizon": r.horizon is None, "groups": has_groups and not r.groups, "tolerance": r.tolerance is None}
    return [s for s in SLOTS if empty[s]]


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
    y = wide[target].dropna()
    std = 0.0 if pd.isna(y.std()) else float(y.std())
    tol = 0.1 * abs(float(y.median())) or 0.1 * std or 1.0  # never 0: mae <= 0 can't pass
    return {"horizon": "24h",
            "groups": [str(counts.idxmax())] if counts is not None else [],
            "tolerance": float(f"{tol:.2g}")}


def human(td: pd.Timedelta) -> str:
    for unit, secs in (("day", 86400), ("hour", 3600), ("minute", 60), ("second", 1)):
        n = td.total_seconds() / secs
        if n >= 1 and n == int(n):
            return f"{int(n)} {unit}{'s' if n != 1 else ''}"
    return str(td)


def safe(name: str) -> str:
    return slug(name) or "g" + hashlib.md5(str(name).encode()).hexdigest()[:8]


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
            if checks.days < MIN_DAYS:
                reason = f"Needs at least {MIN_DAYS} days of history{place} (has {checks.days:.0f})."
            else:
                reason = f"Not enough history{place} to forecast {r.horizon} ahead."
            if checks.days >= MIN_DAYS and checks.max_horizon_rows >= 1:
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

        name = f"{safe(r.target)}-{safe(group) if group else 'all'}-{slug(human(freq * horizon_rows))}-forecast"
        csv = (out_dir / f"{name}.csv").resolve()  # per model: never shared, never the input file
        # train.py's baseline reads the target at t, so it can't be NaN.
        # ponytail: dropping gap rows shifts row-based lags across gaps; fine at <=20% missing (checked above).
        g.dropna(subset=[r.target]).to_csv(csv, index=False)
        config = Config.model_validate({
            "model_name": name,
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


class Session:
    """One conversation: question -> (clarifying questions) -> cards -> edits -> saved configs."""

    def __init__(self, data_path: Path, out_dir: Path, ask: Ask, dm: DataMap | None = None):
        df = pd.read_csv(data_path)
        self.ask, self.out_dir = ask, Path(out_dir)
        self.dm = dm or infer_datamap(df, ask)  # a restored session reuses its map: no AI call
        self.wide = to_wide(df, self.dm)
        self.freq = infer_frequency(self.wide, self.dm)
        self.targets, self.group_names = measurements(self.wide, self.dm), groups(self.wide, self.dm)
        self.request, self.question, self.drafts = Request(), "", []
        self.saved: list[str] = []  # config paths written by the approving turn; not persisted
        self.state: Literal["new", "asked", "review", "done"] = "new"

    def to_state(self) -> dict:
        """JSON-safe snapshot; from_state() rebuilds the session from it without calling the AI."""
        return {"datamap": self.dm.model_dump(), "request": self.request.model_dump(), "question": self.question,
                "drafts": [d.model_dump() for d in self.drafts], "state": self.state}

    @classmethod
    def from_state(cls, data_path: Path, out_dir: Path, ask: Ask, state: dict) -> "Session":
        s = cls(data_path, out_dir, ask, DataMap.model_validate(state["datamap"]))
        s.request = Request.model_validate(state["request"])
        s.question, s.state = state["question"], state["state"]
        s.drafts = [Draft.model_validate(d) for d in state["drafts"]]
        return s

    def datamap_summary(self) -> str:
        dm = self.dm
        return (f"time column : {dm.time_column}\ngroup column: {dm.group_column}\nlayout      : {dm.layout}\n"
                f"frequency   : {human(self.freq)}\nmeasurements: {', '.join(self.targets)}\n"
                f"groups      : {', '.join(self.group_names) or '-'}")

    def respond(self, text: str) -> str:
        self.question = self.question or text
        r = parse(text, self.request, self.targets, self.group_names, self.ask)
        if not r.is_forecast:
            return (f"I can only build forecasts right now. "
                    f"Did you want to forecast {r.target or 'one of: ' + ', '.join(self.targets)}?")
        if r.unknown_names:  # keep the previous request: a typo must not swap the station
            names = r.unknown_names
            return (f"I couldn't find {', '.join(names)}. "
                    f"Available measurements: {', '.join(self.targets)}"
                    + (f"; places: {', '.join(self.group_names)}" if self.group_names else ""))
        if r.target is None:
            self.request = r
            return f"Which measurement should I forecast? Options: {', '.join(self.targets)}"
        same = lambda a: a.model_dump(exclude={"approved", "unknown_names", "is_forecast"})
        if self.state == "review" and r.approved and same(r) == same(self.request):
            return self._save()
        r.approved = False
        self.request = r
        d = defaults(self.wide, self.dm, r.target)
        missing = missing_slots(r, has_groups=bool(self.group_names))
        if missing and self.state == "new":
            self.state = "asked"
            return clarifying_questions(missing, r.target, d, self.group_names)
        for slot in missing:  # one round of questions only; the rest take defaults
            setattr(r, slot, d[slot])
        return self._build()

    def _build(self) -> str:
        self.drafts = build(self.request, self.wide, self.dm, self.freq, self.out_dir, self.question)
        self.state = "review" if any(d.config for d in self.drafts) else "asked"
        parts = [d.card if d.config else f"{d.card}\n  blocked: {d.blocked_reason}" for d in self.drafts]
        tail = "Reply with changes, or 'looks good' to save." if self.state == "review" \
            else "Try a shorter horizon or another place."
        return "\n\n".join(parts + [tail])

    def _save(self) -> str:
        paths = []
        for d in self.drafts:
            if d.config:
                p = self.out_dir / f"{d.config['model_name']}.json"
                p.write_text(json.dumps(d.config, indent=2))
                paths.append(str(p))
        self.state, self.saved = "done", paths
        return "Saved:\n" + "\n".join(paths)


def make_ask() -> Ask:
    from src.chatbot.model import make_model  # lazy: needs backend/.env (OpenRouter key)
    m = make_model(temperature=0, thinking_budget=0)
    return lambda prompt, schema: m.with_structured_output(schema).invoke(prompt)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Turn a forecast question into a vds.train config.")
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    s = Session(a.data, a.out, make_ask())
    print(s.datamap_summary(), "\n\nAsk a forecast question (empty line to quit).")
    while s.state != "done" and (text := input("> ").strip()):
        print(s.respond(text), "\n")
