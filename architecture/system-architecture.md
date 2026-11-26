# SalesPilot AI — System Architecture

## 1. Architectural Overview

SalesPilot AI is designed as a modular, decoupled SaaS platform following a layered client-server architecture:

1. **Client Layer (`frontend/`)**: A Single Page Application (SPA) built with React, Vite, Tailwind CSS, and React Router. It handles user interaction, dashboard visualization, and API communication via a centralized HTTP client.
2. **API Gateway & Application Layer (`backend/`)**: A Python FastAPI service exposing versioned REST endpoints (`/api/v1/...`), Swagger/OpenAPI documentation, CORS middleware, structured logging, Pydantic schema validation, and centralized exception handling.
3. **Orchestration & AI Layer (Future Modules)**: An autonomous AI Sales Agent integrating LLM reasoning (Gemini or OpenAI), Retrieval-Augmented Generation (RAG), semantic memory, and voice pipelines (STT/TTS).
4. **Data & Vector Persistence Layer (Future Modules)**: PostgreSQL with SQLAlchemy ORM for transactional CRM data (leads, calls, appointments) and `pgvector` for semantic document and conversation embeddings.

---

## 2. Module 1 Scope vs. Future Modules

> **Important:** We are currently at **Module 1 (Project Architecture and Initial Setup)**. Components marked *Planned* below are intentionally excluded from code implementation in this module and will be added incrementally.

| Layer / Component | Status in Module 1 | Target Module |
|---|---|---|
| React + Vite + Tailwind CSS Dashboard Shell | **Implemented** | Module 1 |
| React Router Navigation & Reusable UI Components | **Implemented** | Module 1 |
| Central Frontend API Client & Health Integration | **Implemented** | Module 1 |
| Modular FastAPI App (`core`, `api`, `services`, `schemas`, `tests`) | **Implemented** | Module 1 |
| `GET /api/v1/health` Endpoint & Pytest Suite | **Implemented** | Module 1 |
| PostgreSQL + SQLAlchemy ORM & Migrations | *Planned (directory placeholder only)* | Module 2+ |
| CRM Lead, Call & Appointment Persistence | *Planned* | Module 2+ |
| AI Sales Agent (Gemini / OpenAI) | *Planned* | Module 3+ |
| RAG Pipeline & `pgvector` Memory | *Planned* | Module 3+ |
| Speech-to-Text (STT) & Text-to-Speech (TTS) Voice Loop | *Planned* | Module 4+ |

---

## 3. Backend Layering & Separation of Concerns

Inside `backend/app/`:

- **`main.py`**: Application factory creating the FastAPI instance, configuring CORS, lifespan logging, exception handlers, and mounting versioned routers.
- **`core/`**: Cross-cutting concerns (`config.py` with Pydantic Settings, `logging.py`, `exceptions.py`).
- **`api/v1/`**: Thin HTTP route handlers responsible only for routing, status codes, and OpenAPI metadata.
- **`schemas/`**: Pydantic models defining strict request/response contracts (`HealthResponse`, `ErrorResponse`).
- **`services/`**: Pure business logic decoupled from HTTP transport (`health_service.py`).
- **`database/`**: Reserved boundary for SQLAlchemy engine, session lifecycle, and repository integrations in future modules.

---

## 4. Frontend Layering & Separation of Concerns

Inside `frontend/src/`:

- **`services/`**: `apiClient.js` handles timeouts, `AbortController`, base URL resolution, and structured `ApiError` normalization; `healthService.js` wraps domain endpoints.
- **`hooks/`**: `useBackendHealth.js` manages asynchronous lifecycle state (`checking`, `connected`, `error`) cleanly outside presentation components.
- **`components/ui/`**: Stateless, reusable UI primitives (`Card`, `MetricCard`, `StatusBadge`, `Button`).
- **`components/layout/`**: Persistent application shell (`AppLayout`, `Sidebar`, `Header`).
- **`pages/`**: Route-level views (`DashboardPage`, `SystemStatusPage`, `PlannedModulePage`).
