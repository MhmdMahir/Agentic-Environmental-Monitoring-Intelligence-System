# Frontend

Web UI for the Armstrong Environment Monitor: login, dashboard, sensors, users/admin, and the AI chat (VDS / VBI).

## Contents

1. [Stack](#stack)
2. [Start](#start)
3. [How it talks to the backend](#how-it-talks-to-the-backend)
4. [Project layout](#project-layout)
5. [Adding UI](#adding-ui)
6. [Adding a page and a route](#adding-a-page-and-a-route)
7. [Mock data](#mock-data)
8. [Calling the backend](#calling-the-backend)
9. [It's shadcn: look there first](#its-shadcn-look-there-first)
10. [Things to watch](#things-to-watch)

## Stack

| Layer | What we use | Notes |
| --- | --- | --- |
| Foundation | **React 19** + **TypeScript** + **Vite** | Routing with `react-router` |
| Styling | **Tailwind CSS v4** | Via `@tailwindcss/vite`. No `tailwind.config`; theme lives in `src/index.css` |
| UI library | **shadcn/ui** (new-york style) on Radix | The underlying component system. Config: `components.json` |
| Extra components | **Watermelon UI** | Pre-built blocks and layouts (dashboards, data tables). Used on top of shadcn |
| Charts | **Recharts** | All graph rendering |
| Icons / motion | `lucide-react`, `framer-motion` | |
| Toasts / theme | `sonner`, `next-themes` | |
| Lint | `oxlint` | |

**Rule of thumb:** shadcn is the base. Watermelon blocks are built from shadcn + Tailwind, so they sit on the same tokens and look consistent. Never add a second UI library.

## Start

Needs Node 20+ and the backend running (the dev server proxies to it).

1. `cd frontend && npm install`
2. Start the backend from `backend/`: `python -m src.main` (FastAPI on `:8080`). Casdoor also has to be up: `docker compose up -d casdoor` from the repo root.
3. `npm run dev`, then open http://localhost:5173

| Command | What it does |
| --- | --- |
| `npm run dev` | Vite dev server with HMR on `:5173` |
| `npm run build` | Type-check (`tsc -b`) then production build into `dist/` |
| `npm run lint` | Oxlint |
| `npm run preview` | Serve the built `dist/` locally |

## How it talks to the backend

`vite.config.ts` proxies `/auth`, `/admin`, `/chat`, `/inventory` to `http://localhost:8080`. The frontend always calls same-origin paths (e.g. `api.get('/auth/me')`), so the backend's httponly auth cookie works without CORS. **Do not hardcode `http://localhost:8080` in the code.** If you add a new backend router, add its prefix to the proxy list or requests will 404 on the Vite server.

## Project layout

```
src/
  main.tsx, App.tsx      entry + routes (/, /dashboard/*, /members)
  index.css              Tailwind import + theme tokens (colors, radius, fonts)
  pages/                 one file per dashboard section (Sensors, Users, Account, ...)
  components/ui/         shadcn components (and shadcn-style chat components)
  components/watermelon/ Watermelon UI blocks, copied in as source
  hooks/                 reusable hooks
  lib/api.ts             backend client (api.get/post/put/del, errorDetail)
  lib/utils.ts           cn() class-merge helper
```

Path alias: `@/` maps to `src/` (e.g. `import { Button } from '@/components/ui/button'`).

## Adding UI

- **shadcn component:** `npx shadcn@latest add <name>`. It lands in `src/components/ui/`. Check this folder first, it may already exist.
- **Watermelon block:** pick one from the Watermelon catalog, copy the source into `src/components/watermelon/<block>/`, and install any dependencies it lists. Replace its mock data with real API calls.
- **Charts:** use Recharts. See `src/pages/RechartsTestPage.tsx` for a working example and `src/components/watermelon/tallie-dashboard/data.tsx` for chart usage inside a block. Recharts 3 charts need the `responsive` prop (or an explicit width/height) with a sized parent, otherwise they render empty.
- **Styling:** use Tailwind classes and the theme tokens (`bg-background`, `text-muted-foreground`, ...). Avoid hardcoded hex colors so dark mode keeps working. Merge conditional classes with `cn()`.

## Adding a page and a route

There are two router levels:

- **Top level** (`src/App.tsx`): `/` (login/hero), `/dashboard/*`, `/members`. You rarely touch this.
- **Dashboard level** (`src/pages/DashboardPage.tsx`): everything inside the sidebar layout. Paths here are relative to `/dashboard`, so `/sensors` is served at `/dashboard/sensors`. This is where new pages go.

To add a dashboard page, e.g. "Alerts":

1. Create `src/pages/AlertsPage.tsx` with `export default function AlertsPage() { ... }`. Copy the shape of `AccountPage.tsx` (smallest) or `SensorsPage.tsx` (table + backend calls).
2. In `DashboardPage.tsx`, import it and add a branch in `DashboardRoute()`:
   ```tsx
   ) : pathname === "/alerts" ? (
     <AlertsPage />
   ```
   If the page is admin-only, also check `currentUser.permissions.includes("...")` like `/users` does.
3. In `components/watermelon/tallie-dashboard/data.tsx`, add a sidebar entry to `navigationGroups`: `{ name: "Alerts", href: "/alerts", icon: ... }`. Add `permission: "..."` to hide it unless `/auth/me` lists that permission.
4. If `/alerts` is currently in `blankRoutes` (placeholders like `/reports`, `/settings`), remove it from that set or your page never shows.

Notes:
- The router is `react-router`'s `BrowserRouter`, but dashboard code navigates with `useDashboardNavigation()` / `DashboardLink` (from `components/tallie/navigation.tsx`), which adds the `/dashboard` prefix for you. Use those for in-dashboard links instead of raw `<a>` or `useNavigate`.
- Wrap page content in the same spacing/typography as the existing pages so they look uniform. `DashboardLayout` already provides sidebar and topbar.

## Mock data

- Placeholder data for one page: a `const` at the top of that page file (see `RechartsTestPage.tsx` and `SensorsPage.tsx`).
- Data shared by several pages: `src/lib/mock/<name>.ts`. This folder doesn't exist yet, create it when you need it.
- Leave `components/watermelon/tallie-dashboard/data.tsx` alone except for `navigationGroups`. The rest is Watermelon's demo data (`metrics`, `batchTransactions`, ...) for the template's home screen.
- Mark mock data with a `// TODO: replace with GET /...` comment naming the endpoint. When the endpoint exists, delete the mock rather than leaving it as a fallback.

## Calling the backend

All backend calls go through `src/lib/api.ts`. **Don't call raw `fetch` in pages.**

```ts
import { api, errorDetail } from '@/lib/api'

const r = await api.get('/inventory/...')                 // also: api.post / api.put (url, body) / api.del
if (!r.ok) return toast.error(await errorDetail(r, 'Failed to load'))
const data = await r.json()
```

- `api.*` returns the raw `Response`. It sets the JSON headers and stringifies the body for you. You still check `r.ok` / `r.status` yourself.
- `errorDetail(r, fallback)` returns the backend's `detail` message if it's a plain string, otherwise the fallback. FastAPI's 422 validation errors send a list of objects, which can't be rendered, so it uses the fallback for those.
- There is no global `401` redirect on purpose: `/auth/me` and `/chat/stream` treat `401` as a normal answer. Handle it where it matters. A `403` means not an admin or not allowed.
- Where: inside the page component, in a `useEffect`. `SensorsPage.tsx` is the reference: loading state, error state, and a `stale` flag so a slow earlier response can't overwrite a newer one.
- Endpoints: backend routers are in `backend/src/` (`auth`, `admin`, `inventory`, `chatbot`). Read the router file to see the exact paths and response shapes before writing the call.
- Needs more later (caching, retries, typed responses)? Extend `api.ts` or add TanStack Query on top of it. Don't create a second client.

## It's shadcn: look there first

Watermelon is a source of ready-made blocks, not a separate library. Every Watermelon block is shadcn + Tailwind underneath. If Watermelon doesn't have the component you need, **use any shadcn-compatible component**. It will fit without extra work.

Where to look, in order:

1. `src/components/ui/`: already installed.
2. Official shadcn components: https://ui.shadcn.com/docs/components. Install with `npx shadcn@latest add <name>`.
3. shadcn-compatible registries and block collections (Watermelon, plus others that publish shadcn registry items). Install with `npx shadcn@latest add <registry-url>`, or copy the source in.

Rules for pulling in outside components:
- It must be built on shadcn/Radix + Tailwind. If it needs its own CSS framework or theme provider, skip it.
- Use theme tokens (`bg-background`, `text-foreground`, ...), not fixed colors.
- Install any extra npm dependency it lists, and check it supports React 19 and Tailwind v4.
- Do not add MUI, Ant Design, Chakra or similar.

## Things to watch

- `components/ui/*` is generated code. Small tweaks are fine, but re-running `shadcn add` for the same component overwrites your edits. Prefer wrapping over editing.
- Watermelon blocks ship with demo data. Check for leftover mock data before shipping a page.
- Auth state is cookie-based (`App.tsx` checks `/auth/me` on load). A `401` from the API means the session expired. `api.ts` has no global handler, so each caller handles it.
- Tailwind v4: no `tailwind.config.js`. Add theme changes under `@theme` in `src/index.css`.
- Run `npm run build` before opening a PR. It catches type errors that `dev` ignores.
