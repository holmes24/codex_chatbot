from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.rag.pipeline import get_kb

log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    s = get_settings()
    kb = get_kb()
    if kb.count() == 0:
        log.info("Knowledge base empty - ingesting %s", s.knowledge_base_dir)
        log.info("Ingest report: %s", kb.ingest_directory())
    log.info("Started: department_api=%s llm=%s qdrant=%s embedder=%s chunks=%d", "mock" if s.is_mock else "live",
             "openai" if s.llm_enabled else "rules", kb.qdrant_mode, kb.embedder.name, kb.count())
    yield


app = FastAPI(title="West Bengal Citizen Assistant API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
                   allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])
app.include_router(router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    log.info("%s %s -> %d (%.0f ms)", request.method, request.url.path, response.status_code, (time.time() - start) * 1000)
    return response


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong. Please try again."})


@app.get("/health")
async def health() -> dict:
    s = get_settings()
    kb = get_kb()
    return {"status": "ok", "department_api": "mock" if s.is_mock else "live",
            "department_urls": {"reward": s.reward_url, "grievance": s.grievance_url}, "llm": "openai" if s.llm_enabled else "rules (no OPENAI_API_KEY)",
            "rag": {"qdrant": kb.qdrant_mode, "collection": kb.collection, "chunks": kb.count(), "embedder": kb.embedder.name},
            "department_api_key_configured": bool(s.reward_api_key or s.grievance_api_key),
            "reward_api_key_configured": bool(s.reward_api_key),
            "grievance_api_key_configured": bool(s.grievance_api_key), "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
