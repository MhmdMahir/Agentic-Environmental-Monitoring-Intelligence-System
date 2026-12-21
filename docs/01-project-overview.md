# Agentic-Environmental-Monitoring-Intelligence-System: Project overview and architecture

Angstrom is a facility environmental monitoring project. The intended scope is company/location/device/sensor monitoring, corrosion readings, dashboards and assistant-driven analysis (VDS/VBI/RAG). The inspected checkout contains FastAPI authentication, company-scoped inventory, admin and chat routers, a React UI, PostgreSQL schema and evaluation harness. Do not assume the full IoT ingestion, RAG, VBI or live dashboard roadmap is implemented merely because the README describes it.

## Components
Browser React/Vite → FastAPI (8080) → PostgreSQL 17; Casdoor (8000) handles authentication; chat uses LangChain/LangGraph and the configured Google model. Optional MLflow records evaluation runs.

| Path | Purpose |
|---|---|
| backend/src/main.py | Registers auth, admin, chat, inventory routers |
| backend/src/auth/ | OAuth callback, identity and session |
| backend/src/admin/ | Account provisioning and permissions |
| backend/src/inventory/ | Locations, devices, sensors |
| backend/src/chatbot/ | Model, tools, streaming |
| backend/migrations/ | SQL schema and organization mapping |
| frontend/src/pages/ | Dashboard, account, sensors, users |
| backend/evals/ | Dataset, variants, scorers and evaluation driver |
| docker-compose.yml | Casdoor, PostgreSQL, MLflow |

## Data and API
Schema includes company, role, permission, user, location, device, sensor, sensor_reading, document, dashboard, model, vds, vbi, conversation, message and chat_session. The hierarchy is company → location → device → sensor → readings. Casdoor supplies identity. Use the generated OpenAPI interface at http://127.0.0.1:8080/docs to inspect request schemas; authenticated calls need the applicable session and permissions.

- GET /auth/login, /auth/callback, /auth/me, /auth/logout; POST /auth/password.
- GET/POST /inventory/locations; PUT/DELETE /inventory/locations/{loc_id}.
- GET/POST /inventory/locations/{loc_id}/devices; PUT/DELETE /inventory/devices/{dev_id}.
- GET/POST /inventory/devices/{dev_id}/sensors; PUT/DELETE /inventory/sensors/{sen_id}.
- GET/POST /admin/users; PUT /admin/users/{name}/features, /role, /suspended; DELETE /admin/users/{name}.
- POST /chat and /chat/stream. Inspect router schemas before constructing a request.

---
Source reviewed: `fbf269bb6aa8` on `main`. Instructions checked against tracked files; installations, live services and tests were not executed for this documentation change.
