# Repository Conventions

| Field | Value |
| --- | --- |
| Document | Repository conventions |
| Scope | Naming, structure, environment files, documentation placement |
| Stage | C1.1 (repository initialization only) |
| Status | Active until revised by an architecture decision |

This document defines how the SalesPilot AI monorepo is organized. It does not define product behaviour or system architecture. Architecture decisions belong in `docs/decisions/`.

---

## 1. Top-level layout

| Path | Purpose | Language |
| --- | --- | --- |
| `apps/api` | FastAPI control-plane service | Python |
| `apps/web` | Next.js dashboard and browser voice client | TypeScript |
| `apps/voice-agent` | LiveKit Agents voice worker | Python |
| `packages/contracts` | Shared, versioned API and event contracts | Language-neutral |
| `infra/docker` | Dockerfiles and container build assets | YAML / Dockerfile |
| `infra/livekit` | LiveKit and SIP configuration | YAML / JSON |
| `infra/aws` | AWS deployment and infrastructure assets | IaC |
| `docs/product` | Product definition, personas, journeys | Markdown |
| `docs/architecture` | Design notes, diagrams, ADRs | Markdown |
| `docs/development` | Developer workflow and conventions | Markdown |
| `docs/decisions` | Decision records with context and trade-offs | Markdown |
| `scripts` | Developer and maintenance scripts | Shell / PowerShell |
| `tests/integration` | Cross-service integration tests | Any |
| `tests/e2e` | End-to-end product tests | Any |

**Application separation.** Each application in `apps/` is independently runnable and owns its own dependencies. No application imports another application's source directly; shared behaviour belongs in `packages/` or is expressed as a contract.

**No premature nesting.** Directories are created empty at this stage. Subdirectories are added when the first real file needs them, not in advance.

Empty directories carry a `.gitkeep` file so the structure survives a clone. `.gitkeep` files are placeholders and are removed when a directory gains real content.

---

## 2. Naming conventions

| Kind | Convention | Example |
| --- | --- | --- |
| Directories | lowercase, hyphen-separated | `voice-agent`, `tests/integration` |
| Python modules and packages | `snake_case` | `lead_scoring.py` |
| Python classes | `PascalCase` | `QualificationService` |
| TypeScript files | `kebab-case` for modules, `PascalCase.tsx` for components | `api-client.ts`, `LeadBrief.tsx` |
| Environment variables | `UPPER_SNAKE_CASE` | `DATABASE_URL` |
| Documentation files | `kebab-case.md` | `user-journeys.md` |
| Decision records | `ADR-NNN-short-title.md` | `ADR-001-livekit-for-media.md` |
| Branches | `<type>/<short-description>` | `feat/crm-webhooks`, `fix/booking-timezone` |
| Commits | imperative subject, under 72 characters | `Add repository skeleton` |

Prefixes used for branches and commit types: `feat`, `fix`, `chore`, `docs`, `refactor`, `test`, `infra`.

---

## 3. Shared package conventions

`packages/contracts` is the single place where cross-application contracts live: request and response shapes, event names, enum values, and version identifiers.

- Contracts contain **no business logic** and **no runtime dependencies** on an application.
- Contracts are versioned; a breaking change requires a new version, not an in-place mutation.
- `apps/api` and `apps/web` consume the contract; neither is the source of truth for the other.
- Generate language-specific types from the contract where practical rather than hand-copying them.

Additional packages are added only when a second consumer exists. A helper used by one application stays inside that application.

---

## 4. Documentation placement

| Content | Location |
| --- | --- |
| Product vision, personas, journeys | `docs/product/` |
| System design, diagrams, ADRs | `docs/architecture/` |
| Setup, workflow, conventions | `docs/development/` |
| Recorded decisions with alternatives and trade-offs | `docs/decisions/` |

Rules:

- One topic per document; a document has a single owner-relevant purpose.
- Product decisions are not edited inside development or architecture documents.
- A decision that changes a previously approved product decision is written as a decision record first, then reflected in the product document in a separate, reviewable change.
- Documentation is written in the same pull request as the change it describes.

---

## 5. Environment-file conventions

| File | Committed | Purpose |
| --- | --- | --- |
| `.env.example` | Yes | Documented placeholder configuration, safe to share |
| `.env` | No | Local developer values |
| `.env.<environment>` | No | Environment-specific runtime values |
| Secrets in a manager | No | Production credentials |

Rules:

- `.env.example` is the only environment file in version control and must contain placeholders, never real credentials.
- Every variable in `.env.example` carries a comment or a self-explanatory name.
- Browser-exposed values are prefixed `NEXT_PUBLIC_` and must never contain secrets.
- Adding a variable means updating `.env.example` in the same change.
- Provider selection defaults to `mock`; a real provider is an explicit configuration, never a silent default.

---

## 6. Git-friendly structure

- `.gitignore` covers Python, Node.js, virtual environments, environment files, build output, logs, coverage, IDE files, temporary files, local infrastructure state, and Terraform state.
- Committed files use LF line endings, enforced by `.editorconfig`.
- Do not commit generated files, local data volumes, recordings, or customer data.
- Keep changes scoped to one concern per commit.
- Do not rewrite published history.

---

## 7. Known discrepancy to resolve (not resolved here)

The existing `README.md` §20 proposes a slightly different target structure:

| README proposal | Current repository (C1.1 instruction) |
| --- | --- |
| `services/api`, `services/voice-agent`, `services/worker` | `apps/api`, `apps/voice-agent` (no worker yet) |
| `docs/architecture/adr/` | `docs/decisions/` |
| `docs/api/`, `docs/security/`, `docs/evaluation/` | Not created yet |
| `infra/compose/`, `infra/migrations/`, `infra/deployment/` | `infra/docker`, `infra/livekit`, `infra/aws` |

`README.md` has been preserved unchanged. The repository follows the C1.1 instruction. Converging the README, the conventions, and the created structure is a decision for a later module and must be made explicitly rather than by silent edits.

---

## 8. What this stage does not contain

No FastAPI application, Next.js application, voice-agent code, database models, migrations, authentication, CRM integration, AI pipelines, or APIs. Those arrive in later modules against this structure.
