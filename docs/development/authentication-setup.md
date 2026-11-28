# Authentication Setup

| Field | Value |
| --- | --- |
| Document | Local setup and configuration for authentication |
| Scope | `apps/api`, `apps/web`, Docker |
| Stage | Phase 4 |

---

## 1. Prerequisites

- PostgreSQL with pgvector and Redis running (`infra/docker/docker-compose.yml`).
- Alembic migrations applied to the current head.
- API and web dependencies installed (`uv sync`, `npm ci`).

```bash
docker compose -f infra/docker/docker-compose.yml up -d db redis
docker compose -f infra/docker/docker-compose.yml exec api uv run alembic upgrade head
```

---

## 2. Environment variables

### API (`apps/api/.env`)

| Variable | Local default | Notes |
| --- | --- | --- |
| `JWT_SECRET_KEY` | local placeholder | Staging/production reject the placeholder and require ≥ 32 chars |
| `JWT_ALGORITHM` | `HS256` | Restricted to HS256/384/512 |
| `JWT_ISSUER` / `JWT_AUDIENCE` | `salespilot-api` / `salespilot-web` | Validated on every token |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Short by design |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `30` | Per-session lifetime |
| `REFRESH_TOKEN_FAMILY_DAYS` | `30` | Absolute cap; rotation never extends it |
| `REFRESH_COOKIE_SECURE` | `false` | Must be `true` outside local |
| `REFRESH_COOKIE_SAMESITE` | `lax` | `none` requires secure |
| `REFRESH_COOKIE_PATH` | `/api/v1/auth` | Limits cookie exposure |
| `CSRF_COOKIE_NAME` / `CSRF_HEADER_NAME` | `salespilot_csrf` / `X-CSRF-Token` | Must match the frontend constants |
| `PASSWORD_MIN_LENGTH` etc. | 12 / 128 | Policy enforced at registration |
| `REQUIRE_EMAIL_VERIFICATION` | `false` | Email delivery is not integrated |
| `AUTH_LOGIN_RATE_LIMIT` etc. | 5 / 300s, 20 IP | Redis counters |

### Web (`apps/web/.env.local`)

| Variable | Value |
| --- | --- |
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` |

Use `localhost` for **both** the web app and the API in local development.
Browsers treat `localhost` and `127.0.0.1` as different sites, so a `SameSite=Lax`
refresh cookie will not be sent across them. `NEXT_PUBLIC_*` values are public;
never put secrets there.

---

## 3. Running locally

```bash
# Terminal 1 — API
cd apps/api
uv sync
uv run fastapi dev app/main.py --host 127.0.0.1 --port 8000

# Terminal 2 — Web
cd apps/web
npm ci
cp .env.example .env.local     # sets NEXT_PUBLIC_API_BASE_URL
npm run dev
```

Open <http://localhost:3000>, register a workspace, and you are signed in as the
owner.

### Docker

```bash
docker compose -f infra/docker/docker-compose.yml up -d --build
```

The API depends on healthy `db` and `redis`. Migrations are not run automatically;
execute them explicitly:

```bash
docker compose -f infra/docker/docker-compose.yml exec api uv run alembic upgrade head
```

If the default host ports are occupied, override `API_HOST_PORT`,
`WEB_HOST_PORT`, `NEXT_PUBLIC_API_BASE_URL` and `CORS_ALLOWED_ORIGINS` together.

---

## 4. Verifying the flow

1. **Register** at `/register`. You should land on the dashboard as Owner.
2. **Sign out** from the profile menu. You should return to `/login`.
3. **Sign in** with the same credentials. With one membership you go straight to
   the dashboard; with several you are sent to `/select-organization`.
4. **Reload the page.** The session restores from the HttpOnly refresh cookie;
   the access token is re-issued in memory.
5. **DevTools → Application → Cookies:** `salespilot_refresh` must be HttpOnly;
   `salespilot_csrf` is readable.
6. `localStorage`, `sessionStorage` and IndexedDB must contain no tokens.

### Tests

```bash
cd apps/api
uv run pytest -m "not integration" -v      # unit
uv run pytest -m integration -v            # needs PostgreSQL + Redis
uv run pytest -v                           # full suite with infrastructure

cd apps/web
npm test
npm run typecheck
npm run lint
```

Integration tests read `DATABASE_URL`, `MIGRATION_DATABASE_URL` and `REDIS_URL`
from the environment and fail with a clear message when they are missing.

---

## 5. Common problems

| Symptom | Cause | Fix |
| --- | --- | --- |
| Login succeeds but refresh 401s on reload | Cookie not sent (different hostnames or SameSite) | Use `localhost` for both; keep path `/api/v1/auth` |
| 403 on refresh | Missing/mismatched `X-CSRF-Token` | Read the CSRF cookie or call `/auth/csrf` |
| 429 on login | Redis rate limit | Wait for the window or clear `ratelimit:*` keys in development |
| 401 after organization switch | Old access token has a stale `org` claim | Use the token returned by `select-organization` |
| API container crashes on `pwdlib` | Image built before auth dependencies | Rebuild: `docker compose ... up -d --build api` |
| `new row violates row-level security policy` on audit insert | ORM emitted `INSERT ... RETURNING` for a global event | Ensure audit rows pass `created_at` explicitly (already fixed) |

---

## 6. Security checklist before production

- [ ] Replace `JWT_SECRET_KEY` with a managed secret of ≥ 32 random bytes.
- [ ] Set `APP_ENV=production` (validates secret and cookie settings).
- [ ] Set `REFRESH_COOKIE_SECURE=true` and serve both apps over HTTPS.
- [ ] Restrict `CORS_ALLOWED_ORIGINS` to exact production origins.
- [ ] Enable email verification and a delivery provider before requiring it.
- [ ] Put a trusted proxy in front of the API and configure forwarded-IP handling
      (rate limiting currently uses the direct peer address).
- [ ] Confirm the runtime database role remains non-superuser and non-BYPASSRLS.
- [ ] Review audit retention and access controls.

Passing tests is not a security certification; these controls still need review
against the deployment environment.
