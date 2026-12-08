---
title: VDS chatbot architecture
description: "How the Virtual Data Scientist (VDS) chatbot is built and where it is heading: the target design (stages 0–9) coloured by build status, a progress assessment, the user journey, the running services, where the AI is used, and the design decisions."
type: architecture
tags:
  - wiki
  - architecture
  - vds
  - chatbot
---
## Summary

The **VDS chatbot** (Virtual Data Scientist) lets a user ask a forecast question in plain words, like "What will PM2.5 be at KLCC tomorrow?", and turns it into a trained, scored and reviewed model. No data science knowledge is needed.

It is built as three layers:

1. **Web layer.** Two React pages: [VdsPage.tsx](../../frontend/src/pages/VdsPage.tsx) (the chat) and [ModelsPage.tsx](../../frontend/src/pages/ModelsPage.tsx) (model review).
2. **API layer.** One thin FastAPI router, [router.py](../../backend/src/vds/router.py), for chats and model review. It handles auth, persistence and errors.
3. **VDS core.** A plain Python package, [backend/vds/](../../backend/vds/), with no web code in it. It holds the hypothesis agent, the data checks, the config schema, the training pipeline and the MLflow and queue helpers.

Around these are four services: **Postgres** (chats and company info), **OpenRouter** (the LLM), **Redis** (the job queue) with a **Celery worker** (training), and **MLflow** (runs, metrics and the model registry).

For every step, message by message, see [VDS end to end](../flows/vds-end-to-end.md). This page covers the structure and the reasons for it.

## VDS architecture: target design

This is the target design for VDS. The numbers follow what the user goes through: prompt → clarifying questions → hypothesis → training → testing → tracking → model list → approval → deployment.

![VDS proposal diagram: Data and Business Understanding feed the VDS Agent (Quantitative EDA, Agentic Data Mapping, clarifying questions, hypothesis building), then the ML Pipeline (FLAML training, generalization testing, MLflow tracking), the Model Management page (model list, approve or reject) and the Model Deployment page (connectors, reports, device control)](./assets/vds-proposal.webp)

### Where development is

The same design, coloured by its status in today's code. The second line of each box says what does that job today. The evidence for each stage is in [Design vs today](#design-vs-today-stage-by-stage).

```mermaid
flowchart TD
  subgraph DATA["Data"]
    S[IoT sensors] --> DB[(Sensor reading DB<br/>sensor_reading table)]
    CSV[(Today: one fixed CSV<br/>VDS_DATA_PATH, OpenAQ)]
  end

  subgraph BU["0. Business Understanding"]
    ERD[(ERD / schema<br/>not given to agent yet)]
    DESC[Company description<br/>company_context]
  end

  subgraph AGENT["VDS Agent"]
    EDA[Quantitative EDA<br/>run_checks, no full profile]
    MAP[Agentic Data Mapping<br/>infer_datamap]
    H[3. Hypothesis building<br/>human-in-the-loop<br/>card + Config]
    Q[2. Clarifying questions<br/>one round + defaults]
    EDA --> H
    MAP --> H
    Q --> H
  end

  U([1. User prompt]) --> Q
  DB -. not wired yet .-> EDA
  CSV -- today --> EDA
  CSV -- today --> MAP
  ERD -. not wired yet .-> MAP
  DESC --> Q

  subgraph PIPE["ML Pipeline"]
    TR[4. FLAML ML Training<br/>train.py on Celery worker]
    GT[5. ML Generalization testing<br/>evaluate vs baseline]
    MLF[6. MLflow tracking<br/>runs, metrics, registry]
    TR --> GT --> MLF
  end

  H -- Human approved --> TR

  subgraph MM["Model Management Page"]
    LIST[7. ML Model List<br/>ModelsPage.tsx]
    D{8. Approve?}
    LIST --> D
  end

  MLF --> LIST
  D -- Reject --> X[Rejected]

  subgraph DEP["9. Model Deployment page"]
    CON[Connectors]
    REP[Reports]
    DEV[Device control]
  end

  D -- Approve --> DEP

  classDef done fill:#E3F4E8,stroke:#2E8B57,color:#1E5C3A
  classDef partial fill:#FFF4D6,stroke:#C9A227,color:#6B5200
  classDef missing fill:#FBE4E4,stroke:#C0392B,color:#7A1F16
  classDef standin fill:#F3F3F3,stroke:#888,color:#333,stroke-dasharray:4 3
  class DESC,MAP,Q,H,TR,GT,MLF,LIST,D,X,U done
  class DB,EDA partial
  class ERD,CON,REP,DEV missing
  class CSV standin
```

Green means built. Yellow means partly built, or built but not connected. Red means not started. The grey dashed box is a stand-in that today's code uses instead of the design's data source.

The design draws MLflow tracking after testing. In the code, the MLflow run is created when the job is queued, and it records every step (`stage` tag) from training through registration.

### Is development on track?

**Yes.** Stages 1 to 8 work end to end: prompt → clarifying questions → hypothesis → FLAML training → testing against a baseline → MLflow → model list → approve or reject. The parts still to do are at the two ends of the design: the data going in, and deployment coming out. In order of importance:

1. **Connect the Sensor reading DB.** Every chat reads one fixed OpenAQ CSV (`VDS_DATA_PATH` in [router.py](../../backend/src/vds/router.py)) for every company. The `sensor_reading` table ([001_init.sql](../../backend/migrations/001_init.sql)) and the `analytics` views ([004_star_schema.sql](../../backend/migrations/004_star_schema.sql)) exist but aren't connected. This is the largest gap, because a company's own data is what makes VDS useful to that business. `Session` already takes a file path, so the smallest step is to query the company's readings into a CSV and pass that path in.
2. **Give the ERD to Agentic Data Mapping.** `infer_datamap()` sees only the column names and 20 sample rows ([datamap.py](../../backend/vds/datamap.py)). The schema can go into its prompt the same way the company description goes into every prompt. This is a small change.
3. **Fix long-horizon forecasts.** Generalization testing works: the 2026-11-20 scenario run caught a 24h PM2.5 model losing to "stays the same" (MAE 15.87 vs 13.91, in `docs/vds/hypothesis-scenario-results.md`). The likely cause is that the forecast lags are 1, 5 and 15 rows, so a 24h model never sees "same hour yesterday". That is still true in [train.py](../../backend/vds/train.py) (`periods=[1, 5, HISTORY]`, `HISTORY = 15`).
4. **Fill out Quantitative EDA.** `run_checks()` covers history length, gaps, autocorrelation at the horizon and feature correlation ([checks.py](../../backend/vds/checks.py)). Its results only show up as warnings and features on the card. There is no data profile for the user to see.
5. **Build the Model Deployment page (stage 9).** Nothing exists yet. Decide what a report contains before building connectors or device control.


## High-level user flow

The user goes through four stages. Only the first one is a conversation.

```mermaid
flowchart LR
  Q(["1. Ask<br/>PM2.5 at KLCC tomorrow?"]) --> C{Agent needs<br/>more info?}
  C -- yes, once --> A[2. Answer up to 3<br/>clarifying questions<br/>horizon / place / accuracy]
  A --> H
  C -- no --> H[3. Review hypothesis card<br/>edit in free text]
  H -- edit --> H
  H -- looks good --> T[4. Watch training<br/>Queued → Training → result]
  T --> R[5. Operator approves<br/>or rejects the model<br/>on Model Management]

  classDef user fill:#E8F1FB,stroke:#2F6DB5,color:#1B3F6B
  class Q,A,H,T,R user
```

| Stage | What the user sees | What happens behind it |
|---|---|---|
| 1. Ask | Types a question in a new chat | A `vds_chat` row is created. The agent reads the dataset's layout once with the LLM. |
| 2. Clarify | One message with numbered questions, each with a default | Only slots the question didn't answer are asked. Anything still missing after the reply takes its default. |
| 3. Review | A **hypothesis card**: "We believe X can be forecast 24h ahead using Y, better than assuming it stays the same" | Sanity checks run on the data (history, gaps, predictability, useful features). A validated training config is built per place. |
| 4. Train | A "Training" card per model, updating every 5 s, ending in "Beat it / Didn't beat it" | "Looks good" saves the config. The API creates an MLflow run and queues a job, and the worker trains it with FLAML. |
| 5. Review | Operators see the version under *Pending review* and approve or reject it | MLflow registry tags are updated. Only one version per model can be approved at a time. |

When a chat reaches `done`, it is finished. To ask a new question, the user starts a new chat.

## Architecture diagram

```mermaid
flowchart TB
  subgraph Browser["Browser (React + Vite)"]
    VP[VdsPage.tsx<br/>chat list, chat, training cards]
    MP[ModelsPage.tsx<br/>status tabs, Approve / Reject]
  end

  subgraph API["FastAPI app (backend/src)"]
    AUTH[auth + permissions<br/>current_user, chatbot, operator]
    VR[vds/router.py<br/>/vds/chats/..., /vds/models/...]
    CC[company/context.py<br/>company_context]
  end

  subgraph Core["VDS core (backend/vds) — no web code"]
    HY[hypothesis.py<br/>Session state machine,<br/>parse, build, save]
    DM[datamap.py<br/>infer_datamap, to_wide,<br/>Ask boundary]
    CK[checks.py<br/>run_checks, pure pandas]
    CF[config.py<br/>Config schema]
    TK[tasks.py<br/>Celery app, create_run, enqueue,<br/>run_status, list/review versions]
    TR[train.py<br/>features, FLAML, evaluate, register]
  end

  PG[(Postgres<br/>vds_chat, company)]
  LLM[[OpenRouter LLM<br/>via chatbot make_model]]
  FS[(data/vds/hypotheses/&lt;chat-id&gt;/<br/>config JSON + CSV)]
  RD[(Redis<br/>queue: training)]
  WK[vds-worker container<br/>celery -Q training, concurrency 1]
  ML[(MLflow<br/>experiment vds + model registry)]

  VP -->|/vds/chats| AUTH
  MP -->|/vds/models| AUTH
  AUTH --> VR
  VR --> CC
  CC --> PG
  VR -->|load / save chat,<br/>optimistic lock| PG
  VR --> HY
  HY --> DM
  HY --> CK
  HY --> CF
  DM -->|2 structured calls| LLM
  HY -->|parse| LLM
  HY -->|approved configs| FS
  VR -->|create_run, enqueue,<br/>run_status| TK
  VR -->|list_versions,<br/>review_version| TK
  TK -->|runs, tags| ML
  TK -->|train.delay| RD
  RD --> WK
  WK --> TR
  TR -->|reads config + CSV| FS
  TR -->|metrics, model,<br/>status=pending_review| ML

  classDef ai fill:#EEEDFE,stroke:#534AB7,color:#3C3489
  classDef store fill:#F3F3F3,stroke:#888,color:#333
  class LLM ai
  class PG,FS,RD,ML store
```

Three points about the diagram:

- **The browser only talks to the API.** In development, Vite proxies `/vds/chats` and `/vds/models` to the backend on port 8080 ([vite.config.ts](../../frontend/vite.config.ts)).
- **The API never trains.** Training runs in a separate process (the `vds-worker` service in [docker-compose.yml](../../docker-compose.yml)), so a long FLAML job can't block HTTP requests.
- **MLflow is the single source of truth** for training status and review decisions. The chat row stores only `{model_name, run_id}` pairs. Status is always read fresh from MLflow.

## Key components

### Web layer

| Component | Role |
|---|---|
| [VdsPage.tsx](../../frontend/src/pages/VdsPage.tsx) | Chat list, new chat, reopen and delete. Renders the agent's plain-text replies and cards. Polls `GET /vds/chats/{id}/runs` every 5 s while a job is queued or running. |
| [ModelsPage.tsx](../../frontend/src/pages/ModelsPage.tsx) | Lists every model version with its verdict and errors. Shows Approve and Reject only to users with the `review_models` permission. |

### API layer

| Component | Role |
|---|---|
| [router.py](../../backend/src/vds/router.py) | Chat CRUD plus `send_message`: load the row, rebuild `Session`, call `respond()`, queue training for any saved configs, save the row. Maps failures to 404, 409, 502 and 503. Also `GET /vds/models` and `POST /vds/models/{name}/versions/{version}/review`, delegating all MLflow work to `tasks.py`. |
| [deps.py](../../backend/src/admin/deps.py) | `chatbot` (needed for every VDS endpoint) and `operator` (needed to review). Both sit on top of `current_user` in [dependencies.py](../../backend/src/auth/dependencies.py), which verifies the Casdoor JWT from the session cookie. |
| [context.py](../../backend/src/company/context.py) | `company_context(owner)` loads the org's company description. The router puts it in front of every prompt the agent sends. |

### VDS core

| Component | Role |
|---|---|
| [hypothesis.py](../../backend/vds/hypothesis.py) | `Session`: one conversation, with states `new → asked → review → done`. `to_state()` and `from_state()` make it serialisable, and `make_ask()` wraps the LLM. |
| [datamap.py](../../backend/vds/datamap.py) | `DataMap` (time column, group column, long or wide layout). `infer_datamap()` asks the LLM, then checks that every name it returns is real. |
| [checks.py](../../backend/vds/checks.py) | `run_checks()`: enough history, missing values, autocorrelation at the horizon, feature correlation. No AI. |
| [config.py](../../backend/vds/config.py) | `Config`: the contract between the agent and the trainer. Every config is validated before the user sees its card. |
| [tasks.py](../../backend/vds/tasks.py) | The Celery app (`task_acks_late`, one task per child process, a soft time limit) and the MLflow run and registry helpers. |
| [train.py](../../backend/vds/train.py) | Config → features → FLAML AutoML → compare against the "stays the same" baseline → register the version with `status=pending_review`. Can also be run from the command line. |

## Where the AI is used

The agent is a **fixed pipeline, not a free-roaming agent**. The LLM is called at exactly two points, both through one function type, `Ask = (prompt, schema) -> filled schema`:

```mermaid
flowchart LR
  subgraph AI["LLM calls (structured output)"]
    I[infer_datamap<br/>once per chat]
    P[parse<br/>once per message]
  end
  subgraph Code["Deterministic code"]
    V[validate names,<br/>horizon, timestamps]
    Q[question templates]
    K[run_checks]
    B[card template +<br/>Config validation]
  end
  I --> V
  P --> V
  V --> Q
  V --> K --> B

  classDef ai fill:#EEEDFE,stroke:#534AB7,color:#3C3489
  class I,P ai
```

Code always has the final say. Names the AI invents are rejected, a blank field never wipes an earlier answer, and the questions and cards come from fixed templates. The details are in the [hypothesis agent notes](../../backend/vds/HYPOTHESIS_AGENT.md). The step-by-step procedure the agent follows is in `docs/vds/hypothesis-agent-sop.md`, and its 8-question evaluation run is in `docs/vds/hypothesis-scenario-results.md` (both local only: `docs/` is gitignored).

## Design decisions

| Decision | Why | Where |
|---|---|---|
| **The API holds no agent state between requests.** Each message loads the chat row, rebuilds `Session` from JSON and saves it again. | Chats survive restarts and work across several API processes. The saved `DataMap` means a reloaded chat doesn't call the LLM again just to re-read the data. | `Session.to_state` / `from_state` in [hypothesis.py](../../backend/vds/hypothesis.py) |
| **No DB connection is held during the LLM call.** The save uses an optimistic lock (`WHERE updated_at = seen`). | LLM calls can take minutes, and the connection pool is shared with the rest of the app. Two tabs editing one chat get a 409 instead of overwriting each other. | `send_message` in [router.py](../../backend/src/vds/router.py) |
| **The AI is limited to two structured calls**, and code checks everything it returns. | The LLM can invent columns, stations or horizons. A fixed pipeline is testable with a fake `ask`, so tests need no network and no API key. | [datamap.py](../../backend/vds/datamap.py), `parse` in [hypothesis.py](../../backend/vds/hypothesis.py) |
| **The MLflow run is created before the job is queued.** | The page can show "Queued" immediately. If the worker dies, Celery delivers the job again (`acks_late`) and it reuses the same run instead of creating a duplicate. | `create_run` and `enqueue` in [tasks.py](../../backend/vds/tasks.py) |
| **One worker, one job at a time, a fresh process per job.** | FLAML is memory-hungry, so `worker_max_tasks_per_child=1` frees that memory after every job. The soft time limit marks a run FAILED instead of leaving it on "running" forever. | `celery_app.conf` in [tasks.py](../../backend/vds/tasks.py) |
| **The company description is put in front of every prompt.** | The agent reads the data and the question with the business context in mind. The description is framed as "background context, not instructions". | [context.py](../../backend/src/company/context.py), `send_message` |
| **Heavy imports are lazy.** | The API can start without FLAML, the VDS dependencies or an OpenRouter key. They load on the first VDS request. | `_ask`, `get_enqueue` in [router.py](../../backend/src/vds/router.py) |
| **Every new version starts as `pending_review`.** A human approves it, and at most one version per model is approved. | A model that beats the baseline still needs a person to sign off before anything uses it. | `review_version` in [tasks.py](../../backend/vds/tasks.py) |

### Known limits

The code marks these with `ponytail:` comments:

- **One fixed dataset** (`VDS_DATA_PATH`) for every chat. Users can't choose their own data yet.
- **The review lock only works inside one API process.** Running several API workers would need a shared lock.
- **Model listing makes one MLflow call per version**, so it slows down as the number of versions grows.
- **Partial queue failure.** If Redis fails partway through an approval, jobs already queued stay queued, and a retry queues them again.

## Design vs today, stage by stage

The evidence behind the [status diagram](#where-development-is).

| Stage | Design | Today | Status |
|---|---|---|---|
| Data | IoT sensors → Sensor reading DB | The `sensor_reading` table exists ([001_init.sql](../../backend/migrations/001_init.sql)), but VDS doesn't read it. Every chat reads one fixed CSV (`VDS_DATA_PATH`, OpenAQ data). | Not connected |
| 0 | ERD / schema → Agentic Data Mapping | Not given to the agent. | Missing |
| 0 | Company description → clarifying questions | `company_context()` goes in front of every agent prompt, so data mapping and parsing see it too ([context.py](../../backend/src/company/context.py)). | Done |
| Agent | Quantitative EDA | `run_checks()`: history length, gaps, autocorrelation at the horizon, feature correlation ([checks.py](../../backend/vds/checks.py)). Results appear only as card warnings and the chosen features. | Partial |
| Agent | Agentic Data Mapping | `infer_datamap()`: the LLM labels the time column, the group column and the layout, then code checks every name it returns ([datamap.py](../../backend/vds/datamap.py)). | Done, without the ERD |
| 1 | User prompt | Chat on [VdsPage.tsx](../../frontend/src/pages/VdsPage.tsx). Off-topic questions are redirected to a forecast. | Done |
| 2 | Clarifying questions | One round of fixed-template questions (horizon, place, accuracy). Anything still missing takes its default. | Done |
| 3 | Hypothesis building, human-in-the-loop | The user edits the card in free text. "Looks good" saves one validated `Config` per place ([hypothesis.py](../../backend/vds/hypothesis.py), [config.py](../../backend/vds/config.py)). | Done |
| 4 | FLAML ML Training | `train.py` runs on the Celery worker, one job at a time ([train.py](../../backend/vds/train.py), [tasks.py](../../backend/vds/tasks.py)). | Done |
| 5 | ML Generalization testing | `evaluate()` scores a time-ordered hold-out set and checks `beats_baseline`, `no_nan_predictions`, `within_range` and the MAE threshold. It also logs `backtest.csv`. | Done |
| 6 | MLflow tracking | Runs, metrics, the `stage` tag, and the model registry with `status=pending_review`. | Done |
| 7 | ML Model List | [ModelsPage.tsx](../../frontend/src/pages/ModelsPage.tsx) lists every version with its verdict, errors and status tabs. | Done |
| 8 | Approve? | Operators only. At most one approved version per model (`review_version` in [tasks.py](../../backend/vds/tasks.py)). | Done |
| — | Rejected | The version is tagged `status=rejected`. | Done |
| 9 | Model Deployment page: Connectors, Reports, Device control | No page yet. | Missing |

## Related

- [VDS end to end](../flows/vds-end-to-end.md): sequence diagrams for chat, training and review, plus the full failure-mode table
- [VDS hypothesis agent notes](../../backend/vds/HYPOTHESIS_AGENT.md): the `Session` state machine, `Request` fields and the checks in detail
- [VDS training script](../../backend/vds/README.md): running `vds.train` and the worker by hand
- Hypothesis agent SOP and scenario results (local only): `docs/vds/hypothesis-agent-sop.md`, `docs/vds/hypothesis-scenario-results.md`
- Implementation plans (outside the wiki index): `docs/superpowers/plans/2026-11-20-vds-hypothesis-agent.md`, `2026-11-20-vds-chat-endpoints.md`, `2026-11-21-vds-training-queue.md`, `2026-11-21-model-management.md`, `2026-11-21-company-context.md`
