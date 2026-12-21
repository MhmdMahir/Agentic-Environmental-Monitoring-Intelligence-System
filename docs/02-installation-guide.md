# Agentic-Environmental-Monitoring-Intelligence-System: Windows installation and configuration

## Get the repository

Open PowerShell in a parent folder of your choice. If the repository is private, use an authorized GitHub sign-in. For an existing clone, open that folder instead.

```powershell
git clone https://github.com/MhmdMahir/Agentic-Environmental-Monitoring-Intelligence-System.git
cd Agentic-Environmental-Monitoring-Intelligence-System
git switch main
```

Install Git, [Docker Desktop](https://www.docker.com/products/docker-desktop/), [Python](https://www.python.org/downloads/) 3.11+ (existing setup recommendation) and [Node.js](https://nodejs.org/) 22.12+. Pinned backend requirements include FastAPI 0.143.0, Uvicorn 0.54.0, psycopg 3.3.6, LangChain 1.4.5 and LangGraph 1.2.15; frontend lock pins React 19.3.0 and Vite 8.3.4. Docker uses PostgreSQL 17 and Casdoor latest (not a fixed image version).

From root in PowerShell:
```powershell
docker --version
docker compose version
py -3.11 --version
node -v
if (-not (Test-Path conf/app.conf)) { Copy-Item conf/app.conf.example conf/app.conf }
docker compose up -d
docker compose ps
if (-not (Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
```
Follow [Casdoor one-time organization, app and user configuration](SETUP.md) at http://localhost:8000, change the initial password, and set the redirect exactly http://localhost:5173/auth/callback. Fill CASDOOR_ENDPOINT, CASDOOR_CLIENT_ID, CASDOOR_CLIENT_SECRET, CASDOOR_ORG, CASDOOR_APP, REDIRECT_URI and DATABASE_URL in backend/.env. Set GOOGLE_API_KEY only if testing chat; SMTP_* only for mail features. Use the actual local database/config values; do not copy credentials into a public document.

## Initialize the application database (new development database only)

Casdoor's identity database is not the application database. The backend README specifies an app database named armstrong with the supplied local PostgreSQL role admin. From the repository root, first confirm that the database does not already exist:

```powershell
docker compose exec database psql -U admin -d postgres -l
```

If armstrong is absent, create it and apply both migrations in order. Do not repeat this on a populated/shared database. These commands use the PostgreSQL client inside the container:

```powershell
docker compose exec database createdb -U admin armstrong
docker compose cp backend/migrations/001_init.sql database:/tmp/001_init.sql
docker compose cp backend/migrations/002_company_casdoor_org.sql database:/tmp/002_company_casdoor_org.sql
docker compose exec database psql -v ON_ERROR_STOP=1 -U admin -d armstrong -f /tmp/001_init.sql
docker compose exec database psql -v ON_ERROR_STOP=1 -U admin -d armstrong -f /tmp/002_company_casdoor_org.sql
docker compose exec database psql -U admin -d armstrong -c "\\dt"
```

Expect application tables. Confirm DATABASE_URL in backend/.env targets the armstrong database using the approved local credentials. If using an existing database, coordinate migration status with its owner; this project does not track migrations automatically. See [backend start guide](../backend/README.md#start). Do not paste DATABASE_URL into issues or logs.

Terminal A:
```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.main
```
Terminal B, starting from repo root:
```powershell
cd frontend
npm ci
npm run dev
```
Expect Uvicorn on 8080 and Vite on 5173. Open http://localhost:5173 and sign in via Casdoor using a provisioned user. If dependencies no longer support Python 3.11, check package metadata and ask maintainers for their tested interpreter before changing pins. The setup does not establish a live MQTT ingestion pipeline.

---
Source reviewed: `fbf269bb6aa8` on `main`. Instructions checked against tracked files; installations, live services and tests were not executed for this documentation change.
