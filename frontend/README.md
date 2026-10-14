# Frontend

Web UI for the Armstrong Environment Monitor: login, dashboard, sensors, users/admin, and the AI chat (VDS / VBI).

## Contents

1. [Stack](#stack)
2. [Start](#start)
3. [How it talks to the backend](#how-it-talks-to-the-backend)
4. [Project layout](#project-layout)
5. [Architecture rules](#architecture-rules)
6. [Adding UI](#adding-ui)
7. [Adding a page and a route](#adding-a-page-and-a-route)
8. [Mock data](#mock-data)
9. [Calling the backend](#calling-the-backend)
10. [It's shadcn: look there first](#its-shadcn-look-there-first)
11. [Things to watch](#things-to-watch)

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

Needs Node 22+ and the backend running (the dev server proxies to it).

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
  main.tsx               entry
  app/                   App.tsx, AppRoutes.tsx, ProtectedRoute.tsx, ErrorBoundary.tsx
  features/
    auth/                AuthProvider, useAuth/useUser, authService, ResetPasswordForm
    users/               components/, hooks/useUsers.ts, services/usersService.ts, types.ts
    sensors/             components/, hooks/useSensors.ts, services/sensorsService.ts, levels.ts, types.ts
    chat/                components/ChatSidebar.tsx, hooks/useChatStream.ts, services/chatService.ts
  pages/                 HeroPage, DashboardPage (shell + Watermelon home), AccountPage, RechartsTestPage
  components/ui/         shadcn components (and shadcn-style chat components)
  components/watermelon/ Watermelon UI blocks, copied in as source
  hooks/                 generic hooks only (autosize, copy, ...)
  lib/                   api.ts (HTTP client), errors.ts (error messages), utils.ts
  index.css              Tailwind import + theme tokens (colors, radius, fonts)
```

Path alias: `@/` maps to `src/` (e.g. `import { Button } from '@/components/ui/button'`).

## Architecture rules

Every feature follows `components -> hooks -> services -> lib/api`. Imports go one way only.

| Layer | Owns | Must not |
| --- | --- | --- |
| Components (`features/x/components`, `pages`) | Markup and event wiring | Import `@/lib/api` or a service, or hold loading/error logic |
| Hooks (`features/x/hooks`) | State, loading, errors, toasts, reload | Know URLs or response shapes |
| Services (`features/x/services`) | One typed async function per endpoint | Use React or toasts, or catch errors |
| `lib/api.ts` | HTTP transport, `ApiError`, the 401 handler | Know any endpoint |

Auth: `useUser()` returns the signed-in user (it throws outside `<ProtectedRoute>`). Never read user data from anywhere else.

## Adding UI

- **shadcn component:** `npx shadcn@latest add <name>`. It lands in `src/components/ui/`. Check this folder first, it may already exist.
- **Watermelon block:** pick one from the Watermelon catalog, copy the source into `src/components/watermelon/<block>/`, and install any dependencies it lists. Replace its mock data with real API calls.
- **Charts:** use Recharts. See `src/pages/RechartsTestPage.tsx` for a working example and `src/components/watermelon/tallie-dashboard/data.tsx` for chart usage inside a block. Recharts 3 charts need the `responsive` prop (or an explicit width/height) with a sized parent, otherwise they render empty.
- **Styling:** use Tailwind classes and the theme tokens (`bg-background`, `text-muted-foreground`, ...). Avoid hardcoded hex colors so dark mode keeps working. Merge conditional classes with `cn()`.

## Adding a page and a route

There are two router levels:

- **Top level** (`src/app/AppRoutes.tsx`): `/` (login/hero), `/dashboard/*`, `/members`. Protected routes are wrapped in `ProtectedRoute`. You rarely touch this.
- **Dashboard level** (`src/pages/DashboardPage.tsx`): everything inside the sidebar layout. Paths here are relative to `/dashboard`, so `/sensors` is served at `/dashboard/sensors`. This is where new pages go.

To add a dashboard page, e.g. "Alerts":

1. Create the feature: `src/features/alerts/{components,hooks,services}` plus `types.ts`. The page component goes in `components/AlertsPage.tsx` (`export default function AlertsPage() { ... }`), data loading in a hook, one function per endpoint in the service. Copy the shape of `features/sensors` (page + hook + service).
2. In `DashboardPage.tsx`, import it (`@/features/alerts/components/AlertsPage`) and add a branch in `DashboardRoute()`:
   ```tsx
   ) : pathname === "/alerts" ? (
     <AlertsPage />
   ```
   If the page is admin-only, also check `user.permissions.includes("...")` like `/users` does (`const user = useUser()`).
3. In `components/watermelon/tallie-dashboard/data.tsx`, add a sidebar entry to `navigationGroups`: `{ name: "Alerts", href: "/alerts", icon: ... }`. Add `permission: "..."` to hide it unless `/auth/me` lists that permission.
4. If `/alerts` is currently in `blankRoutes` (placeholders like `/reports`, `/settings`), remove it from that set or your page never shows.

Notes:
- The router is `react-router`'s `BrowserRouter`, but dashboard code navigates with `useDashboardNavigation()` / `DashboardLink` (from `components/tallie/navigation.tsx`), which adds the `/dashboard` prefix for you. Use those for in-dashboard links instead of raw `<a>` or `useNavigate`.
- Wrap page content in the same spacing/typography as the existing pages so they look uniform. `DashboardLayout` already provides sidebar and topbar.

## Mock data

- Placeholder data for one feature: a `const` in that feature's service file, returned from the same function that will later call the endpoint, so swapping in the real call changes one file. Charts demos (`RechartsTestPage.tsx`) keep theirs at the top of the file.
- Data shared by several features: `src/lib/mock/<name>.ts`. This folder doesn't exist yet, create it when you need it.
- Leave `components/watermelon/tallie-dashboard/data.tsx` alone except for `navigationGroups`. The rest is Watermelon's demo data (`metrics`, `batchTransactions`, ...) for the template's home screen.
- Mark mock data with a `// TODO: replace with GET /...` comment naming the endpoint. When the endpoint exists, delete the mock rather than leaving it as a fallback.

## Calling the backend

Only services call `@/lib/api`. Hooks call services; components call hooks.

```ts
// features/alerts/services/alertsService.ts
import { api } from '@/lib/api'
export const list = () => api.get<Alert[]>('/inventory/alerts')   // also api.post / put (url, body) / del
```

```ts
// features/alerts/hooks/useAlerts.ts: the only place that catches
try { setAlerts(await alerts.list()) } catch (e) { setError(errorMessage(e, 'Failed to load')) }
```

- `api.*` returns parsed JSON and throws `ApiError { status, detail }` on any non-OK response or network failure.
- `lib/errors.ts` is the one place a status becomes text: `errorMessage(e, fallback)` for inline alerts, `toastError(e, fallback)` for toasts. Don't write your own status checks in pages.
- A `401` from any endpoint except `/auth/me` signs the user out and redirects to `/`; hooks don't handle it. `errorMessage` returns `''` for 401 so nothing is shown.
- Stale responses: guard async loads that depend on changing inputs with a `stale` flag (see `useSensors.ts`).
- Endpoints: backend routers are in `backend/src/` (`auth`, `admin`, `inventory`, `chatbot`). Read the router for exact paths and response shapes before writing the service.
- Streaming (chat) uses `api.stream(url, body)`, which returns the raw `Response`.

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
- Auth state is cookie-based. `AuthProvider` (mounted in `app/App.tsx`) reads `/auth/me` once; a 401 later clears it and `ProtectedRoute` redirects to `/`.
- A render crash shows the `ErrorBoundary` screen. API errors never reach it; hooks handle those.
- Tailwind v4: no `tailwind.config.js`. Add theme changes under `@theme` in `src/index.css`.
- Run `npm run build` before opening a PR. It catches type errors that `dev` ignores.
