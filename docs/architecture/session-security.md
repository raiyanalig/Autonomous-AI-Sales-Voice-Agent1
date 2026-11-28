# Session Security

| Field | Value |
| --- | --- |
| Document | Refresh-token lifecycle, cookies, CSRF, rate limiting and audit |
| Scope | `apps/api` + `apps/web` session handling |
| Stage | Phase 4 |
| Status | Implemented and integration-tested |

---

## 1. Token model

| Token | Format | Lifetime | Storage |
| --- | --- | --- | --- |
| Access | Signed JWT | 15 minutes | Frontend memory only |
| Refresh | Opaque random (48 bytes) | 30 days, absolute family cap 30 days | HttpOnly cookie; only SHA-256 hash in PostgreSQL |
| CSRF | Random (32 bytes) | Same as refresh | Readable cookie + response body |

Refresh tokens are never JWTs and never appear in JSON responses except as a
cookie. The database stores only the hash, so a database dump does not yield
usable refresh credentials.

---

## 2. Rotation and replay detection

Every refresh creates a new session row in the same token *family* and marks the
old row revoked with `replaced_by_session_id`. The family has an absolute
expiry that rotation never extends.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as FastAPI
    participant D as PostgreSQL
    B->>A: POST /auth/refresh (refresh cookie + X-CSRF-Token)
    A->>A: verify CSRF cookie == header
    A->>D: SELECT session FOR UPDATE by token hash
    alt token unknown
        A-->>B: 401, cookies cleared
    else token already rotated
        A->>D: revoke whole token family (replay detected)
        A->>D: audit auth.session.replay_detected
        A-->>B: 401, cookies cleared
    else expired family or session
        A->>D: revoke session
        A-->>B: 401
    else valid
        A->>D: INSERT new session (same family, same active organization)
        A->>D: mark old row rotated
        A->>D: audit (implicit through logs)
        A-->>B: new access token + rotated refresh cookie + new CSRF
    end
```

### Concurrent refreshes

`SELECT ... FOR UPDATE` serializes two requests using the same token. The first
rotates it; the second sees a revoked row and is treated as replay, which
revokes the family. The client-side provider additionally keeps a single
in-flight refresh promise, so normal browser usage does not create this race.

### Consequences by design

- Logout revokes the session immediately; the still-valid access token is
  rejected because every request checks the session row.
- Logout-all revokes every non-revoked session for the user.
- An organization switch updates the session; old access tokens (with the old
  `org` claim) are rejected and the client receives a replacement.

---

## 3. Cookie configuration

| Setting | Default | Production guidance |
| --- | --- | --- |
| `REFRESH_COOKIE_NAME` | `salespilot_refresh` | Keep |
| `REFRESH_COOKIE_PATH` | `/api/v1/auth` | Limits exposure to auth routes |
| `REFRESH_COOKIE_SECURE` | `false` | Must be `true` in staging/production (validated) |
| `REFRESH_COOKIE_SAMESITE` | `lax` | `none` requires `secure=true` |
| CSRF cookie path | `/` | Readable by JS for double-submit |

In local development, open the app and API through the **same hostname**
(`localhost` for both) so `SameSite=Lax` cookies are sent. `localhost:3000` and
`127.0.0.1:8000` are different sites; mixing them blocks the refresh cookie.

---

## 4. CSRF protection

- Double-submit: the CSRF cookie (readable) must equal the `X-CSRF-Token` header.
- Required on `/auth/refresh` only; other state-changing endpoints use the
  Bearer header, which browsers do not attach automatically.
- Tokens are compared with `secrets.compare_digest`.
- A missing or mismatched token returns 403 with a generic message.

The frontend reads the cookie on startup and can call `POST /auth/csrf` to
obtain one if it is missing.

---

## 5. Rate limiting

| Scope | Default | Window |
| --- | --- | --- |
| Login per normalized email | 5 | 5 minutes |
| Login per client IP | 20 | 5 minutes |
| Registration per IP | 5 | 1 hour |
| Refresh per IP | 30 | 1 minute |

Implementation: Redis `INCR` + `EXPIRE` in a single Lua script, so the counter
and TTL are atomic. Keys hash the email/IP; raw personal data never appears in
Redis keys. Limits return HTTP 429 with `Retry-After`.

**Failure mode:** if Redis is unavailable the limiter fails open and logs a
structured warning. This is a deliberate availability trade-off; readiness still
reports Redis as unavailable. Accounts are never permanently locked.

---

## 6. Audit events

| Event | Trigger |
| --- | --- |
| `user.registered` | Successful registration |
| `organization.created` | Registration creates the first organization |
| `auth.login.succeeded` / `auth.login.failed` | Login outcome |
| `auth.logout` / `auth.logout_all` | Session revocation |
| `auth.session.replay_detected` | Rotated token reused |
| `organization.selected` | Active organization changed |
| `organization.updated` | Profile change |
| `organization.member.added` / `role_changed` / `suspended` / `reactivated` / `removed` | Membership changes |
| `organization.ownership.transferred` | Ownership transfer |

Audit rows contain actor, organization, event type, target reference, request ID,
timestamp and minimal metadata. They never contain passwords, refresh tokens,
cookies or signing keys. The runtime role has `SELECT`/`INSERT` only; there is no
update or delete path. Tenant reads are RLS-scoped; global events (failed login
without a known organization) are written with a NULL organization and are
invisible to tenant contexts by design.

> Implementation note: PostgreSQL applies the SELECT policy to
> `INSERT ... RETURNING`. The audit repository supplies `created_at` explicitly
> so the ORM does not emit `RETURNING`, which would otherwise fail for global
> events under RLS.

---

## 7. Frontend handling

- Access token kept in React state/ref; never `localStorage`, `sessionStorage` or
  IndexedDB.
- Refresh token never readable by JavaScript.
- On reload, the provider calls `/auth/refresh` with the CSRF cookie to restore
  the session; failures are treated as signed out.
- A single in-flight refresh promise prevents parallel rotations.
- Access tokens are refreshed proactively shortly before expiry.
- Every login/refresh response replaces the in-memory token.

---

## 8. Limitations

- HS256 shared-secret signing. Multi-region deployments should move to asymmetric
  keys or a managed signer without changing the claim contract.
- No MFA yet.
- No device/session management UI beyond logout-all.
- Rate limiting fails open when Redis is down.
- Audit records are append-only from the application role, but a database
  superuser can still alter them; true tamper-evidence (WORM storage, hashing
  chains) is future work.
