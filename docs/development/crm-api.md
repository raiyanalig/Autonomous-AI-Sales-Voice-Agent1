# CRM API

All endpoints are under `/api/v1` and require a Bearer access token from the
authentication flow. The active organization comes from the selected membership
in that token; no endpoint accepts an organization id.

## Permissions

| Capability | Owner | Admin | Manager | Representative |
| --- | --- | --- | --- | --- |
| Read companies, contacts, leads, activities, overview | yes | yes | yes | yes |
| Create/update companies, contacts, leads, activities | yes | yes | yes | yes, own leads |
| Archive a lead | yes | yes | yes | yes, own leads |
| Assign/unassign a lead (`sales:assign`) | yes | yes | yes | no |
| Hard delete (`sales:delete`) | yes | yes | yes | no |

Representative visibility is enforced in the service layer in addition to RLS:

- lead list is filtered to `assigned_membership_id = actor membership`;
- lead detail, updates, stage changes, archiving and activities return **403**
  for leads assigned to someone else;
- contact and company lists remain organization-wide because they are reference
  data; representatives can still not see other tenants.

## Endpoints

### Companies

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/companies?q=&limit=&offset=` | Paginated list with name/industry search |
| POST | `/companies` | Create |
| GET | `/companies/{id}` | Detail |
| PATCH | `/companies/{id}` | Update name/website/industry |
| DELETE | `/companies/{id}` | Delete (`sales:delete`) |

### Contacts

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/contacts?q=&limit=&offset=` | Search name/email/title/company |
| POST | `/contacts` | Create, optional company and preferred language |
| GET | `/contacts/{id}` | Detail with `company_name` |
| PATCH | `/contacts/{id}` | Update |
| DELETE | `/contacts/{id}` | Delete; **409** if leads reference it |

### Leads

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/leads?q=&stage=&include_archived=&limit=&offset=` | List |
| POST | `/leads` | Create |
| GET | `/leads/{id}` | Detail with contact, company and assignee names |
| PATCH | `/leads/{id}` | Edit title, contact, company, source, priority, value |
| PATCH | `/leads/{id}/stage` | Change stage |
| PATCH | `/leads/{id}/assignment` | Assign or unassign (`sales:assign`) |
| POST | `/leads/{id}/archive` | Archive |
| DELETE | `/leads/{id}` | Hard delete (`sales:delete`) |
| GET | `/leads/{id}/activities` | Timeline, newest first |
| POST | `/leads/{id}/activities` | Add an activity |

### Dashboard helpers

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/crm/overview` | Real counts, pipeline values, stage summary, recent activity |
| GET | `/crm/pipeline` | Fixed stages with labels and order |

## Pagination and search

Lists return:

```json
{
  "items": [],
  "total": 42,
  "limit": 25,
  "offset": 0
}
```

`limit` is 1–100 (default 25), `offset` is >= 0. `q` searches lead title,
contact name and company name; company searches name/industry; contact searches
name/email/job title/company. Lists are ordered deterministically (leads newest
first, companies/contacts by name).

## Example: create the first lead

```http
POST /api/v1/leads
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "contact_id": "6f0f...",
  "company_id": "a12e...",
  "title": "Acme analytics demo",
  "source": "website",
  "priority": "high",
  "stage": "new",
  "estimated_value": 12000
}
```

`201 Created` returns the lead with joined `contact_name`, `company_name`,
`assignee_name` and `archived_at`. A representative creating a lead is assigned
to it automatically; a manager may set `assigned_membership_id`.

## Errors

| Status | Meaning |
| --- | --- |
| 401 | Missing/expired access token |
| 403 | Role or representative ownership restriction |
| 404 | Record not found, including cross-tenant ids hidden by RLS |
| 409 | Archived lead mutation, contact still used by leads |
| 422 | Invalid payload or related record from another organization |

Errors use the shared envelope `{"error": {"code", "message", "request_id"}}`.

## Frontend usage

The typed client lives in `apps/web/src/lib/api/crm.ts`; pages are under
`src/app/(dashboard)/leads`, `pipeline`, `companies` and `contacts`. The
dashboard overview calls `/crm/overview` and displays only database values — no
fake analytics or AI scores.

Recommended first-run flow:

1. Create a company.
2. Create a contact (optionally linked to the company).
3. Create a lead (requires the contact).
4. Open the lead to change its stage, assign an owner and add activities.

Limitations in this phase: the pipeline board loads up to 100 active leads, has
no drag-and-drop, and there is no lead unarchive endpoint. The board is still a
stage selector per card.

## Tests

```bash
cd apps/api
DATABASE_URL=... MIGRATION_DATABASE_URL=... REDIS_URL=... uv run pytest
```

`tests/integration/test_crm_api.py` covers CRUD, search/pagination, assignment,
stage changes, activities, validation, RBAC and cross-tenant access against real
PostgreSQL RLS.
