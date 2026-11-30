"""FastAPI application entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse

from app.config import settings
from app.db import engine
from app.models import Base
from app.observability import ObservabilityMiddleware, metrics
from app.routers import appointments, availability, reference

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Create tables if missing (see README for the idempotent seed command).
    Base.metadata.create_all(bind=engine)
    if settings.auto_seed:
        from app.seed import seed

        seed()
    yield


app = FastAPI(
    title="Unified Service Scheduler",
    version="1.0.0",
    description=(
        "REST API for resource-constrained service appointment booking: "
        "checks ServiceBay and qualified-Technician availability for the full "
        "service duration before confirming a persistent appointment."
    ),
    lifespan=lifespan,
)

app.add_middleware(ObservabilityMiddleware)

app.include_router(reference.router)
app.include_router(availability.router)
app.include_router(appointments.router)


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.service_name}


@app.get("/metrics", tags=["ops"], response_class=PlainTextResponse)
def get_metrics() -> str:
    return metrics.render_prometheus()


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    return {
        "service": settings.service_name,
        "docs": "/docs",
        "openapi": "/openapi.json",
        "health": "/health",
    }
