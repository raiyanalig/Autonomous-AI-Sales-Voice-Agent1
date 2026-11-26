"""Root ASGI entrypoint for running the backend with `uvicorn main:app` or `python main.py`."""

import uvicorn

from app.core.config import settings
from app.main import app

__all__ = ["app"]

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.BACKEND_HOST,
        port=settings.BACKEND_PORT,
        reload=settings.DEBUG,
    )
