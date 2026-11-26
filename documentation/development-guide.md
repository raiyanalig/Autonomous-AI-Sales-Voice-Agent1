# Development Guide — SalesPilot AI (Module 1)

## Prerequisites

- **Node.js** 20+ (tested on v24.15.0) and **npm**
- **Python** 3.11+ (tested on 3.14.5)
- **uv** (optional, faster Python env manager) or standard `venv` + `pip`

---

## 1. Environment Setup

Copy the example environment file at the project root:

```bash
cp .env.example .env
```

Default values work out of the box for local development (`http://localhost:8000` for FastAPI, `http://localhost:5173` for Vite).

---

## 2. Backend Setup & Execution

```bash
cd backend

# Create and activate virtual environment (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Run FastAPI development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Verify backend endpoints:
- Health Check: `http://localhost:8000/api/v1/health`
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

Run backend tests:
```bash
pytest -v
```

---

## 3. Frontend Setup & Execution

```bash
cd frontend

# Install dependencies
npm install

# Start Vite development server
npm run dev
```

Open `http://localhost:5173` in your browser.

Build production bundle:
```bash
npm run build
```

---

## 4. Troubleshooting Common Errors

- **Frontend shows "API Disconnected"**: Ensure the FastAPI server is running on port `8000` and `VITE_API_BASE_URL` matches `http://localhost:8000`.
- **CORS error in browser console**: Verify `CORS_ORIGINS` in `.env` includes `http://localhost:5173` (no trailing slash).
- **Port already in use (`8000` or `5173`)**: Stop conflicting local processes or change `BACKEND_PORT` / Vite `--port` and update `VITE_API_BASE_URL` and `CORS_ORIGINS` accordingly.
- **ModuleNotFoundError in Python**: Confirm your `.venv` is activated before running `uvicorn` or `pytest`.
