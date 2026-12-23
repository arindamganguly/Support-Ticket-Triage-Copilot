import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    admin,
    agent,
    analytics,
    audit,
    auth,
    evaluation,
    feedback,
    health,
    knowledge,
    multilingual,
    notifications,
    sla,
    tickets,
    triage,
)
from app.core.config import get_settings
from app.db.session import get_session_factory
from app.tasks.sla_checker import sla_checker_loop


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        stop_event = asyncio.Event()
        checker_task: asyncio.Task[None] | None = None
        if settings.sla_checker_enabled:
            session_factory = get_session_factory(settings.sqlalchemy_database_url)
            checker_task = asyncio.create_task(
                sla_checker_loop(
                    session_factory,
                    interval_seconds=settings.sla_check_interval_seconds,
                    stop_event=stop_event,
                )
            )
        try:
            yield
        finally:
            stop_event.set()
            if checker_task is not None:
                checker_task.cancel()
                try:
                    await checker_task
                except asyncio.CancelledError:
                    pass

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="AI-assisted support ticket triage and draft reply API.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
        expose_headers=[
            "Content-Disposition",
            "X-Report-Generated-At",
            "X-Report-Period-Start",
            "X-Report-Period-End",
            "X-Report-Row-Limit",
        ],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = [
            {
                "field": ".".join(str(part) for part in err.get("loc", [])),
                "message": err.get("msg", "Invalid input."),
            }
            for err in exc.errors()
        ]
        first_message = errors[0]["message"] if errors else "Request validation failed."
        return JSONResponse(
            status_code=422,
            content={
                "error_type": "validation_error",
                "detail": first_message,
                "errors": errors,
            },
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
        detail_value = exc.detail if isinstance(exc.detail, (dict, list)) else str(exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error_type": "http_error",
                "detail": detail_value,
            },
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={
                "error_type": "internal_error",
                "detail": "An unexpected server error occurred.",
            },
        )

    api_prefix = "/api/v1"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(admin.router, prefix=api_prefix)
    app.include_router(agent.router, prefix=api_prefix)
    app.include_router(analytics.router, prefix=api_prefix)
    app.include_router(knowledge.router, prefix=api_prefix)
    app.include_router(multilingual.router, prefix=api_prefix)
    app.include_router(feedback.router, prefix=api_prefix)
    app.include_router(audit.router, prefix=api_prefix)
    app.include_router(sla.router, prefix=api_prefix)
    app.include_router(notifications.router, prefix=api_prefix)
    app.include_router(triage.router, prefix=api_prefix)
    app.include_router(tickets.router, prefix=api_prefix)
    app.include_router(evaluation.router, prefix=api_prefix)

    return app


app = create_app()
