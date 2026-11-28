# Authentication Architecture

| Field | Value |
| --- | --- |
| Document | Identity, access tokens and session lifecycle |
| Scope | `apps/api` authentication |
| Stage | Phase 4 |
| Status | Implemented and integration-tested |

---

## 1. Overview

SalesPilot AI uses a global identity (`users`) plus organization memberships.
A user authenticates once and can belong to several organizations; the active
organization is a property of the server-side session, not of the client.

| Concern | Decision |
| --- | --- |
| Password hashing | Argon2id via `pwdlib` (no custom cryptography) |
| Access token | Short-lived HS256 JWT (15 min default) |
| Refresh token | Opaque 48-byte URL-safe random value; SHA-256 hash stored in PostgreSQL |
| Browser storage | Access token in memory only; refresh token in an HttpOnly cookie |
| Session validation | JWT **plus** a live server-side session row on every request |
| Authorization | Current membership + permission matrix, never JWT claims |
| Tenant isolation | Transaction-local PostgreSQL `app.current_tenant_id` + RLS |

---

## 2. Identity model

```
users (global)                 organizations (tenant boundary)
  id, email,                   id, name, slug, status
  normalized_email (unique),
  password_hash, is_active,
  is_platform_admin, ...
        │                              │
        └──── organization_memberships ─┘
                user_id, organization_id (unique pair)
                role: owner | admin | manager | representative
                status: active | suspended
```

- `users` has no tenant column and no RLS: it is a global identity table.
- `organization_memberships` is tenant-owned and RLS-protected, with one narrow
  self-read policy so a user can list only their own memberships across
  organizations.
- `auth_sessions` is global, keyed by the hashed refresh token and user id.
- `is_platform_admin` is a platform-level flag that organization owners cannot
  grant through membership endpoints.

---

## 3. JWT access tokens

| Claim | Meaning |
| --- | --- |
| `sub` | User UUID |
| `sid` | Server-side session UUID |
| `jti` | Unique token id |
| `iat`, `exp` | Issued-at and expiry (UTC epoch seconds) |
| `iss` | `salespilot-api` (configurable) |
| `aud` | `salespilot-web` (configurable) |
| `typ` | `access` (refresh JWTs are never issued) |
| `org` | Active organization UUID, omitted until one is selected |

Validation is explicit: algorithm allow-list (HS256/384/512 literal, never
`none`), signature, issuer, audience, `exp`, `iat`, required claims, token type
and UUID well-formedness. Any failure returns a generic 401.

**Roles never travel in the token.** Even if they did, the server would ignore
them: authorization is resolved from the current membership row.

### 3.1 Registration sequence

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as FastAPI
    participant D as PostgreSQL
    B->>A: POST /api/v1/auth/register
    A->>A: validate password policy, normalize email
    A->>D: BEGIN
    A->>D: INSERT user (unique normalized_email)
    A->>D: set tenant context (new organization id)
    A->>D: INSERT organization, owner membership, initial setting
    A->>D: INSERT auth_session (refresh hash, family, expiry)
    A->>D: INSERT audit events (user.registered, organization.created)
    A->>D: COMMIT (all or nothing)
    A-->>B: 201 access_token + HttpOnly refresh cookie + CSRF cookie
    A-->>B: user, active organization, memberships
```

Duplicate email fails the uniqueness constraint inside the transaction and the
whole registration rolls back; no orphan organization can survive.

### 3.2 Login sequence

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as FastAPI
    participant R as Redis
    participant D as PostgreSQL
    B->>A: POST /api/v1/auth/login
    A->>R: rate-limit by client IP and normalized email
    A->>D: SELECT user by normalized_email
    A->>A: verify Argon2id hash (dummy hash for unknown email)
    alt invalid, inactive or unknown
        A->>D: audit auth.login.failed
        A-->>B: 401 generic "Invalid email or password."
    else valid
        A->>D: touch last_login_at, INSERT auth_session
        A->>D: if exactly one active membership, set session active org
        A->>D: audit auth.login.succeeded
        A-->>B: 200 access_token + refresh cookie + memberships
    end
```

Login deliberately returns the same response for unknown email, wrong password
and suspended account, and performs a dummy verification for unknown emails to
reduce timing differences.

### 3.3 Organization selection

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as FastAPI
    participant D as PostgreSQL
    B->>A: POST /api/v1/auth/select-organization (Bearer + organization_id)
    A->>D: validate JWT + session (not revoked, org claim matches session)
    A->>D: BEGIN; set app.current_user_id
    A->>D: SELECT membership (user, organization) FOR current tenant
    alt no active membership or organization suspended
        A-->>B: 403
    else active
        A->>D: UPDATE session.active_organization_id
        A->>D: audit organization.selected
        A->>D: COMMIT
        A-->>B: new access token bound to the organization + new CSRF token
    end
```

The previous access token becomes unusable because its `org` claim no longer
matches the session's active organization; the client must replace it.

---

## 4. Authenticated request lifecycle

```mermaid
flowchart TD
    A[Authorization: Bearer token] --> B{JWT valid? alg, iss, aud, exp, claims}
    B -->|no| E401[401 Unauthorized]
    B -->|yes| C[Load auth_session by sid]
    C --> D{Revoked, expired or family expired?}
    D -->|yes| E401
    D -->|no| E[Load user; is_active?]
    E -->|no| E401
    E --> F{Token org claim equals session active org?}
    F -->|no| E401
    F -->|yes| G[Set app.current_user_id]
    G --> H[Load membership for user + active org]
    H --> I{Active membership and active organization?}
    I -->|no| E403[403 Forbidden]
    I -->|yes| J[Set app.current_tenant_id transaction-locally]
    J --> K[RLS-scoped repository queries]
    K --> L{Permission granted by current role?}
    L -->|no| E403
    L -->|yes| M[Handler executes]
```

Both checks are required: the JWT proves the token was issued by this API, and
the session row proves it has not been revoked. Logout, logout-all and replay
detection take effect immediately, even while an access token is still within
its cryptographic lifetime.

---

## 5. Password handling

- Argon2id hasher from `pwdlib`; costs are embedded in the hash.
- `verify_and_update` re-hashes a valid password if parameters changed, so cost
  can be raised without invalidating credentials.
- Policy is configuration-driven (minimum 12 characters by default, at least
  one letter and one digit).
- Passwords are never logged, never returned and never stored in plaintext.
- Malformed stored hashes fail closed.

---

## 6. API surface

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| POST | `/api/v1/auth/register` | none | User + organization + owner membership + session |
| POST | `/api/v1/auth/login` | none | Start a session |
| POST | `/api/v1/auth/refresh` | refresh cookie + CSRF | Rotate refresh token, issue new access token |
| POST | `/api/v1/auth/logout` | Bearer | Revoke current session |
| POST | `/api/v1/auth/logout-all` | Bearer | Revoke every session for the user |
| GET | `/api/v1/auth/me` | Bearer | Current user, active org, memberships |
| GET | `/api/v1/auth/me/organizations` | Bearer | Membership summaries |
| POST | `/api/v1/auth/select-organization` | Bearer | Switch active organization |
| POST | `/api/v1/auth/csrf` | none | Issue/re-issue the CSRF cookie |

Organization management lives under `/api/v1/organizations` (see
`authorization-and-rbac.md`).

---

## 7. Implemented vs deferred

| Implemented | Deferred |
| --- | --- |
| Registration, login, refresh rotation, logout, logout-all | Email delivery and verification |
| Multi-organization membership and switching | Password reset by email |
| Role-based permissions and membership management | External OAuth / SSO |
| Audit events and Redis rate limiting | MFA |
| Frontend login, registration, org selection, guards | Admin invitation emails |

`require_email_verification` exists and defaults to false because no email
provider is integrated. Production should enable a verified-email flow before
turning it on.
