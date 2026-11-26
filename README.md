# SalesPilot AI — Autonomous AI Sales Agent & Intelligent CRM

> **Current Milestone:** Module 1 — Project Architecture and Initial Setup

SalesPilot AI is an enterprise SaaS platform being built incrementally to automate sales conversations, lead qualification, appointment booking, and CRM workflows using Generative AI and Agentic AI.

## Project Structure

```text
salespilot-ai/
├── .env.example
├── .gitignore
├── README.md
├── architecture/
│   ├── architecture-diagram.md
│   └── system-architecture.md
├── documentation/
│   ├── development-guide.md
│   ├── project-overview.md
│   └── technology-stack.md
├── backend/
│   ├── main.py
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── api/
│   │   ├── core/
│   │   ├── database/        # Placeholder for Module 2+ (PostgreSQL / SQLAlchemy)
│   │   ├── schemas/
│   │   └── services/
│   └── tests/
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.jsx
        ├── main.jsx
        ├── index.css
        ├── components/
        ├── hooks/
        ├── pages/
        └── services/
```

## Quick Start

### 1. Start the Backend (FastAPI)

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- Health endpoint: `GET http://localhost:8000/api/v1/health`
- Swagger docs: `http://localhost:8000/docs`

### 2. Start the Frontend (React + Vite + Tailwind CSS)

```bash
cd frontend
npm install
npm run dev
```

- Web dashboard: `http://localhost:5173`

## Running Tests

```bash
cd backend
pytest -v
```

```bash
cd frontend
npm run build
```

## Documentation

- [System Architecture](architecture/system-architecture.md)
- [Architecture Diagram](architecture/architecture-diagram.md)
- [Project Overview](documentation/project-overview.md)
- [Technology Stack](documentation/technology-stack.md)
- [Development Guide](documentation/development-guide.md)
