# Setup Guide (from zero)

This gets the app running on your own computer. Follow the steps in order and do not skip any.
Expected time: 30 to 45 minutes the first time.

## What you are starting

| Part | What it does | Address |
|------|--------------|---------|
| Postgres | Database (also used by Casdoor) | localhost:5432 |
| Casdoor | The login system. Users and passwords live here | http://localhost:8000 |
| Backend | Python (FastAPI). Talks to Casdoor, checks who is logged in | http://localhost:8080 |
| Frontend | The website (React) | http://localhost:5173 |

Login flow: you click Log in, the browser goes to Casdoor, you sign in, Casdoor sends you back to the backend,
the backend remembers you and sends you to `/dashboard`.

## 0. Install these first

Check each one by running the command. If it prints a version, you have it.

| Tool | Check | Install |
|------|-------|---------|
| Git | `git --version` | https://git-scm.com |
| Docker Desktop | `docker --version` | https://www.docker.com/products/docker-desktop (open it once and wait until it says "running") |
| Python 3.11+ | `python3 --version` | https://www.python.org/downloads |
| Node.js 20+ | `node --version` | https://nodejs.org |

## 1. Get the code

```
git clone <repo-url>
cd armstrong-environment-monitor
git checkout <branch-name>   # ask your lead which branch
```

## 2. Start Casdoor and the database

1. Create the Casdoor config file from the template:
   ```
   cp conf/app.conf.example conf/app.conf
   ```
   (Without this file Casdoor will not start.)
2. Start everything:
   ```
   docker compose up -d
   ```
3. Wait about 30 seconds, then check both containers are running:
   ```
   docker compose ps
   ```
   You should see `casdoor` and the database with status `running` / `Up`.
4. Open http://localhost:8000. You should see the Casdoor login page.

If the page does not load: run `docker compose logs casdoor` and read the last lines.
Most common cause: Docker Desktop is not running, or port 8000 / 5432 is already used by another program.

## 3. Set up Casdoor (one time, in the browser)

Skip this whole step if a teammate gave you the `.env` values for a shared Casdoor. Then go to step 4.

1. Go to http://localhost:8000 and log in. Default account: username `admin`, password `123`.
   Change the password afterwards (top right, your name, My Account).
2. **Create an organization.** Left menu: Organizations, then Add.
   - Name: `armstrong-environment-monitor`
   - Display name: anything
   - Click Save & Exit.
3. **Create an application.** Left menu: Applications, then Add.
   - Name: `armstrong-environment-monitor`
   - Organization: pick `armstrong-environment-monitor`
   - Click Save & Exit, then click the application name to open it again.
4. In the application page, find **Redirect URLs**. Click Add and enter exactly:
   ```
   http://localhost:5173/auth/callback
   ```
   Wrong or missing redirect URL gives an error on the Casdoor page when you log in.
5. In the same page, copy **Client ID** and **Client secret**. You need them in step 4.
6. Click Save & Exit.
7. **Create a test user** so you can log in. Left menu: Users, then Add.
   - Organization: `armstrong-environment-monitor`
   - Name: e.g. `testuser`, Display name: anything
   - Save, then open the user and use "Set password".
8. **(Optional) Add "Sign in with Google".** Skip this if password login is enough.
   Ask the project lead for the Google **Client ID** and **Client secret** (do not post them in group chats or commit them).
   - Left menu: Providers, then Add.
   - Category: `OAuth`. Type: `Google`. Name: `google` (or anything).
   - Paste the Client ID and Client secret. Save & Exit.
   - Left menu: Applications, open `armstrong-environment-monitor`.
   - Find **Providers**, click Add, pick the `google` provider you just made. Save & Exit.
   - Open http://localhost:5173, click Log in. A Google button should appear on the Casdoor page.

   If Google shows "redirect_uri_mismatch": the Casdoor callback URL (shown on the provider page in Casdoor)
   must be listed under "Authorized redirect URIs" for that Google client in Google Cloud Console.
   Because every teammate uses `localhost:8000`, the lead adds it once and it works for everyone.

## 4. Configure the backend

```
cp backend/.env.example backend/.env
```

Open `backend/.env` and fill it in:

```
CASDOOR_ENDPOINT=http://localhost:8000
CASDOOR_CLIENT_ID=<paste Client ID>
CASDOOR_CLIENT_SECRET=<paste Client secret>
CASDOOR_ORG=armstrong-environment-monitor
CASDOOR_APP=armstrong-environment-monitor
REDIRECT_URI=http://localhost:5173/auth/callback
```

- `CASDOOR_ORG` and `CASDOOR_APP` must be exactly the names from step 3.
- Never commit `.env` or paste the secret in chat groups.

## 5. Run the backend

```
cd backend
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m src.main
```

You should see `Uvicorn running on http://127.0.0.1:8080` and `Application startup complete`.
Leave this terminal open. Open a new terminal for the next step.

## 6. Run the frontend

```
cd frontend
npm install
npm run dev
```

You should see `Local: http://localhost:5173/`. Leave this terminal open too.

## 7. Try it

1. Open http://localhost:5173. You see the home page with a Log in link.
2. Click Log in, sign in with the test user from step 3.
3. You land on http://localhost:5173/dashboard and see "Hello <name>".
4. Click Log out. You are back on the home page.

## Pages

| URL | Who can see it |
|-----|----------------|
| `/` | Everyone. Logged-in users are sent to `/dashboard` |
| `/dashboard` | Logged-in users only. Others are sent to `/` |

## Troubleshooting

| Problem | Cause and fix |
|---------|---------------|
| Casdoor page shows "redirect URI not allowed" or similar | Redirect URL in step 3.4 is missing or has a typo. It must be exactly `http://localhost:5173/auth/callback` |
| After login you are sent back to the home page | Backend not running, or `.env` values wrong. Read the backend terminal for errors |
| `ValidationError ... field required` when starting backend | `backend/.env` is missing or a value is empty. Redo step 4 |
| `docker compose up` fails: port already allocated | Another program uses port 8000, 5432 or 8080. Stop it or restart your computer |
| Casdoor container keeps restarting | `conf/app.conf` is missing. Run `cp conf/app.conf.example conf/app.conf`, then `docker compose restart casdoor` |
| Frontend page is blank | Open the browser console (F12). Make sure `npm run dev` is still running |
| Logged out after restarting the backend | Normal. Login sessions are stored in backend memory. Log in again |
| You see two `/auth/me` requests in the backend log | Normal in dev (React StrictMode). Not a bug |

## Stop everything

- Backend and frontend: press Ctrl+C in their terminals.
- Casdoor and database: `docker compose down` (data is kept in `db-data/`).
