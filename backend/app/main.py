"""FastAPI application entrypoint."""

from __future__ import annotations

import time
import uuid
from contextvars import ContextVar
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mangum import Mangum

from app.config import get_settings
from app.dependencies import ChatAgentDep, SettingsDep
from app.logging_config import configure_logging, get_logger
from app.models import ChatRequest, ChatResponse, HealthResponse, PublicConfigResponse

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="")
logger = get_logger(__name__)

# Settings are validated at import/startup for non-test runs.
try:
    _startup_settings = get_settings()
    configure_logging(_startup_settings.log_level)
except Exception as exc:  # pragma: no cover - surfaced clearly at process start
    configure_logging("INFO")
    logger.error("Configuration error: %s", exc)
    raise


app = FastAPI(
    title="Strands Chat Backend",
    version="0.1.0",
    docs_url="/docs",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_startup_settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Request-ID"],
)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next: Any) -> Response:
    """Attach request ID and structured timing logs."""
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    token = request_id_ctx.set(request_id)
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            "request completed",
            extra={
                "request_id": request_id,
                "endpoint": request.url.path,
                "duration_ms": duration_ms,
                "status": status_code,
            },
        )
        request_id_ctx.reset(token)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Return sanitized validation errors."""
    del request
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Invalid request",
            "errors": [
                {"loc": err.get("loc"), "msg": err.get("msg")}
                for err in exc.errors()
            ],
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Never expose raw exception details to clients."""
    del exc
    logger.exception(
        "Unhandled error",
        extra={
            "request_id": request_id_ctx.get(),
            "endpoint": request.url.path,
        },
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected error occurred."},
    )


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness probe."""
    return HealthResponse()


@app.get("/api/config", response_model=PublicConfigResponse)
def public_config(settings: SettingsDep) -> PublicConfigResponse:
    """Return non-sensitive configuration for the UI."""
    payload = settings.public_config()
    return PublicConfigResponse(**payload)


@app.post("/api/chat", response_model=ChatResponse)
def chat(body: ChatRequest, agent: ChatAgentDep) -> ChatResponse:
    """Run one agent turn for the given user message.

    Sessions are identified by UUID for client continuity only. This MVP does
    not persist conversation history between requests.
    """
    session_id = body.session_id or str(uuid.uuid4())
    if not body.message:
        raise HTTPException(status_code=422, detail="message must not be empty")

    result = agent.chat(body.message, session_id=session_id)
    return ChatResponse(
        answer=result.answer,
        session_id=session_id,
        tool_executions=result.tool_executions,
    )


# AWS Lambda handler (Mangum adapts ASGI → Lambda events).
# Chosen over Lambda Web Adapter because it keeps a single Python image,
# avoids an extra sidecar process, and is straightforward for FastAPI.
handler = Mangum(app, lifespan="off")
