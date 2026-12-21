# Agentic-Environmental-Monitoring-Intelligence-System: Usage, testing, troubleshooting and recovery

## Verify features
Log in and confirm dashboard access, then log out. With an approved administrator account, create a test location, device and sensor; verify role/company boundaries with a separate test user. For chat, configure the provider key and ask a question about synthetic inventory. Do not send confidential recordings or company data to a model provider.

From backend:
```powershell
.\.venv\Scripts\python.exe -m pytest
```
From frontend:
```powershell
npm run build
```
Check backend/README.md for detailed testing and API configuration. Optional evals: start MLflow with docker compose up -d mlflow at root; install requirements-eval.txt in backend's venv, set EVAL_OWNER and EVAL_USER to real test identities and run python -m evals.run_eval --variant baseline --limit 2. Inspect http://localhost:5001.

| Failure | Check |
|---|---|
| Redirect mismatch | Casdoor app redirect, organization, backend .env |
| Docker port clash | docker compose ps and logs; ports 5432, 8000 |
| 401/403 | Session, Casdoor user and company-scoped role |
| 500 on inventory | DATABASE_URL, database migrations and backend traceback |
| Chat fails | Provider key, quotas and backend logs |

Stop frontend/backend with Ctrl+C and docker compose down. Preserve conf/app.conf, backend/.env securely, DB logical exports and actual Docker data; avoid down -v. Restore to a separate database and verify before switching. For hosted deployment, arrange HTTPS, managed secrets, persistent database/backups, secured Casdoor redirects, access control and provider cost controls; no production recipe was verified.

---
Source reviewed: `fbf269bb6aa8` on `main`. Instructions checked against tracked files; installations, live services and tests were not executed for this documentation change.
