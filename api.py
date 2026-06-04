"""FDAM ML Studio — FastAPI server entrypoint.

This is the convenience launcher for local development. Production should
invoke uvicorn directly:

    uvicorn src.api.main:app --host 0.0.0.0 --port 8000

For development with hot-reload, run either:

    uvicorn src.api.main:app --reload
    # or
    python api.py
"""
from __future__ import annotations

from src.api.main import app  # re-export so ``uvicorn api:app`` also works

__all__ = ["app"]


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
