"""DataSnap – FastAPI entry point.

Run with:  python -m backend.main
Serves the API on http://localhost:8000 and the frontend prototype at /.
"""
from __future__ import annotations

import logging
import uvicorn
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(name)-30s  %(levelname)-8s  %(message)s")
logger = logging.getLogger("datasnap")

app = FastAPI(
    title="DataSnap",
    description="AI copilot that auto-fills web forms from structured profiles.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Health check ──────────────────────────────────────────────────────
@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


# ── Serve frontend prototype ─────────────────────────────────────────
_frontend_dir = Path(__file__).resolve().parent.parent / "frontend" / "prototype"
if _frontend_dir.is_dir():
    app.mount("/", StaticFiles(directory=str(_frontend_dir), html=True), name="frontend")
    logger.info("Serving frontend from %s", _frontend_dir)


# ── Main ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
