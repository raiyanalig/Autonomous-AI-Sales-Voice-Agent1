# SalesPilot AI — Architecture Diagram

## End-to-End Target Architecture

The diagram below illustrates the full target flow for SalesPilot AI:

**Customer → Frontend → FastAPI → AI Agent → RAG / Memory / Business Tools → PostgreSQL**

> **Module 1 Implementation Note:**
> Currently, only **Frontend (React + Vite)** and **FastAPI (`GET /api/v1/health`)** are implemented and connected. The **AI Agent**, **STT/TTS Voice Pipeline**, **RAG / Memory / Business Tools**, and **PostgreSQL (`pgvector`)** components shown below will be implemented in later modules.

```mermaid
flowchart LR
    Customer["Customer / Sales User"]
    Frontend["Frontend<br/>React + Vite + Tailwind CSS<br/>[Implemented - Module 1]"]
    FastAPI["FastAPI Backend<br/>REST API, CORS, Pydantic<br/>[Implemented - Module 1]"]
    Agent["AI Sales Agent<br/>Gemini / OpenAI + STT / TTS<br/>[Planned - Later Modules]"]

    subgraph KnowledgeAndTools["AI Capabilities & Tools [Planned - Later Modules]"]
        RAG["RAG Knowledge Retrieval<br/>(pgvector)"]
        Memory["Conversation Memory"]
        Tools["Business Tools<br/>(Lead Qualification & Booking)"]
    end

    DB[("PostgreSQL + pgvector<br/>SQLAlchemy CRM & Vectors<br/>[Planned - Later Modules]")]

    Customer -->|"Web UI / Voice Interaction"| Frontend
    Frontend -->|"REST API (JSON over HTTP)"| FastAPI
    FastAPI -->|"Agent Orchestration (Future)"| Agent
    Agent --> RAG
    Agent --> Memory
    Agent --> Tools
    RAG --> DB
    Memory --> DB
    Tools --> DB
    FastAPI -.->|"Direct CRM CRUD (Module 2+)"| DB
```

## Module 1 Active Request Flow

In Module 1, the live verified runtime flow is:

```mermaid
sequenceDiagram
    participant Browser as React Frontend (localhost:5173)
    participant Client as apiClient.js / healthService.js
    participant API as FastAPI Backend (localhost:8000)
    participant Service as health_service.py

    Browser->>Client: Mount AppLayout / Click "Check"
    Client->>API: GET /api/v1/health
    API->>Service: get_health_status()
    Service-->>API: HealthResponse(status="healthy", application="SalesPilot AI")
    API-->>Client: 200 OK (application/json + CORS headers)
    Client-->>Browser: Update Header Badge & Dashboard Connection Card
```
