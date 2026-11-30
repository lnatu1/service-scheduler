# System Design — Unified Service Scheduler

**Scenario A · Domain: Ownership · Layer implemented: Backend**

This document describes the architecture for a service that replaces manual
booking with a resource-constrained appointment scheduler. It covers the
architecture diagram, component roles, data flow, technology choices,
observability strategy, and how generative AI was used during the design phase.

---

## 1. Architecture

```mermaid
flowchart LR
    subgraph Client["Client layer (mocked)"]
        SW["Swagger UI /docs"]
        CURL["cURL / demo script"]
    end

    subgraph API["FastAPI application"]
        MW["Observability middleware\n(request-id, JSON logs, metrics)"]
        R1["Routers (HTTP)"]
        SVC["Services (business logic)"]
        SCH["schemas (Pydantic contract)"]
    end

    subgraph DB["Persistence"]
        SQL[("SQLite (dev)\nPostgreSQL (prod)")]
    end

    SW --> MW
    CURL --> MW
    MW --> R1
    R1 --> SVC
    SVC --> SCH
    SVC --> SQL
```

**Logical flow:**

```
Client ──HTTP──▶ Middleware ──▶ Router ──▶ Service ──▶ SQLAlchemy ──▶ Database
                        ▲                        │
                        └── logs + metrics ◀─────┘
```

The system follows a layered, *ports-and-adapters* style: the HTTP routers are a
thin translation layer that delegates all business rules to the service layer,
which in turn talks to persistence through SQLAlchemy. This keeps the core
scheduling rules (the most valuable and most tested part of the system) free of
framework coupling.

---

## 2. Component roles

| Component | Responsibility |
|---|---|
| **Routers** (`app/routers/`) | Parse/validate HTTP input, map domain errors to HTTP status codes, return responses. No business logic. |
| **Services** (`app/services/`) | The domain brain. `availability.py` implements the overlap + qualification rules; `booking.py` orchestrates validation, resource assignment, and persistence in one transaction. |
| **Schemas** (`app/schemas.py`) | Pydantic models that define the public API contract and serialize ORM objects (including UTC ISO-8601 output). |
| **Models** (`app/models.py`) | SQLAlchemy ORM entities and relationships. |
| **Observability** (`app/observability.py`) | Request-id middleware, structured JSON logging, and a lightweight metrics registry. |
| **Persistence** | SQLite for zero-setup development/tests; the DSN is configurable so production can use PostgreSQL unchanged. |

---

## 3. Data model

```
Dealership 1─N ServiceBay
Dealership 1─N Technician
Technician N─M ServiceType   (via technician_skills)
Customer   1─N Vehicle
Appointment N─1 {Customer, Vehicle, Dealership, ServiceType, Technician, ServiceBay}
```

`Appointment` is the aggregate root of a booking and carries denormalised
foreign keys to the assigned technician and bay, plus `start_time`/`end_time`
(naive UTC) and a `status` (`confirmed` | `cancelled`).

---

## 4. Data flow — the booking request

1. **Validate references.** Resolve customer, vehicle, dealership, and service
   type; enforce that the vehicle belongs to the customer (`400` otherwise,
   `404` if any entity is missing).
2. **Compute the window.** `end_time = start_time + service_type.duration_minutes`.
3. **Availability check.** Query technicians qualified for the service type at
   the dealership, and all bays at the dealership. Independently query which
   technicians and bays are busy in the window using the half-open overlap rule
   `existing.start < new.end AND existing.end > new.start`, excluding cancelled
   appointments.
4. **Assign resources.** If at least one technician **and** one bay are free,
   deterministically pick the first of each; otherwise return `409 No
   Availability`.
5. **Persist.** Insert the `Appointment` record and commit — all within one
   transaction.

The same availability logic backs the read-only `GET /availability` endpoint,
so the *check* and the *book* paths can never diverge.

### Concurrency

SQLite serialises writers, so the check-then-insert within a single transaction
is race-free for this deployment. On PostgreSQL the same pattern is hardened
with `SELECT … FOR UPDATE` on the chosen technician/bay rows (or a serializable
transaction), preventing two requests from booking the same resource
simultaneously.

---

## 5. Technology choices & justification

| Choice | Justification |
|---|---|
| **FastAPI** | Native async, automatic OpenAPI/Swagger (directly satisfies the "API contract" mock requirement), and Pydantic-powered validation with low boilerplate. |
| **SQLAlchemy 2.x** | Mature ORM; the same code runs on SQLite now and PostgreSQL in production by changing one DSN. |
| **SQLite (dev) / PostgreSQL (prod)** | SQLite gives a real, persistent, file-based database with zero install friction; PostgreSQL is the documented production target with proper row locking. |
| **Pydantic v2** | Single source of truth for request/response shapes; custom serializers keep the UTC contract stable. |
| **pytest + httpx** | Fast, expressive tests; `TestClient` lets integration tests exercise the full HTTP stack in-process. |

---

## 6. Observability

- **Request-id propagation** — every request is tagged with an `X-Request-Id`
  (generated if absent) and echoed back in the response, enabling log-to-request
  correlation across services.
- **Structured logging** — one JSON line per request (`request_id`, method,
  path, status, duration_ms).
- **Metrics** — a Prometheus-format `/metrics` endpoint exposes RED-style
  signals: `http_requests_total`, `http_responses_total{status}`, and
  `http_request_duration_ms`. The registry is dependency-free today; in
  production it would be swapped for the official Prometheus client library and
  scraped by Prometheus/Grafana.
- **Production trajectory** — logs and traces would be shipped via an
  OpenTelemetry collector, and the `/metrics` endpoint registered with a service
  mesh for automatic discovery.

---

## 7. Scalability, performance, reliability, maintainability

- **Scalability** — stateless application layer, horizontally scalable behind a
  load balancer; the write path is the only shared resource, and PostgreSQL
  row-locking is the documented scaling strategy.
- **Performance** — the availability check is two indexed range queries on
  `start_time`/`end_time`; appointments are indexed on dealership, technician,
  and bay for fast conflict detection. N+1 query risk is eliminated with
  `selectinload` eager loading.
- **Reliability** — idempotent seed, transactional booking, and clear domain
  error mapping (`400`/`404`/`409`) so callers can act programmatically.
- **Maintainability** — strict layering (routers → services → models), full type
  hints, and a test suite that pins the core business rules.

---

## 8. Deployment (Docker & CI)

The repository ships a production-oriented packaging story:

- **`Dockerfile`** — multi-stage build (`deps` → `test` → `runtime`), a
  **non-root** `app` user, and a `/health`-based `HEALTHCHECK`.
- **`docker-compose.yml`** — the API alongside **PostgreSQL 16** with a
  persistent volume, a `pg_isready` healthcheck, and `depends_on` gating so the
  app never starts before the database is ready.
- **`AUTO_SEED`** — idempotent reference-data seeding on first start (off by
  default; enabled in Compose for the demo).
- **`.github/workflows/ci.yml`** — runs the test suite on Python 3.11 and 3.12
  on every push/PR.

**Migration path (documented, not yet applied):** the schema is created with
`Base.metadata.create_all` on startup, which is fine for a self-contained demo.
A production rollout would replace this with **Alembic** migrations to version
and review schema changes and enable rollbacks.

---

## 9. Assumptions (ambiguous requirements resolved)

1. Times are UTC; input may be offset or not, output is always `Z`-suffixed UTC.
2. Appointment windows are half-open `[start, end)`.
3. Technicians and bays are scoped to a single dealership.
4. Qualification is a many-to-many relationship between technician and service
   type.
5. Cancelled appointments never block future bookings.
6. Assignment is deterministic (first free resource); optimisation is out of
   scope.

---

## 10. How GenAI assisted the design phase

I used **Claude Code** as a design collaborator. My workflow was:

1. **Spec-first.** I wrote a plain-language domain contract (entities,
   relationships, the overlap rule, the conflict semantics) and asked the AI to
   reflect it back as a data model and API surface before any code was written —
   catching two ambiguities (interval inclusivity, dealership scoping) early.
2. **Design review.** I had the AI propose the technology stack and justify each
   choice, then I challenged the parts that mattered (why SQLite in dev,
   PostgreSQL in prod; how to keep check-and-book consistent), keeping only what
   I could defend.
3. **Test-defined acceptance.** I converted the scenario's three core
   requirements into test cases first, then directed the AI to implement against
   them, feeding failures back as fixes rather than regenerating code blindly.
4. **Verification ownership.** I verified the final result myself — running the
   suite and a live end-to-end demo — because the brief evaluates exactly that:
   validating and owning AI-generated work rather than trusting it.

The same narrative, focused on the implementation phase, appears in
`README.md` → *AI Collaboration Narrative*.
