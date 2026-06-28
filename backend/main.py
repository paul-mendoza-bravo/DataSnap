"""DataSnap – FastAPI entry point.

Run with:  python -m backend.main
Serves the API on http://localhost:8000 and the frontend prototype at /.
"""
from __future__ import annotations

import logging
import uvicorn
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(name)-30s  %(levelname)-8s  %(message)s")
logger = logging.getLogger("datasnap")


# ── App ───────────────────────────────────────────────────────────────

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    from backend.services.datasnap.browser import get_session
    await get_session().close()

app = FastAPI(
    title="DataSnap",
    description="AI copilot that auto-fills web forms from structured profiles.",
    version="0.1.0",
    lifespan=lifespan,
)

# ── CORS — restricted to local origins ────────────────────────────────

_ALLOWED_ORIGINS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "PUT", "POST", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


# ── Security headers middleware ───────────────────────────────────────

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        return response

app.add_middleware(SecurityHeadersMiddleware)


# ── Simple rate limiter for sensitive endpoints ───────────────────────

import time
from collections import defaultdict

_rate_store: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT = 10       # max requests
_RATE_WINDOW = 60.0    # per 60 seconds

@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/settings/test"):
        client = request.client.host if request.client else "unknown"
        now = time.time()
        window = [t for t in _rate_store[client] if now - t < _RATE_WINDOW]
        if len(window) >= _RATE_LIMIT:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Try again in a minute."},
            )
        window.append(now)
        _rate_store[client] = window
    return await call_next(request)


# ── Routers ───────────────────────────────────────────────────────────

from backend.routers.settings import router as settings_router
from backend.routers.records import router as records_router
from backend.routers.autofill import router as autofill_router
app.include_router(settings_router)
app.include_router(records_router)
app.include_router(autofill_router)

# Optional provider-directory plugin. Present only when the local provider
# files exist; the app runs fine without them.
try:
    from backend.routers.providers import router as providers_router
    app.include_router(providers_router)
    logger.info("Provider directory plugin loaded.")
except ImportError:
    logger.info("Provider directory plugin not present — skipping.")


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
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=False)
