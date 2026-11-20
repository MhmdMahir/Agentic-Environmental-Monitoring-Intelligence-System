# VDS hypothesis agent

The front half of the Virtual Data Scientist (VDS). A user asks a forecast question in plain words ("What will PM2.5 be at KLCC tomorrow?"). The agent reads the data, asks up to 3 clarifying questions, runs some quick sanity checks, and writes a **hypothesis card** plus a **`vds.train` forecast config**. Once the user approves it in the VDS chat, the API queues a training job and `vds.train` turns the config into a model ([README.md](README.md#training-from-the-chat)).

```mermaid
flowchart LR
    U([User question]) --> H["vds.hypothesis<br/>(this doc)"]
    H -->|approved config .json<br/>+ prepared CSV| T["vds.train<br/>(README.md)"]
    T --> M[(MLflow<br/>model + verdict)]
    M -.->|later| R[Forecast report]
```

**Scope today:**
- Forecast questions only.
- One table: a CSV with a time column.
- One model per group (station, sensor, site).
- The agent stops at a saved config. It never trains.

## Quick start

Run from `backend/`. The AI calls go through the chatbot's OpenRouter setup, so `backend/.env` must contain `OPENROUTER_API_KEY` and `DATABASE_URL`. The second one is required by `src.chatbot.config` even though this agent never uses the database.

```bash
PYTHONPATH=. .venv/bin/python -m vds.hypothesis --data vds/data-profiling-test/data.csv --out /tmp/vds-hyp
```

```
time column : datetime_utc
group column: station_name
layout      : long
frequency   : 1 hour
measurements: pm1, pm25, relativehumidity, temperature, um003
groups      : Damansara Heights, KLCC, Mont Kiara, Setapak, Taman Tun Dr. Ismail

> What will PM2.5 be at KLCC tomorrow?
1. How close does the forecast need to be to be useful — within ±4.1 pm25? (default ±4.1)
> within 5
We believe   : pm25 at KLCC can be forecast 24h ahead
using        : past pm25, pm1, um003, temperature, relativehumidity
better than  : assuming pm25 stays at its latest reading
because      : pm25 repeats itself 24h later (correlation 0.73); pm1 moves with it (0.99)
success =    : typical error within ±5 pm25 AND better than that simple guess
> looks good
Saved:
/tmp/vds-hyp/pm25-klcc-1-day-forecast.json
```

Then train it:

```bash
MLFLOW_TRACKING_URI=http://localhost:5001 .venv/bin/python -m vds.train --config /tmp/vds-hyp/pm25-klcc-1-day-forecast.json
```

## Files

| File | What it does |
|---|---|
| `datamap.py` | Works out what the table's columns mean (the **data map**) and reshapes the table into one regular time grid per group. Also defines `Ask`, the single boundary to the AI. |
| `checks.py` | The sanity checks (enough history, gaps, does the value repeat, which columns move with it). Pure pandas, no AI. |
| `hypothesis.py` | The rest: parsing user text into a `Request`, the clarifying questions, the card and config, the `Session` conversation loop, and the CLI. |
| `config.py` | *(existing)* The `Config` schema. Every config the agent writes is validated against it. |
| `train.py` | *(existing)* Consumes the config. Not called by the agent. |
| `../tests/test_vds_datamap.py`, `test_vds_checks.py`, `test_vds_hypothesis.py` | Tests. They use a fake `ask`, so they need no network and no API key. |
| `../tests/vds_fixture.py` | `make_long_csv()`: synthetic OpenAQ-shaped data with 3 stations, one of which (`Sparse`) is too short to forecast. |

Design docs (local only, because `docs/` is gitignored):
- `docs/vds/hypothesis-agent-sop.md`: the procedure the agent follows.
- `docs/vds/hypothesis-scenario-results.md`: the real-model test run.

## How it works

### Where the AI is used, and where it isn't

This is a **fixed pipeline**, not a free-roaming agent. The AI is called at exactly 2 points, both through the `Ask` function:

```python
Ask = Callable[[str, type[BaseModel]], BaseModel]   # (prompt, schema) -> filled schema
```

1. `infer_datamap()` reads the table layout.
2. `parse()` turns user text into a `Request`.

Everything else is deterministic code: the questions are fixed templates, the card is a fixed template, and the checks are plain pandas. Code also re-checks every name the AI returns before using it, because the AI can invent columns, stations or horizons.

```mermaid
flowchart TD
    Q([User text]) --> P{{"parse() — AI"}}
    CSV[(CSV)] --> D{{"infer_datamap() — AI"}}
    D --> V1[validate column names<br/>+ timestamps]
    V1 --> W[to_wide / group_frame<br/>reshape + resample]
    P --> V2[drop unknown names<br/>drop bad horizon<br/>keep fields AI blanked]
    V2 --> S{missing slots?}
    S -- yes, first time --> CQ[clarifying_questions<br/>template]
    S -- no / second time --> DF[fill from defaults]
    DF --> C[run_checks]
    W --> C
    C -- blocked --> BR[reason + suggestion]
    C -- ok --> B[card template<br/>+ Config.model_validate]
    B --> OUT([card shown to user])

    classDef ai fill:#EEEDFE,stroke:#534AB7,color:#3C3489
    class P,D ai
```

### A full conversation

```mermaid
sequenceDiagram
    actor User
    participant S as Session
    participant AI as Ask (OpenRouter GLM)
    participant DM as datamap.py
    participant CK as checks.py

    Note over S: __init__
    S->>AI: columns + 20 sample rows
    AI-->>S: DataMap
    S->>DM: validate, to_wide, infer_frequency

    User->>S: "What will PM2.5 be at KLCC tomorrow?"
    S->>AI: parse(text, current Request)
    AI-->>S: Request(target=pm25, groups=[KLCC], horizon=24h)
    Note over S: tolerance missing → ask (state: asked)
    S-->>User: 1. within ±4.1 pm25?

    User->>S: "within 5"
    S->>AI: parse
    AI-->>S: Request(tolerance=5)
    S->>DM: group_frame(KLCC)
    S->>CK: run_checks(pm25, 24 rows)
    CK-->>S: ok, features, autocorr
    S-->>User: hypothesis card (state: review)

    User->>S: "looks good"
    S->>AI: parse
    AI-->>S: Request(approved=true, nothing changed)
    S-->>User: Saved: pm25-klcc-1-day-forecast.json (state: done)
```

### Session states

`Session.respond(text)` drives this state machine. Some checks run before the state matters: off-topic questions, unknown names and a missing target all reply without changing state.

```mermaid
stateDiagram-v2
    [*] --> new
    new --> asked: slots missing → clarifying questions
    new --> review: all slots given, ≥1 draft ok
    new --> asked: all drafts blocked
    asked --> review: defaults fill the rest, ≥1 draft ok
    asked --> asked: all drafts blocked (try another place / horizon)
    review --> review: edit → rebuild
    review --> done: approved AND nothing changed → save JSON
    review --> asked: edit makes all drafts blocked
    done --> [*]
```

Questions are asked **once**. Anything still missing after the user's answer takes its default.

## The pieces in detail

### 1. Data map (`datamap.py`)

`DataMap` describes the table:

| Field | Example (OpenAQ) | Meaning |
|---|---|---|
| `time_column` | `datetime_utc` | Timestamps. Parsed with `utc=True, format="mixed"`. |
| `group_column` | `station_name` | The entity that gets its own model. `None` if every row is the same entity. |
| `layout` | `long` | `long`: one row per measurement. `wide`: one column per measurement. |
| `long_name_column` | `parameter` | Long layout only: which measurement the row is. |
| `long_value_column` | `value` | Long layout only: the reading. |

`to_wide()` pivots long data into one column per measurement, averaging duplicate readings:

```
datetime_utc  station  parameter  value          datetime_utc  station  pm25  temperature
10:00         KLCC     pm25       40.2     ──►   10:00         KLCC     40.2  31.0
10:00         KLCC     temperature 31.0
```

`group_frame()` then takes one group and resamples it to the data's frequency (`infer_frequency()`, the most common gap between timestamps). Missing hours become explicit NaN rows. That matters for the gap check, and for how `horizon` turns into a row count.

`infer_datamap()` raises `ValueError` if the AI names a column that doesn't exist, picks a time column that doesn't parse, or produces a map that yields no numeric measurements.

### 2. Sanity checks (`checks.py`)

`run_checks(g, time_column, target, horizon_rows) -> CheckResult`. Thresholds are module constants:

| Check | Constant | Fails → |
|---|---|---|
| History span | `MIN_DAYS = 14` | **blocked**: "needs at least 14 days (has N)" plus the group with the most data |
| History rows | `ROWS_PER_HORIZON = 20` (rows ≥ 20 × horizon) | **blocked**: "longest it supports is about X" |
| Missing target | `MAX_MISSING = 0.2` | warning on the card |
| Repeats at horizon | `MIN_AUTOCORR = 0.3` (autocorrelation at `horizon_rows`) | warning: try a shorter horizon |
| Useful features | `MIN_FEATURE_CORR = 0.2` (\|correlation\| with target) | picks features; if none qualify, keeps the best one and warns (`Config` needs ≥ 1 feature) |

Only the history checks block (`ok=False`). Everything else is a warning shown on the card.

### 3. Requests (`hypothesis.py`)

`Request` is the agent's working memory for one conversation:

| Field | Filled from | Notes |
|---|---|---|
| `target` | question | must be one of the measurements |
| `groups` | question / answer | "all" means every group; one draft per group |
| `horizon` | question / answer | pandas timedelta string (`"6h"`, `"24h"`, `"7D"`) |
| `tolerance` | answer | acceptable typical error in the target's units (never shown as "MAE") |
| `exclude_features` | edits | "don't use temperature" |
| `is_forecast`, `approved`, `unknown_names` | per message | not carried over between turns |

`parse()` asks the AI for an updated `Request`, then code applies these rules:
- **Names the AI made up** (a target or group not in the data) are moved to `unknown_names`. The user is told what exists, and the previous request is kept unchanged.
- **Horizons that don't parse or aren't positive** (`"tomorrow"`, `"-6h"`) are dropped. The previous valid horizon is kept, or the agent asks again.
- **Fields the AI left empty** (`target`, `groups`, `horizon`, `tolerance`) keep their current values. The real model sometimes forgot the target on answer turns. `exclude_features` is not merged, so the user can say "use temperature again".
- **If the target changes**, the old tolerance is cleared, because it was in the old target's units.

`defaults()` fills slots that are still missing:
- horizon: `24h`
- group: the one with the most readings
- tolerance: 10% of the median, falling back to 10% of the standard deviation and then to 1, so it's never 0

### 4. Card and config (`build()`)

`build()` makes one `Draft` per group. If the checks pass, it writes:

- **The CSV**: `<out>/<model_name>.csv`. This is the group's resampled data, with rows that have no target value dropped, because `train.py`'s baseline can't handle a NaN at time t. It is named per model, so it never overwrites another config's data or your input file.
- **The config**, validated with `Config.model_validate`:

| Card line | Config field |
|---|---|
| target, place, horizon | `model_name` = `{target}-{group}-{horizon as words}-forecast`, e.g. `pm25-klcc-1-day-forecast` |
| how far ahead | `horizon`, in **rows**: `Timedelta(horizon) // frequency` |
| using | `features` |
| success ±X | `training.metric = "mae"`, `evaluation.thresholds.mae.max = X` |
| better than | `train.py`'s built-in "stays at latest reading" baseline (`beats_baseline` check) |
| original question / card text | `meta.prompt` / `meta.hypothesis` |

Names go through `slug()` (lowercase, dashes). A name with no ASCII characters (`"北京"`) falls back to a short hash, via `safe()`.

On `"looks good"`, `Session._save()` writes `<out>/<model_name>.json`. It saves only if the approval message didn't also change something, so "looks good but make it 6h" rebuilds instead.

## Testing

```bash
cd backend && .venv/bin/python -m pytest tests/test_vds_datamap.py tests/test_vds_checks.py tests/test_vds_hypothesis.py -q
```

The tests never call the real model. They pass a scripted fake `ask` that returns prepared objects in order:

```python
def scripted(*objs):
    it = iter(objs)
    return lambda prompt, schema: next(it)

s = Session(csv, tmp_path, scripted(LONG, Request(target="pm25"), ...))
```

The first object is always the `DataMap`, consumed by `Session.__init__`. Each later object answers one `respond()` call.

To check the prompts against the real model, run the 8 scenarios in `docs/vds/hypothesis-agent-sop.md` (results are in `docs/vds/hypothesis-scenario-results.md`). Any change to `DATAMAP_PROMPT` or `PARSE_PROMPT` should be re-checked there.

## Extending it

| You want to… | Change |
|---|---|
| Tune a check threshold | the constants at the top of `checks.py` |
| Change a clarifying question or the card wording | `clarifying_questions()` / the `lines` list in `build()` |
| Fix how the AI reads layouts or messages | `DATAMAP_PROMPT` (`datamap.py`) / `PARSE_PROMPT` (`hypothesis.py`), then re-run the scenarios |
| Use another model | `make_ask()`: anything that maps `(prompt, schema) → schema instance` works |
| Put it behind an API or UI | wrap `Session`: `respond(text) -> str` plus `state` is the whole interface. Keep one `Session` per conversation. |
| Read from Postgres instead of CSV | `Session.__init__` only needs a `DataFrame`; swap the `pd.read_csv` |

## Known limitations

- **Forecast only.** Classification and regression questions are redirected.
- **One table.** No joins (e.g. adding weather data).
- **The data map is printed but not editable.** If the AI misreads the layout, restart.
- **`train.py`'s forecast lags are fixed at 1, 5 and 15 rows.** A 24-hour model therefore never sees "same hour yesterday". This is why the first real KLCC 24h run had verdict `fail` (MAE 15.9 vs baseline 13.9), even though the checks found a strong 24h repeat. The fix belongs in `train.py`.
- **Minor issues from the code review, not fixed yet:**
  - Only the first 100 timestamps are validated.
  - A numeric epoch column is accepted as time.
  - Timestamps without a timezone are assumed UTC.
  - Sensor timing jitter isn't rounded.
  - Horizons that aren't a whole number of steps are floored without saying so.
  - Excluded-feature names aren't validated.
  - In wide data, ID and latitude/longitude columns count as measurements.
  - Two group names that slug to the same string (`KLCC 1` and `KLCC-1`) would share file names.
