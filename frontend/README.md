# Frontend

Web UI for the Armstrong Environment Monitor: login, dashboard, sensors, users/admin, and the AI chat (VDS / VBI).

## Contents

1. [Stack](#stack)
2. [Start](#start)
3. [The architecture](#the-architecture)
4. [Add a page and a route](#add-a-page-and-a-route)
5. [Add mock data](#add-mock-data)
6. [Call a backend endpoint](#call-a-backend-endpoint)
7. [Add UI components (shadcn)](#add-ui-components-shadcn)
8. [Things to watch](#things-to-watch)

## Stack

| Layer | What we use | Notes |
| --- | --- | --- |
| Foundation | **React 19** + **TypeScript** + **Vite** | Routing with `react-router` |
| Styling | **Tailwind CSS v4** | No `tailwind.config`; theme lives in `src/index.css` |
| UI library | **shadcn/ui** (new-york) on Radix | The underlying component system. Config: `components.json` |
| Extra components | **Watermelon UI** | Ready-made blocks (dashboard layout, data tables). Built on shadcn |
| Charts | **Recharts** | All graph rendering |
| Other | `lucide-react`, `framer-motion`, `sonner` (toasts), `next-themes`, `oxlint` | |

shadcn is the base. Watermelon blocks are shadcn + Tailwind underneath, so they share the same theme tokens. Never add a second UI library.

## Start

Needs Node 22+ and the backend running (the dev server proxies to it).

1. `cd frontend && npm install`
2. Start the backend from `backend/`: `python -m src.main` (FastAPI on `:8080`). Casdoor must also be up: `docker compose up -d casdoor` from the repo root.
3. `npm run dev`, then open http://localhost:5173

| Command | What it does |
| --- | --- |
| `npm run dev` | Vite dev server with HMR on `:5173` |
| `npm run build` | Type-check (`tsc -b`) then production build. **Run before every PR**: it catches type errors `dev` ignores |
| `npm run lint` | Oxlint |

`vite.config.ts` proxies `/auth`, `/admin`, `/chat`, `/inventory` to `http://localhost:8080`, so the frontend always calls same-origin paths and the backend's httponly auth cookie works without CORS. Never hardcode `http://localhost:8080`. If you add a new backend router, add its prefix to that proxy list or requests 404 on the Vite server.

## The architecture

### What it looks like

Every feature is split into four layers. **Each layer only talks to the one directly below it.**

```mermaid
flowchart TB
    C["<b>Component</b><br/>markup and events<br/>UsersPage.tsx"]
    H["<b>Hook</b><br/>state, loading, errors, toasts<br/>useUsers.ts"]
    S["<b>Service</b><br/>one function per endpoint<br/>usersService.ts"]
    A["<b>lib/api.ts</b><br/>HTTP transport, ApiError"]
    B[("Backend<br/>FastAPI")]

    C -->|calls| H
    H -->|calls| S
    S -->|calls| A
    A -->|fetch| B
```

| Layer | Lives in | Does | Must not |
| --- | --- | --- | --- |
| **Component** | `features/x/components/`, `pages/` | Markup and event wiring | Import `@/lib/api` or a service. Hold loading/error logic |
| **Hook** | `features/x/hooks/` | State, loading, error, toasts, reload | Know URLs or response shapes |
| **Service** | `features/x/services/` | One typed async function per endpoint | Use React or toasts. Catch errors |
| **`lib/api.ts`** | `lib/` | Base path, JSON, `ApiError`, 401 handling | Know any endpoint |

Here is one click travelling through all four layers (changing a user's role):

```mermaid
sequenceDiagram
    actor U as User
    participant C as UsersPage
    participant H as useUsers
    participant S as usersService
    participant A as api.ts
    participant B as Backend

    U->>C: picks a new role
    C->>H: setRole(row, "operator")
    H->>S: users.setRole(name, role)
    S->>A: api.put("/admin/users/ann/role", { role })
    A->>B: PUT
    alt success
        B-->>A: 200
        A-->>H: parsed JSON
        H-->>C: toast.success and reload rows
    else failure (403, 422, 5xx, network)
        B-->>A: error status
        A-->>H: throws ApiError
        H-->>C: toastError(e, "Couldn't update")
    end
```

### Folder layout

Code is grouped by **feature**, not by file type. Everything about "users" lives in `features/users/`.

```
src/
  app/                    App.tsx, AppRoutes.tsx, ProtectedRoute.tsx, ErrorBoundary.tsx
  features/
    auth/                 AuthProvider, useAuth/useUser, authService, ResetPasswordForm
    users/                components/  hooks/useUsers.ts  services/usersService.ts  types.ts
    sensors/              components/  hooks/useSensors.ts  services/sensorsService.ts  levels.ts  types.ts
    chat/                 components/ChatSidebar.tsx  hooks/useChatStream.ts  services/chatService.ts
  pages/                  HeroPage, DashboardPage (shell + Watermelon demo home), AccountPage, RechartsTestPage
  components/ui/          shadcn components
  components/watermelon/  Watermelon blocks, copied in as source
  hooks/                  generic hooks only (autosize, copy, ...)
  lib/                    api.ts, errors.ts, utils.ts (cn helper)
  index.css               Tailwind import + theme tokens
```

`@/` is an alias for `src/` (`import { Button } from '@/components/ui/button'`).

### What it is for

- **Change one thing in one place.** Swapping a mock for a real endpoint touches the service only. Changing how errors read touches `lib/errors.ts` only. Restyling a page touches the component only.
- **Components stay simple.** A component that only renders and calls a hook is easy to read and redesign.
- **No duplicated error handling.** Every API failure becomes an `ApiError`; `lib/errors.ts` is the single place that turns a status into a message.
- **Teammates don't collide.** Two people building two features touch two different folders.

### Errors and auth

Every failure takes the same path:

```mermaid
flowchart TD
    R["Backend response<br/>or network failure"] --> A["lib/api.ts"]
    A -->|OK| J["parsed JSON<br/>service → hook → component"]
    A -->|"non-OK or network down"| E["throws ApiError<br/>(status, detail)"]
    E -->|"401, not from /auth/me"| U["sign-out handler:<br/>AuthProvider sets user = null"]
    U --> P["ProtectedRoute<br/>redirects to /"]
    E --> H["hook catches it"]
    H --> M["lib/errors.ts<br/>errorMessage(e, fallback)"]
    M -->|inline| I["setError → Alert"]
    M -->|toast| T["toastError → sonner"]
```

- `api.get/post/put/del` return parsed JSON and **throw** `ApiError { status, detail }`. Only hooks catch it.
- `lib/errors.ts` is the one place a status becomes text. Use `errorMessage(e, fallback)` for an inline alert or `toastError(e, fallback)` for a toast. Don't write your own status checks. For a 401 it returns `''`, so nothing is shown.
- **Auth:** `AuthProvider` reads `/auth/me` once on load. Read the signed-in user with `useUser()` and nowhere else. It throws outside `<ProtectedRoute>`.
- A render crash shows the `ErrorBoundary` screen. API errors never get there; hooks handle those.

## Add a page and a route

Four places to touch:

```mermaid
flowchart LR
    F["1. features/alerts/<br/>types, service, hook, component"] --> R["2. pages/DashboardPage.tsx<br/>add a branch in DashboardRoute()"]
    R --> N["3. tallie-dashboard/data.tsx<br/>add to navigationGroups"]
    N --> K["4. blankRoutes<br/>remove the path if listed"]
```

Worked example: an "Alerts" page at `/dashboard/alerts`.

**1. Create the feature folder.**

```
src/features/alerts/
  types.ts
  services/alertsService.ts
  hooks/useAlerts.ts
  components/AlertsPage.tsx
```

`types.ts`:
```ts
export type Alert = { id: number; message: string; severity: "low" | "high" };
```

`services/alertsService.ts` (see [mock data](#add-mock-data) for starting before the endpoint exists):
```ts
import { api } from "@/lib/api";
import type { Alert } from "../types";

export const list = () => api.get<Alert[]>("/inventory/alerts");
```

`hooks/useAlerts.ts`:
```ts
import { useEffect, useState } from "react";
import { errorMessage } from "@/lib/errors";
import * as alerts from "../services/alertsService";
import type { Alert } from "../types";

export function useAlerts() {
  const [rows, setRows] = useState<Alert[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    let stale = false; // ignore a slow response if the page unmounted
    alerts.list().then(
      (data) => { if (!stale) setRows(data); },
      (e) => { if (!stale) setError(errorMessage(e, "Failed to load alerts")); },
    );
    return () => { stale = true; };
  }, []);

  return { rows, error };
}
```

`components/AlertsPage.tsx` (copy the outer `div` and heading classes from `features/sensors/components/SensorsPage.tsx` so it looks like the other pages):
```tsx
import { Alert as AlertBox, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { useAlerts } from "../hooks/useAlerts";

export default function AlertsPage() {
  const { rows, error } = useAlerts();
  return (
    <div className="flex flex-col gap-8 px-4 py-6 md:px-8 md:py-10">
      <h1 className="font-serif text-3xl leading-snug tracking-tight">Alerts</h1>
      {error && (
        <AlertBox variant="destructive">
          <AlertTitle>Error</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </AlertBox>
      )}
      <ul>{rows.map((a) => <li key={a.id}>{a.message}</li>)}</ul>
    </div>
  );
}
```

**2. Add the route.** There are two router levels:

- **Dashboard pages** (inside the sidebar layout) live in `src/pages/DashboardPage.tsx`. Paths there are relative to `/dashboard`. In `DashboardRoute()`, import the page and add a branch:
  ```tsx
  ) : pathname === "/alerts" ? (
    <AlertsPage />
  ```
  Admin-only page? Also check `user.permissions.includes("alerts")` (`DashboardRoute` already has `const user = useUser()`), like `/users` does.
- **Top-level pages** (outside the dashboard, like `/members`) go in `src/app/AppRoutes.tsx`. Wrap signed-in-only pages in `<ProtectedRoute>`.

**3. Add the sidebar entry.** In `src/components/watermelon/tallie-dashboard/data.tsx`, add to `navigationGroups`:
```ts
{ name: "Alerts", href: "/alerts", icon: BellIcon },
```
Icons come from `components/tallie/icons.tsx`. Add `permission: "alerts"` to hide the entry unless `/auth/me` lists that permission (the backend must grant it).

**4. Check `blankRoutes`.** If `/alerts` is in the `blankRoutes` set in `DashboardPage.tsx` (placeholders like `/reports`, `/settings`), remove it, or your page never shows.

**Navigating inside the dashboard:** use `DashboardLink` / `useDashboardNavigation()` from `components/watermelon/tallie-dashboard/components/tallie/navigation.tsx`. They add the `/dashboard` prefix for you. Don't use a raw `<a>` or `useNavigate` there.

## Add mock data

Build the UI before the endpoint exists by mocking **in the service**. The hook and component are then already final:

```ts
// features/alerts/services/alertsService.ts
import type { Alert } from "../types";

// TODO: replace with api.get<Alert[]>("/inventory/alerts")
const MOCK: Alert[] = [
  { id: 1, message: "Humidity above 80% at Site A", severity: "high" },
  { id: 2, message: "Sensor S-12 not reporting", severity: "low" },
];

export const list = async (): Promise<Alert[]> => MOCK;
```

```mermaid
flowchart LR
    subgraph before["Backend not ready"]
        M["service returns MOCK"]
    end
    subgraph after["Backend ready"]
        R["service calls api.get(...)"]
    end
    before -->|"swap one function body,<br/>delete the mock"| after
    HC["hook and component"] -.->|"unchanged"| before
    HC -.->|"unchanged"| after
```

When the endpoint is ready, replace the body with the `api.get` line and **delete the mock** (don't keep it as a fallback). Nothing else changes.

Rules:
- Keep the function `async` and returning the same type as the real call, so the swap is invisible to the hook.
- Mock data shared by several features: `src/lib/mock/<name>.ts` (create the folder when needed).
- Leave `components/watermelon/tallie-dashboard/data.tsx` alone except `navigationGroups`. The rest (`metrics`, `batchTransactions`, ...) is Watermelon's demo data for the template's home screen.
- Always leave a `// TODO: replace with ...` comment naming the endpoint.

## Call a backend endpoint

1. Read the router in `backend/src/` (`auth`, `admin`, `inventory`, `chatbot`) for the exact path, method and response shape.
2. Add **one function** to the feature's service. It's the only place a URL appears:
   ```ts
   export const list = () => api.get<Alert[]>("/inventory/alerts");
   export const create = (a: NewAlert) => api.post("/inventory/alerts", a);
   export const update = (id: number, a: NewAlert) => api.put(`/inventory/alerts/${id}`, a);
   export const remove = (id: number) => api.del(`/inventory/alerts/${id}`);
   ```
   `api.*` returns the parsed JSON (typed with the generic) and throws `ApiError` on failure. Services never catch.
3. Call it from the **hook**, and catch there:
   ```ts
   try {
     await alerts.create(body);
     toast.success("Alert created");
   } catch (e) {
     toastError(e, "Couldn't create alert"); // or setError(errorMessage(e, "..."))
   }
   ```
4. For writes, copy the `mutate` pattern in `features/users/hooks/useUsers.ts` or `run` in `features/sensors/hooks/useSensors.ts`: a `busy` flag that ignores clicks while a request is in flight, then reload.
5. For loads that depend on changing inputs (a selected row, a filter), guard with a `stale` flag like `useSensors.ts`, so a slow old response can't overwrite a newer one.
6. Streaming (chat) uses `api.stream(url, body)`, which returns the raw `Response`. See `features/chat`.

Never call `fetch` directly, and never import `@/lib/api` from a component or hook. A `403` means "not allowed"; `errorMessage` shows the server's text.

## Add UI components (shadcn)

**Everything here is shadcn.** Watermelon is a source of ready-made blocks, not a separate library; it is shadcn + Tailwind underneath. If Watermelon doesn't have the component you need, use any shadcn component or shadcn-compatible one. It will fit with no extra work.

```mermaid
flowchart TD
    N["Need a component"] --> Q1{"Already in<br/>src/components/ui/?"}
    Q1 -->|yes| USE["Use it"]
    Q1 -->|no| Q2{"Official shadcn<br/>has it?"}
    Q2 -->|yes| ADD["npx shadcn@latest add name"]
    Q2 -->|no| Q3{"Watermelon block<br/>or shadcn-compatible registry?"}
    Q3 -->|yes| COPY["npx shadcn@latest add registry-url<br/>or copy the source in"]
    Q3 -->|no| BUILD["Build it from shadcn primitives + Tailwind"]
```

Where to look, in order:

1. **`src/components/ui/`**: already installed. Check here first.
2. **Official shadcn components**: https://ui.shadcn.com/docs/components. Install with `npx shadcn@latest add <name>`. It lands in `src/components/ui/` using the config in `components.json`.
3. **Watermelon blocks**: pick one from the Watermelon catalog, copy the source into `src/components/watermelon/<block>/`, install any dependencies it lists, and replace its demo data with a real service. For tables, `components/watermelon/data-table-6.tsx` (`DataTable6`) is what the Users and Sensors pages use.
4. **Other shadcn-compatible registries**: install with `npx shadcn@latest add <registry-url>`, or copy the source in.

Rules for pulling in outside components:
- It must be built on shadcn/Radix + Tailwind. If it brings its own CSS framework or theme provider, skip it.
- Use theme tokens (`bg-background`, `text-muted-foreground`, ...), never fixed colors, so dark mode keeps working. Merge conditional classes with `cn()` from `@/lib/utils`.
- Install any extra npm dependency it lists, and check it supports React 19 and Tailwind v4.
- Do not add MUI, Ant Design, Chakra or similar.
- Components are presentational. Don't put API calls in them: take data and callbacks as props, or use the feature's hook.

**Charts** use Recharts. See `src/pages/RechartsTestPage.tsx` for a working example. Recharts 3 charts need the `responsive` prop (or an explicit width/height) inside a sized parent, otherwise they render empty. Feed a chart from a hook, never from `fetch`.

## Things to watch

- `components/ui/*` is generated code. Small tweaks are fine, but running `shadcn add` for the same component again overwrites your edits. Prefer wrapping over editing.
- Watermelon blocks ship with demo data. Remove leftover mock data before shipping a page.
- Tailwind v4 has no `tailwind.config.js`. Add theme changes under `@theme` in `src/index.css`.
- There are no automated tests. After changing a feature, run `npm run build`, then click through the affected screen with the backend running.
- Keep the layer rules. A quick check: `grep -rn "@/lib/api" src` should only match files in `features/*/services/` and `features/auth/AuthProvider.tsx`.
