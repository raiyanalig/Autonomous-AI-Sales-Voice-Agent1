# Authorization and RBAC

| Field | Value |
| --- | --- |
| Document | Roles, permissions and membership rules |
| Scope | `apps/api` organization authorization |
| Stage | Phase 4 |
| Status | Implemented and integration-tested |

---

## 1. Principles

1. **Permissions, not role strings, gate routes.** Code asks for
   `members:create`, never `role == "admin"`.
2. **The backend decides.** Frontend navigation uses a copy of the matrix only to
   hide controls; every protected operation is re-checked server-side.
3. **Current state wins.** Roles come from the membership row read on every
   request, not from the JWT.
4. **Least privilege.** A representative cannot read members; a manager cannot
   change settings; only an owner can transfer ownership.
5. **Relationship rules are separate.** "Admins cannot modify owners" and "keep
   at least one active owner" are service rules on top of permissions.

---

## 2. Roles

| Role | Intent |
| --- | --- |
| **Owner** | Full organization control, including ownership transfer and removing members |
| **Admin** | Workspace and membership management, except ownership transfer and touching owners |
| **Manager** | Sales operations, analytics and member visibility; no settings or member writes |
| **Representative** | Assigned sales work and calls; no member or settings access |

Platform administration is a separate `is_platform_admin` flag on the user. It
is not a tenant role and cannot be granted through organization endpoints.

---

## 3. Permission matrix

| Permission | Owner | Admin | Manager | Representative |
| --- | :---: | :---: | :---: | :---: |
| `organization:read` | ✓ | ✓ | ✓ | ✓ |
| `organization:update` | ✓ | ✓ | — | — |
| `members:read` | ✓ | ✓ | ✓ | — |
| `members:create` | ✓ | ✓ | — | — |
| `members:update` | ✓ | ✓ | — | — |
| `members:remove` | ✓ | ✓ | — | — |
| `members:manage_roles` | ✓ | ✓ | — | — |
| `sales:read` | ✓ | ✓ | ✓ | ✓ |
| `sales:update` | ✓ | ✓ | ✓ | ✓ |
| `calls:read` | ✓ | ✓ | ✓ | ✓ |
| `calls:takeover` | ✓ | ✓ | ✓ | ✓ |
| `analytics:read` | ✓ | ✓ | ✓ | — |
| `settings:manage` | ✓ | ✓ | — | — |
| `ownership:transfer` | ✓ | — | — | — |

Source of truth: `app/core/permissions.py` and `app/core/rbac.py`. Unit tests
assert the complete matrix so accidental widening fails review.

---

## 4. Membership relationship rules

| Rule | Enforced in |
| --- | --- |
| An admin cannot modify or remove an owner | `can_manage_member` |
| Only an owner can grant or revoke the owner role | `assignable_roles` |
| The last active owner cannot be removed, suspended or demoted | `_guard_last_owner` |
| Ownership transfer requires an active target and demotes the actor to admin | `transfer_ownership` |
| A suspended membership cannot access tenant routes | `get_organization_context` |
| A user appears at most once per organization | unique constraint |
| Adding a member requires an existing registered user | `add_member` (email lookup) |

---

## 5. Enforcement flow

```mermaid
flowchart TD
    R[Route declares require_permission X] --> C[get_organization_context]
    C --> T[Verify JWT + session]
    T --> M[Load membership under user context]
    M --> E{Active membership?}
    E -->|no| F403[403]
    E -->|yes| S[Set tenant context]
    S --> P{role has permission X?}
    P -->|no| F403
    P -->|yes| H[Handler executes]
    H --> Q[Optional service rules: last owner, admin vs owner]
    Q -->|violated| C409[409 Conflict]
    Q -->|ok| OK[200/201/204]
```

`require_permission(permission)` is a dependency factory. Routes stay thin and
declare intent; services contain the relationship rules that a permission alone
cannot express.

---

## 6. Organization endpoints

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/api/v1/organizations/current` | `organization:read` |
| PATCH | `/api/v1/organizations/current` | `organization:update` |
| GET | `/api/v1/organizations/current/members` | `members:read` |
| POST | `/api/v1/organizations/current/members` | `members:create` |
| PATCH | `/api/v1/organizations/current/members/{id}` | `members:update` |
| DELETE | `/api/v1/organizations/current/members/{id}` | `members:remove` |
| POST | `/api/v1/organizations/current/ownership/transfer?membership_id=` | `ownership:transfer` |

The active organization is always taken from the verified session, never from a
client header or request body.

---

## 7. Adding members (current scope)

1. Owner/admin submits a registered user's email and a role.
2. The user is looked up by normalized email; unknown emails return 404.
3. The role must be assignable by the actor.
4. A unique `(user_id, organization_id)` row is created and audited.

Email invitations, invite tokens and pending memberships are deliberately
deferred until an email delivery provider exists.
