"""Observability: structured request logging and a minimal metrics registry.

Production would swap this hand-rolled registry for the official Prometheus
client and ship logs/traces to an OTel collector; the pattern (request-id
propagation, structured JSON logs, RED metrics) is identical.
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from collections import defaultdict
from collections.abc import Callable
from threading import Lock

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("service-scheduler")


class MetricsRegistry:
    """Thread-safe, dependency-free counter/histogram registry."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._counters: dict[str, int] = defaultdict(int)
        self._histograms: dict[str, list[float]] = defaultdict(list)

    def inc(self, name: str, value: int = 1) -> None:
        with self._lock:
            self._counters[name] += value

    def observe(self, name: str, value: float) -> None:
        with self._lock:
            self._histograms[name].append(value)

    def render_prometheus(self) -> str:
        with self._lock:
            lines: list[str] = []
            for name, value in sorted(self._counters.items()):
                lines.append(f"# TYPE {name} counter")
                lines.append(f"{name} {value}")
            for name, values in sorted(self._histograms.items()):
                if not values:
                    continue
                lines.append(f"# TYPE {name} summary")
                lines.append(f"{name}_count {len(values)}")
                lines.append(f"{name}_sum {sum(values):.6f}")
            return "\n".join(lines) + ("\n" if lines else "")


metrics = MetricsRegistry()


class ObservabilityMiddleware(BaseHTTPMiddleware):
    """Adds an ``X-Request-Id`` and emits one structured JSON log per request."""

    async def dispatch(
        self, request: Request, call_next: Callable
    ) -> Response:
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000

        response.headers["X-Request-Id"] = request_id

        route = request.scope.get("route")
        route_name = getattr(route, "path", request.url.path)
        metrics.inc("http_requests_total")
        metrics.inc(f'http_requests_total{{route="{route_name}"}}')
        metrics.inc(f'http_responses_total{{status="{response.status_code}"}}')
        metrics.observe("http_request_duration_ms", elapsed_ms)

        logger.info(
            json.dumps(
                {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round(elapsed_ms, 2),
                }
            )
        )
        return response
