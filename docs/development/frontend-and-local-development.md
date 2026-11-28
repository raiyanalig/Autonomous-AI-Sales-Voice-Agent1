# Frontend and Local Development

| Field | Value |
| --- | --- |
| Document | Next.js frontend, API integration and Docker development stack |
| Scope | `apps/web`, `infra/docker`, local workflow |
| Stage | Phase 2 |
| Status | Active |

---

## 1. What exists and what does not

| Area | Status |
| --- | --- |
| Next.js dashboard shell (App Router, TypeScript, Tailwind v4) | Implemented |
| Design tokens and UI primitives | Implemented |
| Typed API client, error normalization, request ID extraction | Implemented |
| Live API health check on the overview page | Implemented |
| FastAPI CORS for the local frontend origins | Implemented, tested |
| Docker development images and Compose stack | Implemented, build verified |
| PostgreSQL, pgvector, Redis and database/Redis readiness checks | Implemented, tested |
| Authentication, leads, calls, voice, CRM, analytics | **Not implemented** — navigation and metrics are labelled placeholders |

The dashboard must never show fabricated business data. Anything that is not
backed by a real integration is marked "Not yet implemented", "No data" or
"Planned".

---

## 2. Directory structure

```
apps/web/
├── public/                     (not used yet; static assets go here)
├── src/
│   ├── app/
│   │   ├── layout.tsx          Root layout: metadata + application shell
│   │   ├── page.tsx            Overview page (composition only)
│   │   └── globals.css         Design tokens and base styles
│   ├── components/
│   │   ├── ui/                 Reusable primitives (button, card, badge, ...)
│   │   ├── layout/             Sidebar, top bar, app shell
│   │   └── dashboard/          Overview-specific sections
│   ├── config/                 Environment access and navigation definition
│   ├── hooks/                  Client hooks (`useApiHealth`)
│   ├── lib/
│   │   ├── api/                Typed API client and endpoint functions
│   │   └── utils/              Small helpers (`cn`)
│   └── types/                  Shared TS types (added when needed)
├── .env.example
├── Dockerfile.dev
├── next.config.ts
├── package.json
└── tsconfig.json
```

Why these directories:

- **`app/`** holds routing and layout only; page files compose components rather than implementing UI inline.
- **`components/ui/`** is the design system. Primitives know nothing about SalesPilot business concepts.
- **`components/dashboard/`** composes primitives into overview sections; each section owns one concern.
- **`config/`** centralises environment access and navigation so no component reads `process.env` or hardcodes routes.
- **`lib/api/`** is the only place that calls `fetch`.
- **`hooks/`** holds client-side stateful logic; components stay presentational where practical.

There are no empty placeholder files. A directory is created when it has real
content.

---

## 3. Design system

Tokens are defined once in `globals.css` as CSS custom properties and mapped
into Tailwind's namespaces through `@theme inline`, so components use semantic
utilities (`bg-surface`, `text-ink-muted`, `border-line`, `rounded-card`).

| Token group | Values | Usage |
| --- | --- | --- |
| `canvas` | `#f6f7f9` | Page background |
| `surface` / `surface-muted` | `#ffffff` / `#f1f3f7` | Cards, inputs, quiet fills |
| `ink` / `ink-muted` / `ink-subtle` | `#0f172a` / `#475569` / `#64748b` | Primary, secondary, tertiary text |
| `line` / `line-strong` | `#e2e8f0` / `#cbd5e1` | Hairlines and control borders |
| `brand` / `brand-strong` / `brand-soft` / `brand-ink` | indigo scale | Primary actions, active navigation |
| `success` / `warning` / `danger` / `info` (+ `-soft` tints) | dark text on pale tint | Status semantics |
| Radius | `card` 14px, `control` 10px | Cards and interactive controls |
| Type | System UI stack | No external font fetch at build time |
| Spacing | Tailwind 4px scale | Consistent rhythm |
| Breakpoints | Tailwind defaults (`sm` 640, `md` 768, `lg` 1024) | Sidebar collapses below `lg` |
| Shadow | `shadow-card` | One subtle elevation, used sparingly |

Contrast: body text is slate-900 on white, secondary text slate-600, and status
text uses dark shades on pale tints, all meeting WCAG AA for normal text.

Primitives: `Button`, `Card` (+ header/title/description/content), `Badge`,
`Input`, `StatusIndicator`, `Skeleton`, `ErrorDisplay`, `PageHeader`, `NavLink`.
No component library is used; the primitives are small and composable.

Accessibility: semantic landmarks (`aside`, `nav`, `header`, `main`), a skip
link, `aria-current` on the active link, `aria-disabled` on reserved
navigation, `role="alert"` on errors, and visible focus rings.

---

## 4. API client

`src/lib/api/client.ts` is the single boundary between the browser and the API.

| Concern | Implementation |
| --- | --- |
| Base URL | `env.apiBaseUrl` from `NEXT_PUBLIC_API_BASE_URL`, trailing slashes removed, `http://127.0.0.1:8000` fallback |
| Typed responses | `apiRequest<T>()` returns `{ data, status, requestId }` |
| Timeout | `AbortController` with a 5 s default, overridable per request |
| Cancellation | Caller `AbortSignal` forwarded to the request |
| Request ID | Read from the `X-Request-ID` response header (exposed by CORS) |
| Error envelope | `{ error: { code, message, details, request_id } }` mapped to `ApiError` |
| Unexpected bodies | Non-JSON success responses raise `kind: "invalid-response"` |
| Error kinds | `network`, `timeout`, `cancelled`, `http`, `invalid-response` |

Health endpoints live in `src/lib/api/health.ts` (`getLiveness`,
`getReadiness`). Components never call `fetch` directly.

`useApiHealth` performs one request on mount and again only when the user
presses **Check again**. It records the service name, measured latency, request
ID and check time, and renders `loading → connected | unavailable`. A 200
response alone is not enough: the payload must also report `status: "ok"`.

---

## 5. Environment variables

| Variable | Where | Notes |
| --- | --- | --- |
| `NEXT_PUBLIC_API_BASE_URL` | `apps/web/.env.local` or Compose | Inlined into the browser bundle; never a secret |
| `CORS_ALLOWED_ORIGINS` | `apps/api/.env` or Compose | Comma-separated exact origins |

`apps/web/.env.example` documents the frontend value; `.env.local` is ignored
by Git. All other configuration stays on the server.

---

## 6. CORS configuration

Backend (`apps/api/app/main.py`):

- Origins come from `Settings.cors_allowed_origins` (default
  `http://localhost:3000,http://127.0.0.1:3000`).
- Methods: `GET`, `OPTIONS` only, until write endpoints exist.
- Headers: `Accept`, `Content-Type`, `X-Request-ID`.
- Exposed: `X-Request-ID` so the client can report it.
- `allow_credentials=False` — no cookies or auth headers are enabled yet.
- Wildcards are rejected when `APP_ENV=production`; invalid origins fail
  validation at startup.
- The request ID middleware is added last, making it outermost, so preflight
  responses also receive a request ID.

Tests: `tests/integration/test_cors.py` (allowed/denied origins, preflight,
exposed request ID, credentials absent) and CORS parsing tests in
`tests/unit/test_config.py`.

---

## 7. Running the apps

### 7.1 Frontend only

```bash
cd apps/web
npm ci
cp .env.example .env.local    # optional
npm run dev                   # http://127.0.0.1:3000
```

If the API is not running, the status card shows **Unavailable** with a retry
button — this is expected behaviour, not an error state of the page.

### 7.2 Backend only

```bash
cd apps/api
uv sync
uv run fastapi dev app/main.py --host 127.0.0.1 --port 8000
```

### 7.3 Full stack with Docker Compose

```bash
cp infra/docker/.env.example infra/docker/.env
docker compose -f infra/docker/docker-compose.yml up --build
docker compose -f infra/docker/docker-compose.yml exec api uv run alembic upgrade head
docker compose -f infra/docker/docker-compose.yml logs -f
docker compose -f infra/docker/docker-compose.yml down
```

The stack includes PostgreSQL 16 with pgvector (`db`) and Redis (`redis`) alongside the API and web services. Rebuild one service after changing its dependencies or config:

```bash
docker compose -f infra/docker/docker-compose.yml up -d --build api
```

See `docs/development/database-and-migrations.md` for roles, RLS and migrations.

Inspect:

```bash
docker compose -f infra/docker/docker-compose.yml ps
docker compose -f infra/docker/docker-compose.yml exec api sh
```

---

## 8. Docker architecture

| Concern | Decision |
| --- | --- |
| Build contexts | `apps/api` and `apps/web` separately, so each image only sees its own service |
| API base image | `python:3.12-slim`; `uv` copied from the official `ghcr.io/astral-sh/uv` image |
| Web base image | `node:24-alpine` |
| Dependency layer | `pyproject.toml` + `uv.lock` and `package.json` + `package-lock.json` copied first, so source edits do not reinstall |
| Reproducibility | `uv sync --frozen` and `npm ci` |
| Secrets | `.env*` excluded by `.dockerignore`; no credentials baked in |
| Source | API `app/` and web `src/` bind-mounted for hot reload |
| Dependencies at runtime | `web_node_modules` named volume keeps container packages from being shadowed by the host tree; `web_next` volume holds build output |
| Networking | Containers talk over the Compose network (`db`, `redis`); the browser uses host ports |
| Health checks | API hits `/api/v1/health/live`; web requests `/` |
| Restart | `unless-stopped` |

`localhost` inside a container refers to that container. The frontend is
therefore configured with a **host** URL (`http://127.0.0.1:8000`) because the
request originates in the browser, not inside the web container.

Host ports default to 8000 and 3000 and can be overridden with
`API_HOST_PORT` / `WEB_HOST_PORT` plus matching `NEXT_PUBLIC_API_BASE_URL` and
`CORS_ALLOWED_ORIGINS` values.

---

## 9. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| API card stays on "Checking" | Client not hydrated, or wrong API URL | Check the browser console; confirm `NEXT_PUBLIC_API_BASE_URL`; in Next dev, ensure the host is in `allowedDevOrigins` |
| "Blocked cross-origin request to Next.js dev resource" | Page opened via a host not listed in `next.config.ts` | Add the hostname to `allowedDevOrigins` and restart the dev server |
| CORS error in the console | Origin not in `CORS_ALLOWED_ORIGINS` | Add the exact scheme+host+port; restart the API |
| Port already allocated | Another service or stack uses the port | Override `API_HOST_PORT` / `WEB_HOST_PORT` (see §7.3) |
| `npm ci` fails inside Docker | Lockfile out of date | Run `npm install` locally, commit `package-lock.json`, rebuild |
| Hot reload not detected in Docker | Bind mount missing for `src/` | Confirm the volume in Compose; restart the web service |
| API unavailable right after `up` | API still starting | Wait for the health check; the web service starts independently |
| `docker` CLI cannot connect | Docker Desktop daemon not running | Start Docker Desktop and wait for the engine |

---

## 10. Known limitations

- No authentication, authorization or tenant context yet; the workspace and
  profile are explicit placeholders.
- No Celery, LiveKit, RAG or LangGraph yet; PostgreSQL and Redis are available,
  but no business entity beyond organizations/settings is exposed through the
  API.
- Metrics and activity are empty states by design; no demo data is generated.
- The dashboard has one route (`/`); other navigation entries are reserved and
  visibly disabled.
- Light theme only; no dark mode.
- The health check is client-side only; server-side rendering shows the loading
  skeleton first.
- No automated browser test in CI. The Phase 2 verification used headless Edge
  against the running Compose stack, including a backend-down scenario.
- Docker images are development-only: they run framework dev servers and do
  not include production hardening, multi-stage builds or a non-root user.
- Next.js dev assets are restricted to configured dev origins; production
  deployments do not need that setting.
