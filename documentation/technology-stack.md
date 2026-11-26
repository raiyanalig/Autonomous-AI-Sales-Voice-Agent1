# Technology Stack — SalesPilot AI

## Implemented in Module 1

### Frontend
- **React 19**: Component-based UI library for building interactive state-driven interfaces.
- **Vite 6**: Fast development server with Hot Module Replacement (HMR) and optimized Rollup production builds.
- **Tailwind CSS v4 (`@tailwindcss/vite`)**: Utility-first styling framework for rapid, responsive enterprise SaaS UI design.
- **React Router v7**: Client-side routing for dashboard, diagnostics, and planned module views.
- **Lucide React**: Lightweight, consistent vector iconography.

### Backend
- **Python 3.14**: Modern typed Python runtime.
- **FastAPI**: High-performance ASGI web framework with automatic OpenAPI/Swagger documentation.
- **Pydantic & Pydantic Settings**: Strict schema validation and `.env`-backed configuration management.
- **Uvicorn**: Lightning-fast ASGI server for running FastAPI.
- **Pytest & HTTPX**: Automated API testing using FastAPI's `TestClient`.

---

## Planned for Later Modules (Not Implemented in Module 1)

### Database & Storage
- **PostgreSQL**: Relational database for leads, calls, appointments, and users.
- **SQLAlchemy**: Python ORM and database session/migration management.
- **pgvector**: PostgreSQL extension for storing and querying vector embeddings.

### AI & Voice Stack
- **Gemini / OpenAI API**: Foundation models for reasoning, qualification, and tool calling.
- **RAG (Retrieval-Augmented Generation)**: Grounding AI responses in company knowledge bases.
- **STT (Speech-to-Text) & TTS (Text-to-Speech)**: Real-time voice conversation pipeline.
