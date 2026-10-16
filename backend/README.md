# Backend

API for the Armstrong Environment Monitor: Casdoor login, user admin, inventory (locations, devices, sensors), and the AI chat.

## Contents

1. [Stack](#stack)
2. [Start](#start)
3. [The architecture](#the-architecture)
4. [Add an endpoint](#add-an-endpoint)
5. [Add a feature permission](#add-a-feature-permission)
6. [Add a chatbot tool](#add-a-chatbot-tool)
7. [Change the database](#change-the-database)
8. [Tests and evals](#tests-and-evals)
9. [Things to watch](#things-to-watch)

## Stack

| Layer | What we use | Notes |
| --- | --- | --- |
| Foundation | **Python 3.11+** + **FastAPI** + **uvicorn** | One app in `src/main.py`, one router per feature |
| Config | **pydantic-settings** | Each feature reads its own vars from `backend/.env` |
| Login and users | **Casdoor** (`casdoor` SDK) + `pyjwt` | Casdoor owns users, passwords, roles. We store none of them |
| App data | **Postgres 17** + **psycopg 3** (`psycopg_pool`) | Raw SQL, no ORM. Pool in `src/db.py` |
| Chatbot | **LangChain** + **LangGraph** + **Gemini** (`langchain-google-genai`) | Chat history in Postgres via `PostgresSaver` |
| Tests | **pytest** + FastAPI `TestClient` | In `tests/` |
| Evals | **MLflow** | In `evals/`. Needs `requirements-eval.txt` |

There is no ORM and no migration tool. SQL is plain strings in the routers and `.sql` files in `migrations/`.

## Start

Needs Python 3.11+, Docker, and the repo's `docker-compose.yml` running (Casdoor and Postgres). First time on a machine: follow [docs/SETUP.md](../docs/SETUP.md) to create the Casdoor org, app and test user.

1. `cd backend && python3 -m venv .venv && source .venv/bin/activate`
2. `pip install -r requirements.txt`
3. `cp .env.example .env`, then fill it in (table below)
4. From the repo root: `docker compose up -d casdoor database`
5. Create the app database and run the migrations by hand, in order:
   ```
   docker compose exec database createdb -U admin armstrong
   psql "$DATABASE_URL" -f backend/migrations/001_init.sql
   psql "$DATABASE_URL" -f backend/migrations/002_company_casdoor_org.sql
   ```
6. `python -m src.main` from `backend/`. API on http://localhost:8080, interactive docs at http://localhost:8080/docs

Run commands from `backend/`. Imports are `src.x`, so `python -m src.main` works and `python src/main.py` does not.

| Variable | Used by | Notes |
| --- | --- | --- |
| `CASDOOR_ENDPOINT`, `CASDOOR_CLIENT_ID`, `CASDOOR_CLIENT_SECRET`, `CASDOOR_ORG`, `CASDOOR_APP` | `src/auth/config.py` | From the Casdoor application page. **Required**: the app won't boot without them |
| `REDIRECT_URI` | `src/auth/config.py` | Must match the redirect URL registered in Casdoor |
| `DATABASE_URL` | `src/chatbot/config.py`, `src/db.py` | **Required**. Postgres with the app schema |
| `GOOGLE_API_KEY` | `src/chatbot/config.py` | Only needed when the chat is actually used |
| `SMTP_*` | `src/admin/config.py` | Only needed to send invite emails |
| `EVAL_OWNER`, `EVAL_USER` | `evals/` | A real Casdoor org and user from your dev DB |

Never commit `.env`. It holds the Casdoor client secret.

The frontend dev server proxies `/auth`, `/admin`, `/chat`, `/inventory` to `:8080`. A new router prefix needs adding to the proxy in `frontend/vite.config.ts`.

## The architecture

### What it looks like

One router file per feature. Every protected route declares **who may call it** as a FastAPI dependency, and the dependency runs before the route body.

```mermaid
flowchart TB
    R["<b>Router</b><br/>routes, request models, SQL or Casdoor calls<br/>inventory/router.py"]
    D["<b>Dependency</b><br/>who may call this<br/>admin/deps.py, auth/dependencies.py"]
    C["<b>Casdoor helpers</b><br/>users, roles<br/>admin/casdoor.py"]
    P[("Postgres<br/>src/db.py pool")]
    K[("Casdoor")]

    R -->|"Depends(...)"| D
    D -->|"reads session cookie, verifies JWT"| K
    R -->|"raw SQL"| P
    R -->|"calls"| C
    C -->|"SDK"| K
```

| Part | Lives in | Does | Must not |
| --- | --- | --- | --- |
| **Router** | `src/<feature>/router.py` | Paths, request models, the query or SDK call | Read the cookie or decode a token itself |
| **Dependency** | `src/auth/dependencies.py`, `src/admin/deps.py` | Turn the session cookie into a verified user, then check role or feature | Touch the database |
| **Casdoor helpers** | `src/admin/casdoor.py` | Read and write users and roles for one org | Know about HTTP |
| **`src/db.py`** | `src/db.py` | One shared connection pool, opened on first use | Hold queries |

One request, a company admin adding a location:

```mermaid
sequenceDiagram
    actor U as Browser
    participant R as inventory/router.py
    participant CU as current_user
    participant OA as org_admin
    participant CI as company_id
    participant DB as Postgres

    U->>R: POST /inventory/locations (session cookie)
    R->>CU: Depends
    CU->>CU: session id → token → verify JWT and audience
    alt no session or bad token
        CU-->>U: 401
    end
    CU->>OA: user
    alt not isAdmin
        OA-->>U: 403 Org admin only
    end
    OA->>CI: user
    CI->>DB: SELECT company_id WHERE casdoor_org = user.owner
    alt no company for this org
        CI-->>U: 403 No company for this org
    end
    CI->>R: company_id
    R->>DB: INSERT INTO location (..., company_id)
    DB-->>R: new row
    R-->>U: 201 + row
```

### Folder layout

```
backend/
  src/
    main.py              builds the app, mounts the four routers, runs uvicorn on :8080
    db.py                get_pool(): shared Postgres pool
    auth/                login, callback, /me, logout, password change
      service.py         the Casdoor SDK client and the in-memory `sessions` dict
      dependencies.py    current_user: cookie → session → verified JWT payload
    admin/               Users & Access (invite, role, features, suspend, delete)
      deps.py            roles, features, org_admin, chatbot, users_viewer, permissions()
      casdoor.py         org_sdk(org) and the role/user helpers
      mail.py            invite email over SMTP
    inventory/           locations → devices → sensors, scoped to the caller's company
    chatbot/
      router.py          POST /chat and /chat/stream
      model.py           Gemini model, agent, Postgres checkpointer
      tools.py           the tools the model can call
  migrations/            numbered .sql files, run by hand
  tests/                 pytest
  evals/                 MLflow chatbot evals
```

### Who may call what

Casdoor holds the answer. A role named `role_<x>` is a member role and a role named `feature_<x>` is a feature flag. `src/admin/deps.py` is the single place that turns them into checks.

| Dependency | Passes when | Used by |
| --- | --- | --- |
| `current_user` | Valid session and JWT | everything below, and `/auth/me`, `/auth/password` |
| `org_admin` | `isAdmin` | all `/admin` writes, all `/inventory` routes (via `company_id`) |
| `users_viewer` | admin or `feature_users` | `GET /admin/users` (read only) |
| `chatbot` | admin, `role_operator`, or `feature_chatbot` | `/chat`, `/chat/stream` |
| `operator` | admin or `role_operator` | available, no route uses it yet |

`GET /auth/me` returns `permissions(user)`. The frontend uses that list to show or hide sidebar entries. The routes enforce the same rules; hiding in the UI is not security.

### Errors and auth

```mermaid
flowchart TD
    Q["Request"] --> CK{"session cookie<br/>known?"}
    CK -->|no| E401["401 Not logged in"]
    CK -->|yes| J{"JWT valid,<br/>not expired,<br/>audience matches?"}
    J -->|no| E401b["401 Invalid or expired token"]
    J -->|yes| P{"role or feature<br/>check passes?"}
    P -->|no| E403["403"]
    P -->|yes| B["route body"]
    B -->|"missing or other org's row"| E404["404 Not found"]
    B -->|"duplicate"| E409["409 Already exists"]
    B -->|"bad body"| E422["422 (pydantic)"]
```

- **Raise `HTTPException(status, "message")`**. The frontend shows that text, so make it readable.
- **Session:** the Casdoor JWT is too big for a cookie, so the cookie holds a random id and `sessions[sid]` holds the token. It lives in memory, so a backend restart logs everyone out.
- **Tenancy:** every `/inventory` query is scoped by `company_id`. Another company's row returns 404, not 403, so ids don't leak.

## Add an endpoint

Worked example: `GET /inventory/alerts`, company admins only. Inventory is the pattern to copy.

1. **Add the table.** See [Change the database](#change-the-database).
2. **Add the route** to the feature's `router.py`. Reuse the helpers at the top of `inventory/router.py` (`rows`, `row`, `create`, `update`, `deactivate`, `require`):
   ```python
   class AlertIn(BaseModel):
       message: Name
       severity: Literal["low", "high"] = "low"

   @router.get("/alerts")
   def list_alerts(cid: int = Depends(company_id)):
       return rows("SELECT * FROM alert WHERE company_id = %(cid)s ORDER BY alert_id", {"cid": cid})

   @router.post("/alerts", status_code=201)
   def add_alert(body: AlertIn, cid: int = Depends(company_id)):
       return create("alert", {"company_id": cid}, body)
   ```
   `company_id` already includes `org_admin`, so the route is admin-only and scoped to the caller's company.
3. **New feature, new folder?** Make `src/<feature>/router.py` with `router = APIRouter(prefix="/<feature>", tags=["<feature>"])`, then add two lines to `src/main.py`: the import and `app.include_router(...)`.
4. **Tell the frontend.** A new prefix goes in the proxy list in `frontend/vite.config.ts`, and the response shape goes in the frontend service's types.
5. **Write a test.** Copy the shape of `tests/test_inventory.py`.

Rules:
- **SQL parameters, always.** `%(name)s` placeholders. Only table and column names from our own code go into an f-string, never anything from the request.
- **Scope every query** to the caller's company (inventory) or org (`org_sdk(user["owner"])`, admin). A route with no scope is a cross-tenant leak.
- **Delete means `status = 'inactive'`** (`deactivate`), so history and foreign keys survive.
- Request bodies are `pydantic` models. Validate there (`Field(ge=..)`, `Literal`, `Name`), not inside the route.

## Add a feature permission

Features are the checkboxes on the Users & Access page. Each one is a Casdoor role called `feature_<name>`, created the first time it is assigned.

1. Add the name to `FEATURES` in `src/admin/deps.py`.
2. Add a check function and dependency next to `chatbot` / `users_viewer`, or use `require_feature("name")` on a route.
3. Add it to `permissions()` in the same file, so `/auth/me` reports it.
4. Frontend: sidebar entry with `permission: "<name>"` (see the frontend README).

Member roles work the same way with `ROLES` and the `role_` prefix. The first entry in `ROLES` is what a user with no role counts as.

## Add a chatbot tool

Tools live in `src/chatbot/tools.py`. The model sees the function's **docstring** as the tool description, so write it for the model.

1. Write the function with `@tool`. Take `runtime: ToolRuntime[ChatContext]` if you need to know who is asking:
   ```python
   @tool
   def count_devices(runtime: ToolRuntime[ChatContext]) -> int:
       """Count this company's active devices."""
       owner = runtime.context.owner   # set by the server from the login token
       ...
   ```
2. Add it to `TOOLS` in `src/chatbot/model.py`.
3. Add a test in `tests/` and a question to `evals/dataset.py` that should call it.

Rules:
- **Identity comes from `ChatContext`, never from tool arguments.** The model can't be talked into reading another user's or company's data if the tool takes no `owner` parameter.
- **Return only fields the model needs.** No ids, password hashes or tokens. `get_my_profile` shows the whitelist pattern.
- The agent is built lazily in `get_agent()`, so the app boots without `GOOGLE_API_KEY` or Postgres. Keep it that way.
- Chat history is one thread per user: `thread_id = "<org>/<name>"`.

## Change the database

1. Add a **new** numbered file: `migrations/003_<what>.sql`, wrapped in `BEGIN; ... COMMIT;`. Never edit an old one.
2. Run it by hand: `psql "$DATABASE_URL" -f backend/migrations/003_<what>.sql`.
3. Tell teammates to run it too. There is no migration tool and no record of which files ran.

`"user"` is a reserved word in Postgres, so always quote it. `get_database_schema` lets the chatbot read the live schema, so a new table is visible to it with no code change.

## Tests and evals

```
cd backend
pytest                                    # all tests
pytest tests/test_inventory.py -k other_company  # one file, filtered
python -m evals.run_eval --variant baseline --limit 2
```

- **Tests** override `current_user` with a fake user (`login()` in `tests/test_inventory.py`) and mock the Casdoor SDK. Inventory and search tests need the dev Postgres from `DATABASE_URL` and clean up their own `t-inv-*` rows. `tests/conftest.py` sets dummy Casdoor vars so imports work.
- **Evals** score the chatbot on a question set (`evals/dataset.py`) per variant (`evals/variants.py`). Run `docker compose up -d mlflow` first, then compare runs at http://localhost:5001. Needs `pip install -r requirements-eval.txt`, `GOOGLE_API_KEY`, `EVAL_OWNER`, `EVAL_USER`. Set `LOCATION` in `evals/dataset.py` to a real location name. To try a new prompt, model or tool set, add an entry to `VARIANTS`.

## Things to watch

- **Sessions are in memory** (`auth/service.py`). Restarting the backend, or running two workers, drops logins. Single process only.
- **Suspending a user** blocks new logins, not tokens already issued. They stay valid until expiry.
- **`org_display_name` is cached forever.** Restart after renaming an org in Casdoor.
- **Config loads at import.** A missing Casdoor var or `DATABASE_URL` crashes startup with a pydantic error.
- **Admin routes act on the caller's org only.** `check_name` rejects `/` in usernames because the Casdoor SDK would read `org/name` as another org's user. Keep that check on any new route that takes a username.
- **Don't invent a second way to check permissions.** Route checks go through `src/admin/deps.py`, so `/auth/me` and the routes can't disagree.
- Quick check on layering: `grep -rn "request.cookies" src` should only match `src/auth/`.
