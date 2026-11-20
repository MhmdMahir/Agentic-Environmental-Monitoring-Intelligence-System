# INFO: what the `zhenyu-main` branch contains

Read this first if you are new. It explains what exists, where it lives, and how each piece works.
To run the project, follow [docs/SETUP.md](docs/SETUP.md). This file explains the code.

---

## 1. The big picture

**What the product is:** a web app for monitoring environmental conditions and corrosion (silver and copper) in company facilities, using IoT devices and sensors. See [README.md](README.md) for the full vision.

**What is actually built on this branch** (the README describes more than exists):

| Area | Status |
|------|--------|
| Login / logout through Casdoor | Done |
| Users & Access (invite, roles, features, suspend, delete) | Done |
| Change own password | Done |
| Inventory CRUD: locations, devices, sensors (Sensors page) | Done |
| AI chatbot (OpenRouter) with chat history, streaming, and inventory search | Done |
| Landing page (`/`) | Done |
| Main dashboard page | **Mock data.** It is a UI template ("Three-Way Match Audit"), not real sensor data |
| Sensor readings (ingestion, charts, history) | **Not built.** The `sensor_reading` table exists but nothing writes or reads it |
| VDS / VBI, RAG documents, dashboards table | **Not built.** Tables exist in the schema only |

### The 4 running parts

```
 Browser ──► Frontend (Vite, :5173) ──proxy──► Backend (FastAPI, :8080)
                                                  │        │        │
                                                  ▼        ▼        ▼
                                              Casdoor   Postgres   OpenRouter
                                              (:8000)   (:5432)    (API)
```

| Part | Tech | What it does |
|------|------|--------------|
| Frontend | React 19, Vite, TypeScript, Tailwind 4 | The website |
| Backend | Python, FastAPI | API. Checks who you are, enforces permissions, talks to everything else |
| Casdoor | Docker image `casbin/casdoor` | Login system. Stores users, passwords, organizations, roles |
| Postgres | Docker image `postgres:17` | Stores app data (companies, locations, devices, sensors) and chat history. Casdoor also uses this server, in its own database |
| OpenRouter | LLM API | Routes the chatbot to its model (`z-ai/glm-5.3-flash`) |

VDS training adds three more: **Redis** (Docker, :6379) holds queued training jobs, a **Celery worker** (Docker service `vds-worker`) trains them, and **MLflow** (Docker, :5001) stores runs and models. See [backend/vds/README.md](backend/vds/README.md#training-from-the-chat).

---

## 2. Repo map

```
backend/
  src/
    main.py          App entry. Registers the 4 routers.
    db.py            One shared Postgres connection pool.
    auth/            Login, logout, "who am I", change password.
    admin/           Users & Access: invite, roles, features, suspend, delete. Permission rules live here.
    inventory/       Locations / devices / sensors CRUD.
    chatbot/         LLM agent, its tools, the /chat endpoints.
  migrations/        SQL files for the app database (run by hand).
  tests/             pytest tests.
  .env.example       Template for backend/.env.
frontend/
  src/
    App.tsx          Routes + loads the logged-in user.
    pages/           One file per page.
    components/ui/   shadcn-style building blocks (button, table, chat, ...).
    components/watermelon/   Dashboard layout/template pieces (sidebar, topbar, chat sidebar, data table).
  vite.config.ts     Proxy rules to the backend.
conf/app.conf.example   Casdoor config template.
docker-compose.yml      Starts Casdoor + Postgres.
docs/SETUP.md           Step-by-step local setup.
```

---

## 3. How login works (read this, everything depends on it)

We do **not** store passwords or users in our own tables. Casdoor does. The backend only checks the proof Casdoor gives.

Code: [backend/src/auth/](backend/src/auth/)

1. User clicks **Log in** on the landing page. This is a plain link to `/auth/login`.
2. `GET /auth/login` ([router.py](backend/src/auth/router.py)) makes a random `state` string, saves it in a short-lived cookie (`oauth_state`), and redirects the browser to Casdoor's login page.
   - `state` blocks CSRF: the callback must come back with the same value.
3. User signs in on Casdoor. Casdoor redirects to `REDIRECT_URI` (`http://localhost:5173/auth/callback`) with `?code=...&state=...`. Vite proxies `/auth` to the backend, so the backend receives it.
4. `GET /auth/callback` checks `state` matches the cookie, then trades the `code` for a JWT access token using the Casdoor SDK.
5. The JWT is **too big for a cookie** (over 4096 bytes). So the backend makes a random session id, stores `session_id -> JWT` in a Python dict (`sessions` in [service.py](backend/src/auth/service.py)), and puts only the session id in an `httponly` cookie named `session`.
6. Browser lands on `/dashboard`.

**On every protected request**, the `current_user` dependency ([dependencies.py](backend/src/auth/dependencies.py)):
1. Reads the `session` cookie and looks up the JWT. No match gives `401 Not logged in`.
2. Verifies the JWT signature using Casdoor's public keys (JWKS, fetched from `/.well-known/jwks`) and checks it has not expired.
3. Checks the `aud` (audience) claim. Our single Casdoor app serves many organizations, and Casdoor issues `<clientId>-org-<org>` for each. We accept the app's client id or the user's org version.
4. Returns the decoded token as a dict. Useful keys: `name`, `owner` (the user's organization), `isAdmin`, `roles`, `email`.

Things to know:
- **Sessions live in memory.** Restart the backend and everyone is logged out. This is marked `ponytail:` in the code (a deliberate shortcut). Move to Redis or the DB if you need persistence or multiple workers.
- **Roles are inside the token.** When an admin changes someone's roles, the change only shows after that person logs in again. The UI says "Changes apply at the member's next login."
- **Multi-tenant:** "organization" in Casdoor = one customer company. `user["owner"]` is the org name, and almost every query is scoped by it.
- `GET /auth/me` returns `{name, email, org, isAdmin, permissions}`. The frontend calls it on load to know who is logged in.
- `GET /auth/logout` deletes the session and cookie, then redirects to `/`.
- `POST /auth/password` changes the password. It first verifies the old password (the SDK call runs with the app's credentials, not the user's, so we must check by hand), then sets the new one (min 8 chars).

---

## 4. Permissions (roles and features)

Code: [backend/src/admin/deps.py](backend/src/admin/deps.py). **This file is the single source of truth for who can do what.**

There are three layers. All three are stored as **Casdoor roles** (so there is no extra permission table in our DB).

| Layer | Where it comes from | Values |
|-------|--------------------|--------|
| **Org admin** | Casdoor user flag `isAdmin` | yes / no |
| **Member role** | Casdoor role named `role_<name>` | `viewer` (default if none), `operator` |
| **Feature** | Casdoor role named `feature_<name>` | `chatbot`, `users` |

Rules (each one is a FastAPI dependency you put on a route with `Depends(...)`):

| Dependency | Who passes |
|------------|-----------|
| `org_admin` | Admins only |
| `operator` | Admins and users with `role_operator` |
| `chatbot` | Admins, operators, or anyone with `feature_chatbot` |
| `users_viewer` | Admins, or anyone with `feature_users` (read-only view of the Users page) |
| `require_feature(name)` | Admins, or anyone with `feature_<name>` |

`permissions(user)` builds the list of feature names the user may use. `/auth/me` sends it to the frontend, which uses it to show or hide the chat button and the Users & Access menu.

**Important:** hiding things in the UI is only cosmetic. The backend dependency is what actually blocks access. Always add the dependency to the route.

**To add a new feature flag:** add its name to `FEATURES` in `deps.py`. The Users page shows a new checkbox column automatically, and Casdoor roles are created on first use.

---

## 5. Backend modules in detail

### 5.1 `main.py`
Creates the FastAPI app and includes four routers: `/auth`, `/admin`, `/chat`, `/inventory`. Run it with `python -m src.main` from `backend/` (port 8080, auto-reload).

### 5.2 `admin/` — Users & Access
Files: [router.py](backend/src/admin/router.py) (HTTP routes), [casdoor.py](backend/src/admin/casdoor.py) (talks to Casdoor), [deps.py](backend/src/admin/deps.py) (permissions), [mail.py](backend/src/admin/mail.py) (email), [config.py](backend/src/admin/config.py) (SMTP settings).

**Tenant isolation trick:** `org_sdk(org)` makes a copy of the Casdoor SDK object with `org_name` set to the caller's org. Every Casdoor call then only sees that org. The org always comes from the verified token, never from the request body.

| Route | Who | What it does |
|-------|-----|--------------|
| `GET /admin/users` | `users_viewer` | Lists users with role, features, suspended flag. Also returns `canEdit` (true only for admins) so the UI knows to lock controls |
| `POST /admin/users` | admin | **Invite.** Creates the user in Casdoor with a random 10-character password, sets role and features, emails the credentials |
| `PUT /admin/users/{name}/features` | admin | Replaces the user's feature list |
| `PUT /admin/users/{name}/role` | admin | Sets `viewer` or `operator` |
| `PUT /admin/users/{name}/suspended` | admin | Suspend / reactivate (sets Casdoor's `isForbidden`). Cannot suspend yourself |
| `DELETE /admin/users/{name}` | admin | Delete. The user **must be suspended first** (409 otherwise). Cannot delete yourself |

How it works inside:
- **Features and roles are diffed.** `set_features` compares current vs wanted and adds or removes only the difference. Missing Casdoor roles are created on demand (`ensure_role`).
- **Name check:** usernames containing `/` are rejected (`check_name`). The SDK treats `org/name` as a full id, so a slash could reach into another org.
- **Invite email failure:** if SMTP fails, the user is already created. The API returns `502 "user created, email failed"` so the admin knows.
- **Suspension caveat:** Casdoor refuses new logins for suspended users, but a token already issued stays valid until it expires.
- **Email:** plain SMTP with STARTTLS ([mail.py](backend/src/admin/mail.py)). Set `SMTP_*` in `.env`. For Gmail use `smtp.gmail.com:587` plus an app password.

### 5.3 `inventory/` — locations, devices, sensors
File: [router.py](backend/src/inventory/router.py). Admin only.

The data hierarchy is **Company → Location → Device → Sensor**:

| Route | Purpose |
|-------|---------|
| `GET/POST /inventory/locations` | List / create locations |
| `PUT/DELETE /inventory/locations/{id}` | Edit / deactivate |
| `GET/POST /inventory/locations/{id}/devices` | Devices of a location |
| `PUT/DELETE /inventory/devices/{id}` | Edit / deactivate |
| `GET/POST /inventory/devices/{id}/sensors` | Sensors of a device |
| `PUT/DELETE /inventory/sensors/{id}` | Edit / deactivate |

How it works:
1. **Find the company.** The `company_id` dependency looks up `company.casdoor_org = <caller's org>`. No row gives `403 "No company for this org"`. (So an admin must have a `company` row linked to their Casdoor org. See section 7.)
2. **Scope every query.** `LOC`, `DEV`, `SEN` are SQL fragments that only match rows belonging to the caller's company (a device is checked by walking device → location → company). Every read, update, and delete includes one. This is what stops company A from touching company B's data. Cross-company access returns 404, not 403, so it does not reveal what exists.
3. **No hard deletes.** `DELETE` sets `status = 'inactive'`. The UI can reactivate (it sends a PUT with `status: active`).
4. **Generic helpers** `create`, `update`, `deactivate`, `row`, `rows` build the SQL, so each route is one line. Values always go through `%(name)s` placeholders. Only table and column names are formatted into the string, and those are hard-coded in this file, never from user input.
5. **Validation** uses Pydantic models (`LocationIn`, `DeviceIn`, `SensorIn`): names must be non-empty, latitude is -90..90, longitude is -180..180. A blank `serial_no` becomes `NULL`, because the column is `UNIQUE` and `""` would collide with every other blank.
6. A duplicate (like the same serial number) returns `409 Already exists`.

### 5.4 `chatbot/` — the AI assistant
Files: [model.py](backend/src/chatbot/model.py) (agent), [tools.py](backend/src/chatbot/tools.py) (what the AI can do), [router.py](backend/src/chatbot/router.py) (HTTP), [config.py](backend/src/chatbot/config.py).

**Stack:** LangChain `create_agent` + OpenRouter (`ChatOpenRouter`; model, provider pin and reasoning set in `model.py`) + LangGraph Postgres checkpointer.

**Endpoints** (both need the `chatbot` permission, body `{"message": "...", "chat_id": "..."}`; message 1 to 4000 chars, `chat_id` optional, up to 64 letters, digits, `_` or `-`):

| Route | Returns |
|-------|---------|
| `POST /chat` | Waits for the whole answer, returns `{"reply": "..."}` |
| `POST /chat/stream` | Streams plain text as the model writes it. **The website uses this one** |

**Chat memory:**
- **One conversation per page load.** The sidebar makes a random `chat_id` when the page loads and sends it with every message. The `thread_id` is `"<org>/<username>/<chat_id>"`, so a refresh or a new tab starts an empty chat. The user prefix means a `chat_id` can never reach another user's history. A request with no `chat_id` uses the older single thread `"<org>/<username>"`.
- **Everything is saved.** The Postgres checkpointer ([`PostgresSaver`](backend/src/chatbot/model.py)) stores every message of every chat, and history survives restarts. `checkpointer.setup()` creates its own tables on first run. Old chats are never deleted, and the UI cannot reopen them.
- **The model sees only the last 3 turns.** The `last_turns` middleware in `model.py` trims each request to start at the 3rd-most-recent user message (`MAX_TURNS = 3`). A turn is a user message plus everything after it: tool calls, tool results, reply. Cutting only at user messages keeps a tool call with its result, which the API requires. Only the request is trimmed; the saved history stays whole.
- **Example:** in one page load, by message 5 the model no longer sees messages 1 and 2. After a refresh, message 6 starts a fresh chat.

**Tracing:** with `MLFLOW_TRACKING_URI` set, [main.py](backend/src/main.py) turns on `mlflow.langchain.autolog()`. Every chat run becomes a trace in the MLflow experiment `chatbot` (UI: http://localhost:5001, Experiments → chatbot → Traces). Each trace has spans for the agent, each model call and each tool call. The `ChatOpenRouter` span's inputs show exactly what the model was sent, after trimming. If the URI is set but MLflow is down, app startup hangs while MLflow retries.

**Streaming detail:** the raw stream also contains tool results (raw JSON). `chat_stream` filters to `AIMessage` text only, so users never see tool output.

**Lazy loading:** `_agent()` imports `model.py` only on the first request. So the app can boot (and tests can run) without `OPENROUTER_API_KEY` or a database.

**The three tools** the AI can call:

| Tool | What it does | Safety |
|------|-------------|--------|
| `get_database_schema` | Lists tables and columns of the app DB | Read-only, from `information_schema` |
| `get_my_profile` | Returns the current user's name, display name, email, roles | Takes **no arguments**, so the model cannot ask about anyone else. Only whitelisted fields are returned (the Casdoor user object also holds password hash and secrets) |
| `search_inventory(query)` | Searches the company's active locations, devices, sensors by name, address, serial, type, or unit. An empty query lists everything. Returns a tree | Scoped to the caller's company. Returns only the fields the model needs (no ids or timestamps). Inactive rows are excluded |

**Key security idea:** `ChatContext(owner, name)` is built by the server from the verified token and passed to tools through `ToolRuntime`. The model never supplies who the user is. This is why one user cannot trick the AI into reading another company's data.

`search_inventory` loads the company's rows and filters in Python (`_tree`). Fine for small inventories. If a company has thousands of devices, move the filtering into SQL.

### 5.5 `db.py` — database pool
`get_pool()` returns one shared `psycopg_pool.ConnectionPool` (1 to 10 connections), created on first use and cached. It uses `dict_row`, so rows come back as dicts. Inventory and chatbot tools both use it. (The chat checkpointer in `model.py` makes its own pool, because `PostgresSaver` needs `autocommit=True`.)

### 5.6 Config (`.env`)
Settings classes use `pydantic-settings` and read `backend/.env`. Missing required values stop the backend at start.

| Variable | Needed for |
|----------|-----------|
| `CASDOOR_ENDPOINT`, `CASDOOR_CLIENT_ID`, `CASDOOR_CLIENT_SECRET`, `CASDOOR_ORG`, `CASDOOR_APP`, `REDIRECT_URI` | Login (all required except `REDIRECT_URI`) |
| `SMTP_HOST/PORT/USER/PASS/FROM` | Invite emails |
| `DATABASE_URL` | Inventory + chatbot. **Required** |
| `OPENROUTER_API_KEY` | Chatbot and evals (get one at https://openrouter.ai/keys) |
| `OPENROUTER_MODEL`, `OPENROUTER_PROVIDER` | Chatbot model and the providers it is pinned to (comma-separated, no fallbacks; empty = OpenRouter routes). Defaults: `z-ai/glm-5.3-flash`, `open-inference/fp4,wafer/us` |
| `VDS_DATA_PATH`, `VDS_OUT_DIR` | VDS chat (`/vds`): the one CSV every hypothesis chat forecasts from, and where approved configs are saved (one folder per chat). Defaults: `backend/vds/data-profiling-test/data.csv` (not committed; copy it in or point this elsewhere, or every message returns 503), `data/vds/hypotheses/` |
| `MLFLOW_TRACKING_URI` | Optional for the chatbot: traces every chatbot run to the MLflow experiment `chatbot` (dev: `http://localhost:5001`). Unset = no tracing. **Required for VDS training**: the API and the Celery worker must point at the same server, or the page can't see the worker's runs |
| `CELERY_BROKER_URL` | VDS training queue. Default `redis://localhost:6379/0`. Read by the API and the worker |

---

## 6. Database

Migrations: [001_init.sql](backend/migrations/001_init.sql), [002_company_casdoor_org.sql](backend/migrations/002_company_casdoor_org.sql), [003_company_description.sql](backend/migrations/003_company_description.sql) [004_star_schema.sql](backend/migrations/004_star_schema.sql) (read-only `analytics` star-schema views plus the `analytics_reader` role; set its password with `ALTER ROLE`). [005_vds_chat.sql](backend/migrations/005_vds_chat.sql) adds `vds_chat`, the saved VDS hypothesis chats. [006_vds_chat_runs.sql](backend/migrations/006_vds_chat_runs.sql) adds `vds_chat.runs`, the training jobs queued from each chat. Written from the project ERD (`Angstrom_IoT_Logical_ERD.drawio`).

**Tables the code uses today:** `company`, `location`, `device`, `sensor`.
`company.casdoor_org` (added in 002) links a company to a Casdoor organization. This is the bridge between login and data.

**Tables that exist but no code uses yet:** `user`, `role`, `permission`, `role_permission`, `document`, `dashboard`, `sensor_reading`, `model`, `vds`, `vbi`, `conversation`, `message`, `chat_session`. Users and roles live in Casdoor, not these tables. Chat history lives in the LangGraph checkpoint tables, not `conversation` / `message`. Treat these as the future plan.

Conventions: integer identity primary keys, `status` text column (`'active'` / `'inactive'`) for soft delete, `TIMESTAMPTZ` for times. `"user"` must always be double-quoted (reserved word in Postgres).

---

## 7. Frontend in detail

Stack: React 19, TypeScript, Vite, Tailwind CSS 4, react-router, Radix/shadcn components, sonner (toasts), recharts, react-markdown.

### 7.1 Talking to the backend
[vite.config.ts](frontend/vite.config.ts) proxies `/auth`, `/admin`, `/chat`, `/inventory` to `http://localhost:8080`. The browser thinks everything is the same origin, so the `httponly` session cookie works with **no CORS setup**. If you add a new top-level backend route prefix, add it to the proxy too, or it will 404 in dev.

### 7.2 App shell: [App.tsx](frontend/src/App.tsx)
- On load calls `GET /auth/me`. Success means logged in.
- It copies the result into a shared `currentUser` object ([data.tsx](frontend/src/components/watermelon/tallie-dashboard/data.tsx)) that other components read. This is a shortcut (marked `ponytail:`). Replace it with a React context if you need more.
- Routes:

| URL | Page |
|-----|------|
| `/` | Landing page (logged-in users are redirected to `/dashboard`) |
| `/dashboard/*` | Dashboard shell (needs login, else back to `/`) |
| `/account` | Redirects to `/dashboard/account` |
| `/members` | Old plain admin page ([Admin.tsx](frontend/src/Admin.tsx)), superseded by Users & Access |

### 7.3 Dashboard shell
[DashboardPage.tsx](frontend/src/pages/DashboardPage.tsx) picks the content by the part of the URL after `/dashboard` (a small custom navigation context in `navigation.tsx`, using `DashboardLink`):

| URL | Content |
|-----|---------|
| `/dashboard` | Mock "Three-Way Match Audit" (template data, not real) |
| `/dashboard/sensors` | [SensorsPage](frontend/src/pages/SensorsPage.tsx) |
| `/dashboard/users` | [UsersPage](frontend/src/pages/UsersPage.tsx), only if `permissions` includes `users` |
| `/dashboard/account` | [AccountPage](frontend/src/pages/AccountPage.tsx) |
| `/dashboard/recharts-test` | Demo pie chart |
| controls, reports, team, settings... | Blank placeholders (menu items with no page yet) |

[dashboard-layout.tsx](frontend/src/components/watermelon/tallie-dashboard/dashboard-layout.tsx) wraps every page with the sidebar, top bar, and the chat sidebar. The chat button only appears if `permissions` includes `chatbot`. Sidebar menu items: edit `navigationGroups` in `data.tsx` (an item with `permission: "users"` shows only for users with it).

### 7.4 Sensors page
[SensorsPage.tsx](frontend/src/pages/SensorsPage.tsx) is a **drill-down**: Locations → click a name → its Devices → click → its Sensors. A breadcrumb tracks the path in `trail`.
- A `LEVELS` array describes each level (title, fields, API URLs). One generic table and one generic add/edit dialog serve all three levels. To add a field, add one entry to `fields`.
- "Deactivate" calls `DELETE` (soft delete). "Show inactive" reveals them, and "Reactivate" restores.
- Forms send blank fields as `null` and number fields as numbers. The `stale` flag in the fetch effect stops a slow old response from overwriting a newer one.
- Server errors show up in the alert and toasts (for example "No company for this org").

### 7.5 Users & Access page
[UsersPage.tsx](frontend/src/pages/UsersPage.tsx):
- Table of members (resizable columns via `data-table-6`) with a role dropdown, one checkbox per feature, and Suspend/Reactivate/Delete.
- Suspend and Delete open a confirm dialog where you must **type the username** to continue.
- `canEdit` from the API decides whether controls are enabled. Users with only the `users` feature see everything read-only. Admins' feature boxes are locked on. The `chatbot` box is locked on for operators (the role implies it). `users` is display-only (it cannot be granted here).
- Only **one request at a time** (`busy` flag). Each PUT replaces the whole feature list, so overlapping clicks would overwrite each other.

### 7.6 Chat sidebar
[chat-sidebar.tsx](frontend/src/components/watermelon/tallie-dashboard/components/tallie/chat-sidebar.tsx) uses the `Chat` UI kit in `components/ui/`. Sending does `fetch('/chat/stream')` and reads the response body chunk by chunk, updating the assistant bubble as text arrives. A typing indicator shows until the first chunk. On 401 it says "Please log in again." Replies render as markdown. Each page load gets its own `chat_id` (`crypto.randomUUID()`), so the sidebar and the server agree: a refresh is a new, empty chat.

### 7.7 Other
- [AccountPage](frontend/src/pages/AccountPage.tsx) and [ResetPassword](frontend/src/ResetPassword.tsx): profile info plus the change-password form (`POST /auth/password`).
- [HeroPage](frontend/src/pages/HeroPage.tsx): landing page with framer-motion animations.
- Errors: FastAPI returns `detail` as a **string** for normal errors but a **list** for 422 validation errors. The pages only display it when it is a string, so check this pattern when you add forms.

---

## 8. Tests

Run from `backend/`: `pytest`

| File | Covers | Needs a real DB? |
|------|--------|-----------------|
| `test_admin.py` | Permission deps, role/feature diffing, all `/admin` routes, invite email | No (fake Casdoor) |
| `test_chat.py` | Chat endpoints, per-user and per-`chat_id` threads, stream filtering, permissions, profile tool | No (fake agent) |
| `test_build_agent.py` | System prompt, OpenRouter model settings (reasoning, provider pin), last-3-turns trimming | No (fake model) |
| `test_me.py`, `test_password.py` | `/auth/me`, change password | No |
| `test_inventory.py` | Full CRUD, cross-company isolation, validation | **Yes** |
| `test_search_inventory.py` | The `search_inventory` tool | **Yes** |
| `test_harness.py` | Checks test env vars win over `.env` | No |

Pattern to copy: tests override the login with `app.dependency_overrides[current_user] = lambda: {...}` so they never call Casdoor. [conftest.py](backend/tests/conftest.py) sets fake Casdoor env vars. The DB tests insert test companies (orgs `t-inv-a`, `t-inv-b`, ...) and delete them afterwards, so they need the schema applied to the DB in `DATABASE_URL`.

The frontend has no tests. `npm run lint` (oxlint) and `npm run build` (type-check + build) are the checks.

---

## 9. Setup gotchas not obvious from SETUP.md

[docs/SETUP.md](docs/SETUP.md) covers Casdoor login. For inventory and chatbot you also need:

1. **Create the app database.** Docker creates `default_database`. Casdoor uses it. `.env.example` points the app at a database named `armstrong`. Create it (for example `docker compose exec database createdb -U admin armstrong`) or change `DATABASE_URL`.
2. **Run the migrations by hand, in order.** There is no migration tool:
   `psql "$DATABASE_URL" -f backend/migrations/001_init.sql` then `002_company_casdoor_org.sql`, `003_company_description.sql`, `004_star_schema.sql`, `005_vds_chat.sql` and `006_vds_chat_runs.sql`.
3. **Insert a company row for your Casdoor org**, otherwise the Sensors page returns 403 "No company for this org":
   `INSERT INTO company (company_name, casdoor_org) VALUES ('My Co', '<your Casdoor org name>');`
4. **Set `OPENROUTER_API_KEY`** in `backend/.env` for the chatbot.
5. **Make yourself an admin** in Casdoor (user's `isAdmin` flag) to see Sensors and manage users.
6. The `.env` and `conf/app.conf` files are git-ignored. Never commit them. The dev Postgres password in `docker-compose.yml` is for local use only.

---

## 10. Common tasks (where to touch the code)

| I want to... | Do this |
|--------------|---------|
| Add a feature flag (new permission) | Add to `FEATURES` in `admin/deps.py`. Add a dependency and use it on routes. Add to `permissions()` if the UI needs it |
| Add a backend route | New router file (or add to one), `include_router` in `main.py`, add the prefix to `vite.config.ts` proxy |
| Protect a route | `Depends(org_admin)`, `Depends(operator)`, `Depends(chatbot)`, or `Depends(require_feature("x"))` |
| Add a field to location / device / sensor | Add a column in a new migration file, add it to the Pydantic model in `inventory/router.py`, add an entry to `fields` in `SensorsPage.tsx` |
| Give the chatbot a new ability | Write a `@tool` function in `chatbot/tools.py`, add it to the list in `chatbot/model.py`. Scope by `runtime.context`, never by model input |
| Add a dashboard page | Add a component in `pages/`, a branch in `DashboardRoute` (`DashboardPage.tsx`), a menu entry in `navigationGroups` |
| Add a DB table | New numbered file in `backend/migrations/` (do not edit old ones) |

---

## 11. Known limits and shortcuts

- Sessions are in-memory (lost on restart, one worker only).
- Role/feature changes need a re-login to take effect (roles ride in the JWT).
- A suspended user's existing token works until it expires.
- Org display names are cached forever per backend process (`lru_cache`). Restart after renaming an org in Casdoor.
- No sensor reading ingestion, charts, or alerts yet. The main dashboard is template mock data.
- Old chats are saved server-side but cannot be reopened in the UI, and nothing ever deletes them.
- Migrations are manual. There is no seed data script.
- Chatbot inventory search filters in Python, not SQL.
- Look for `ponytail:` comments in the code. They mark deliberate shortcuts and say how to upgrade them.
