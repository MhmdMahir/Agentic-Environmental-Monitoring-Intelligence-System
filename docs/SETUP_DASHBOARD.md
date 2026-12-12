# Run the monitoring dashboard from an existing checkout

Use **Windows Command Prompt (cmd.exe)** for the commands below. Start Docker Desktop first. You need Git, Docker Compose v2, Python 3.12 and Node.js 24 with npm. The example folder is `%USERPROFILE%\armstrong-environment-monitor`. Replace it if your clone lives elsewhere. For project internals and API requests, see [Dashboard guide documentation](Dashboard%20guide%20documentation.md).

## 1. Pull the dashboard branch

```cmd
cd /d "%USERPROFILE%\armstrong-environment-monitor"
git status --short --branch
git remote get-url origin
```

Check that origin points to `MhmdMahir/armstrong-environment-monitor`. If you have edits, save them in a commit on your current branch or stash them before switching. Keep your local `backend\.env` and `conf\app.conf` private.

```cmd
git fetch origin mahir-dashboard-generalized:refs/remotes/origin/mahir-dashboard-generalized
git switch mahir-dashboard-generalized
git pull --ff-only origin mahir-dashboard-generalized
git log -1 --oneline
docker compose version
py -3.12 --version
node --version
npm --version
```

For a single-branch clone where the switch fails, run `git remote set-branches --add origin mahir-dashboard-generalized`, then `git fetch origin` and repeat the switch and pull. A refused fast-forward means your local commits have diverged. Review them with `git log --oneline --left-right HEAD...origin/mahir-dashboard-generalized` before merging. Keep your work.

## 2. Start PostgreSQL and Casdoor

From the repository root, create missing local files and start only the two required services.

```cmd
if not exist conf\app.conf copy conf\app.conf.example conf\app.conf
if not exist backend\.env copy backend\.env.example backend\.env
docker compose up -d database
docker compose exec database pg_isready -U admin -d default_database
```

Wait for `accepting connections`, then run

```cmd
docker compose up -d casdoor
docker compose ps
docker compose exec database psql -U admin -d postgres -c "\l"
```

PostgreSQL listens on port 5432. The Compose login defaults are for local development only. Keep this stack on a trusted machine. Casdoor uses its own storage. Leave `default_database` and the `db-data` folder in place.

## 3. Choose the application database

**Returning to this branch with a configured database** — skip creation, schema loading and seeding. Confirm `DATABASE_URL` and the company mapping in step 5, then continue with step 6.

**Coming from the previous OpenAQ branch** — keep your old database. That version added provider and organization columns outside the supplied schema. This walkthrough creates a separate `armstrong_dashboard` database and reimports the included measurements. It leaves previous inventory, user data and history in the old database. If you need those records, back up the old database and plan a separate transfer of the matching columns and IDs before switching environments. The CSV covers only its own observations.

For example, if the old database is `armstrong`, back it up outside Git. Choose a new filename if the target already exists.

```cmd
docker compose exec -T database pg_dump -U admin -Fc armstrong > "%USERPROFILE%\armstrong-before-dashboard.dump"
```

**First setup** — if `armstrong_dashboard` is absent from the list, run the following commands. Stop on errors. If that name is already taken by another project, choose a fresh name and use it consistently below.

```cmd
docker compose exec database createdb -U admin armstrong_dashboard
docker compose exec -T database psql -X -v ON_ERROR_STOP=1 -U admin -d armstrong_dashboard < backend\migrations\001_init.sql
docker compose exec database psql -U admin -d armstrong_dashboard -c "\dt"
```

Expect `COMMIT` and 17 tables. Apply **only `001_init.sql`**, once, to an empty database. The files in `backend/legacy` document the previous branch. Do not apply them or restore an old schema dump into this database. PowerShell users can run the redirection command inside `cmd.exe`.

Create one company for a new local deployment. Change the example name if needed. For an existing schema, run only the second command to find the right ID.

```cmd
docker compose exec database psql -U admin -d armstrong_dashboard -c "INSERT INTO company (company_name) VALUES ('Armstrong Demo') RETURNING company_id;"
docker compose exec database psql -U admin -d armstrong_dashboard -c "SELECT company_id, company_name FROM company ORDER BY company_id;"
```

Record the number returned for your company. Company names can repeat.

## 4. Set up the login

Open [Casdoor](http://localhost:8000). If your team already configured the application, verify the callback URL and your user’s organization and admin access. Keep existing credentials.

For a new local instance, complete the first-run prompt to set the built-in administrator password. Use that account to configure Casdoor.

1. In **Organizations**, add an organization with the name `armstrong-environment-monitor` and save it. The name is the internal identifier. The display name can differ.
2. In **Applications**, add an application named `armstrong-environment-monitor`, select that organization and save. Add the exact redirect URL `http://localhost:5173/auth/callback`. Enable password sign-in if necessary.
3. Copy its client ID and client secret into the local environment file in step 5. Keep them out of version control and screenshots.
4. Under **Users**, create a user in that organization, set a password and enable **Is admin** for this local dashboard administrator. Sign out of the built-in account before testing. Use an approved organization admin account in shared environments.

## 5. Connect login, database and importer

Open `notepad backend\.env` from the root. Merge these settings with any existing ones. Use one entry per key. Replace the two client placeholders, the database password if changed, and **both** example IDs `1` with the ID from step 3. The JSON key must match the exact Casdoor organization name.

```dotenv
CASDOOR_ENDPOINT=http://localhost:8000
CASDOOR_CLIENT_ID=replace_with_client_id
CASDOOR_CLIENT_SECRET=replace_with_client_secret
CASDOOR_ORG=armstrong-environment-monitor
CASDOOR_APP=armstrong-environment-monitor
REDIRECT_URI=http://localhost:5173/auth/callback
DATABASE_URL=postgresql://admin:123123@localhost:5432/armstrong_dashboard
COMPANY_BY_ORG={"armstrong-environment-monitor":1}
OPENAQ_IMPORT_COMPANY_ID=1
```

Save as `.env`, without a `.txt` extension. The importer writes to the numeric company ID. The dashboard uses the signed-in organization to find its authorized company. A mismatch can produce an empty dashboard even after a successful import. The included CSV works without OpenAQ, Gemini or email credentials.

## 6. Install dependencies and load measurements

Run from the root. If you already have a working Python 3.12 environment in `backend\.venv`, skip its creation.

```cmd
cd backend
if not exist .venv\Scripts\python.exe py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python dataset\script\import_to_postgres.py
```

Skip the importer if you already have your own readings. With the bundled CSV and a clean company, expect **5 locations, 25 sensors and 29,157 new readings**. Repeating the same import should insert zero. If the importer reports a conflicting observation, investigate the existing record before changing it. Starting Vite or refreshing the dashboard never imports data.

## 7. Run both servers

**Terminal A** stays in the activated `backend` folder. Run

```cmd
python -m uvicorn src.main:app --host 127.0.0.1 --port 8001 --reload
```

Wait for `Application startup complete`. Check [FastAPI docs](http://localhost:8001/docs). Vite expects port **8001**. The older `python -m src.main` shortcut uses 8080.

**Terminal B** is a new Command Prompt. Run

```cmd
cd /d "%USERPROFILE%\armstrong-environment-monitor\frontend"
npm ci
npm run dev -- --port 5173 --strictPort
```

Keep both terminals open. Visit [the frontend](http://localhost:5173), sign in and open [Dashboard](http://localhost:5173/dashboard). Use `localhost` consistently in the browser. The backend bind address `127.0.0.1` is fine.

## 8. Confirm the result

1. In the same browser, open [your session](http://localhost:5173/auth/me). Expect `isAdmin` to be true. The `org` field can show a display name.
2. Check [the company summary](http://localhost:5173/monitoring/summary). A fresh CSV import gives five devices and the totals above.
3. Select a location and sensor. Press **Replay**, then **Pause** and **Resume**. The last observation and statistics should follow the timeline. Choose **Compare with** for a second sensor. A single timestamp disables replay.
4. Choose **Custom** for UTC limits. If your sensors recorded at different times, try a wider range. The relative presets end at the newest selected reading, even for older datasets.

## When something goes wrong

| Symptom | Action |
|---|---|
| Docker cannot connect or a port is busy | Start Docker Desktop. Check ports 5432, 8000, 8001 and 5173. Use `docker compose logs --tail 50 database casdoor` from the root. |
| `401` on `/auth/me` | Expected before sign-in. Backend restarts clear in-memory sessions. Sign in again. |
| `400` at the callback | Read the response body. For `Invalid state`, close old login tabs and start again at `localhost:5173` within five minutes. For a token error, verify client credentials and both callback URLs. Never reuse a callback link. |
| `403` on monitoring | Check the user’s admin flag, exact organization name, JSON mapping and company row. Restart FastAPI after editing `.env`. |
| Database connection fails | Check `DATABASE_URL`, the actual password of your existing volume, and port 5432. Compose defaults apply at first initialization. |
| No readings or old dates | Compare the two company IDs. Check the selected sensor and range. The included CSV is historical. Use **Refresh** after ingesting new rows. |
| `413` or `422` | Request fewer readings, use a smaller time window or correct invalid query inputs. See the API guide. |

## Later starts and shutdown

From the root, run `docker compose up -d database casdoor`. In Terminal A run `cd backend`, activate the virtual environment and repeat the Uvicorn command. In Terminal B enter `frontend` and repeat the Vite command. Reinstall dependencies after relevant dependency changes. Skip database creation and import on normal restarts.

Press **Ctrl+C** in each server terminal. From the project root, `docker compose stop casdoor database` stops the local services while preserving data.
