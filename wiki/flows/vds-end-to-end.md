---
title: "VDS end to end: from chat question to approved model"
description: "Plain-language tour of the VDS feature for someone new to the code: what each file does, and sequence diagrams for the chat, training queue and model review flows."
type: flow
tags:
  - wiki
  - flow
  - vds
  - beginner
---
## Summary

VDS turns a plain question ("forecast PM2.5 at station X tomorrow") into a trained, reviewed forecasting model. It has three stages, and each one is a separate flow below:

1. **Chat → hypothesis.** The user chats on the VDS page. An agent reads the data, asks at most one round of questions, and proposes a *hypothesis card* ("we believe X can be forecast 24h ahead using Y"). When the user says "looks good", it saves a training **config** (a JSON file).
2. **Training queue.** Saving the config puts a job on a queue. A separate worker process trains the model with FLAML (an AutoML library), scores it against a dumb "nothing changes" guess, and registers it in MLflow.
3. **Model review.** On the Model Management page, an operator or admin approves or rejects each trained version. Only one version per model can be approved at a time.

The designs behind stages 2 and 3 are in `docs/superpowers/specs/2026-11-21-vds-training-queue-design.md` and `docs/superpowers/specs/2026-11-21-model-management-design.md`.

## The pieces (who runs where)

```mermaid
flowchart LR
  B[Browser<br/>VdsPage.tsx / ModelsPage.tsx] -->|HTTP /vds/...| A[FastAPI API<br/>src/vds/router.py<br/>src/vds/models.py]
  A -->|chat state| P[(Postgres<br/>vds_chat table)]
  A -->|asks to read layout<br/>and parse text| L[LLM via OpenRouter]
  A -->|create run, read status,<br/>list + tag versions| M[(MLflow<br/>port 5001)]
  A -->|enqueue job| R[(Redis queue<br/>port 6379)]
  R -->|delivers job| W[Celery worker<br/>vds/tasks.py + vds/train.py]
  W -->|metrics, model, tags| M
```

Five running things: the **browser**, the **API**, **Postgres** (stores chats), **Redis** (the job queue), the **worker** (does the heavy training), and **MLflow** (stores runs, metrics and registered models). The browser only ever talks to the API. MLflow is the single source of truth for training status and review decisions.

## What each file does

### Backend: the HTTP layer (`backend/src/vds/`)

| File | Job |
|---|---|
| [router.py](../../backend/src/vds/router.py) | Chat endpoints: list/create/get/delete chats, `POST /vds/chats/{id}/messages` (talk to the agent), `GET /vds/chats/{id}/runs` (training status). On approval it creates the MLflow runs and queues the jobs. |
| [models.py](../../backend/src/vds/models.py) | Model Management endpoints: `GET /vds/models` (list every version) and `POST /vds/models/{name}/versions/{version}/review` (approve/reject, operators only). Thin: all MLflow work is in `vds/tasks.py`. |

Both are plugged into the app in `backend/src/main.py`.

### Backend: the VDS logic (`backend/vds/`)

| File | Job |
|---|---|
| [hypothesis.py](../../backend/vds/hypothesis.py) | The agent. `Session` holds one conversation and moves through states `new → asked → review → done`. `parse()` asks the LLM to turn text into a `Request` (target, places, horizon, tolerance). `build()` makes one hypothesis card + config per place. `_save()` writes the config JSON files. |
| [datamap.py](../../backend/vds/datamap.py) | Understands the data table. `infer_datamap()` asks the LLM which column is time, which is the place, long vs wide layout, then **checks every name is real**. `to_wide()` reshapes the table to one column per measurement. |
| [checks.py](../../backend/vds/checks.py) | Sanity checks before showing a card: enough history (≥14 days)? too many missing readings? does the value repeat itself over the horizon? which other measurements move with it (these become features)? Pure pandas, no AI. |
| [config.py](../../backend/vds/config.py) | The `Config` schema: the contract between the agent and the trainer. Validates things like "forecast needs a horizon" and "target can't also be a feature". |
| [tasks.py](../../backend/vds/tasks.py) | Everything MLflow + queue: the Celery app, the `train` task, `enqueue`, `create_run`, `fail_run`, `run_status`, and the model registry helpers `list_versions` / `review_version`. |
| [train.py](../../backend/vds/train.py) | The actual training: extract CSV → time-ordered split → build features (lags, rolling windows, hour/day) → FLAML AutoML → evaluate vs baseline → register in MLflow with `status=pending_review`. Also runnable by hand: `python -m vds.train --config ...`. |
| [fetch_occupancy.py](../../backend/vds/fetch_occupancy.py) | One-off script that downloads a sample dataset. Not part of the live flow. |
| [HYPOTHESIS_AGENT.md](../../backend/vds/HYPOTHESIS_AGENT.md), [README.md](../../backend/vds/README.md) | Human docs for the agent and how to run things. |

### Frontend and infra

| File | Job |
|---|---|
| `frontend/src/pages/VdsPage.tsx` | The chat page. Shows cards, then a "Training" card per model, polling `/runs` every 5 s while anything is queued or running. |
| `frontend/src/pages/ModelsPage.tsx` | Model Management page: status tabs, Approve/Reject buttons (only if you have `review_models`). |
| `backend/migrations/005_vds_chat.sql`, `006_vds_chat_runs.sql` | The `vds_chat` table, then its `runs` column (which MLflow runs belong to the chat). |
| `docker-compose.yml` | `mlflow` (5001), `redis` (6379), and `vds-worker` (the Celery worker, repo mounted at `/app`). |

## Trigger

A logged-in user with chatbot access opens the VDS page and sends a message.

## Sequence diagram

### Flow 1: chatting until the hypothesis is approved

Every message is a fresh HTTP request. The API does **not** keep the agent in memory: it loads the saved state from Postgres, rebuilds the `Session`, answers, and saves again.

```mermaid
sequenceDiagram
  actor U as User
  participant FE as VdsPage.tsx
  participant API as router.py
  participant DB as Postgres vds_chat
  participant S as hypothesis.py Session
  participant DM as datamap.py + checks.py
  participant LLM as LLM OpenRouter

  U->>FE: types a question
  FE->>API: POST /vds/chats (first message only)
  API->>DB: INSERT row, return id
  FE->>API: POST /vds/chats/{id}/messages
  API->>DB: load session state + updated_at
  alt first message
    API->>S: Session(data.csv)
    S->>DM: infer_datamap()
    DM->>LLM: which column is time / place / layout?
    LLM-->>DM: DataMap
    DM->>DM: check every column name is real
  else later message
    API->>S: Session.from_state() (no AI call)
  end
  API->>S: respond(text)
  S->>LLM: parse(text) into Request
  LLM-->>S: target, groups, horizon, tolerance
  S->>S: drop any names the AI made up
  alt something missing and state is new
    S-->>API: clarifying questions (state asked)
  else enough info
    S->>DM: run_checks() per place
    S->>S: build() cards + configs (state review)
    S-->>API: hypothesis cards
  end
  API->>DB: UPDATE only if updated_at unchanged
  API-->>FE: reply + state
  FE-->>U: shows reply / cards
```

### Flow 2: approval → queue → training

```mermaid
sequenceDiagram
  actor U as User
  participant FE as VdsPage.tsx
  participant API as router.py
  participant S as Session
  participant T as tasks.py
  participant ML as MLflow
  participant R as Redis
  participant W as Celery worker
  participant TR as train.py
  participant DB as Postgres

  U->>FE: looks good
  FE->>API: POST /vds/chats/{id}/messages
  API->>S: respond(text)
  S->>S: _save() writes config JSON + CSV per place
  S-->>API: saved paths, state done
  loop each saved config
    API->>T: create_run(model_name)
    T->>ML: create run, tag stage=queued
    ML-->>API: run_id
    API->>T: enqueue(path, run_id)
    T->>R: train.delay(path, run_id, repo)
  end
  API->>DB: save chat + runs list
  API-->>FE: reply, state done

  R->>W: deliver job (one at a time)
  W->>T: train(path, run_id)
  T->>T: _here() fixes paths for Docker
  T->>TR: run(config)
  TR->>ML: stage extracting, splitting, training...
  TR->>TR: FLAML AutoML picks a model
  TR->>TR: evaluate vs same-as-now guess
  TR->>ML: log mae, baseline_mae, verdict
  TR->>ML: register model version, status=pending_review
  TR->>ML: stage done, run FINISHED

  loop every 5 s while queued or running
    FE->>API: GET /vds/chats/{id}/runs
    API->>T: run_status(run_id)
    T->>ML: get_run
    API-->>FE: status, stage, error_model vs error_baseline
  end
  FE-->>U: Typical error 20.3 vs 13.9. Beat it / Didn't beat it
```

Why the run is created **before** queueing: the page can show "Queued" right away, and if the worker crashes and Celery re-delivers the job (`acks_late`), it reuses the same run instead of making a duplicate.

### Flow 3: reviewing a model version

```mermaid
sequenceDiagram
  actor O as Operator
  participant FE as ModelsPage.tsx
  participant API as models.py
  participant T as tasks.py
  participant ML as MLflow registry

  O->>FE: open Model Management
  FE->>API: GET /vds/models
  API->>T: list_versions()
  T->>ML: search_model_versions + get_run per version
  ML-->>FE: name, version, status, verdict, errors, question
  O->>FE: Approve v2
  FE->>API: POST /vds/models/{name}/versions/2/review approved
  API->>API: operator check (403 for viewers)
  API->>T: review_version() under a lock
  T->>ML: any other approved version of this model? set it to pending_review
  T->>ML: tag v2 status=approved, reviewed_by, reviewed_at
  ML-->>FE: updated row
  FE-->>O: v2 moves to Approved tab
```

## Steps

The same flow in words, following one model's life:

1. **Read the data.** The first message makes `Session` load the CSV set by `VDS_DATA_PATH`. The LLM describes its layout once; that `DataMap` is saved in the chat so later messages skip the AI call.
2. **Understand the question.** `parse()` turns text into a `Request`. Code, not the AI, has the final say: unknown names are rejected, and a blank answer never wipes an earlier one.
3. **Ask once.** If the horizon, place or tolerance is missing, the agent asks one round of numbered questions. Anything still missing after that takes a default (24h, the place with most data, 10% of the median).
4. **Check and propose.** `run_checks()` decides if there is enough history and picks features. `build()` writes one card per place, or a "blocked" reason (e.g. "Needs at least 14 days of history").
5. **Approve.** "Looks good" with an unchanged request makes `_save()` write `<model-name>.json` in `data/vds/hypotheses/<chat-id>/`. The chat is now `done` and accepts no more messages.
6. **Queue.** The router creates one MLflow run per config and pushes a job to Redis. The chat row stores `{model_name, run_id}`.
7. **Train.** The worker (one job at a time, fresh process per job) runs `train.run()`. It updates the `stage` tag as it goes, so the page can show "Training: evaluating".
8. **Judge.** `evaluate()` compares the model to the "value stays the same" guess. Verdict is `pass` only if it beats that guess, its typical error (MAE) is within the user's tolerance, predictions are not NaN, and they stay in a sane range.
9. **Register.** The model goes into the MLflow registry as a new version tagged `status=pending_review` and `verdict=pass/fail`.
10. **Review.** An operator approves or rejects it on the Model Management page. Approving one version pushes the model's old approved version back to pending.

## Failure modes

| What breaks | What the user sees | Where it's handled |
|---|---|---|
| Data file missing | 503 "VDS data file not found" | `send_message` in router.py |
| LLM or agent error | 502 "The VDS agent failed" | `send_message` |
| Same chat saved in two tabs | 409 "This chat changed in another tab" | the `updated_at` check in the UPDATE |
| Message to a finished chat | 409 "This chat is finished" | `send_message` |
| MLflow down at approval | 503, chat stays in review, approve again | `send_message` |
| Redis down at approval | 503, run marked FAILED "training queue unavailable" | `send_message` + `fail_run` |
| Training crashes (bad path, FLAML error) | Training card shows the error text | `train()` in tasks.py marks the run FAILED |
| Training takes > ~28 min | Run fails via soft time limit instead of hanging on "running" | `soft_time_limit=1700` |
| MLflow down when listing/reviewing | 502 "Can't reach MLflow" | models.py, `list_runs` |
| Viewer tries to approve | 403 | `Depends(operator)` in models.py |

Known shortcuts (marked `ponytail:` in the code): one fixed dataset for every chat; the review lock only works inside one API process; listing does one MLflow call per version.

## Related

- Training queue design: `docs/superpowers/specs/2026-11-21-vds-training-queue-design.md`
- Model Management design: `docs/superpowers/specs/2026-11-21-model-management-design.md`
- [Hypothesis agent notes](../../backend/vds/HYPOTHESIS_AGENT.md)
- [VDS README](../../backend/vds/README.md)
