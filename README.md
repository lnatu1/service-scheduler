# Unified Service Scheduler

A **backend** implementation for **Scenario A — The Unified Service Scheduler**
from the Keyloop Technical Assessment.

The service replaces manual booking with a resource-constrained appointment
API: before an appointment is confirmed, it verifies that **both** a free
**Service Bay** **and** a **Technician qualified** for the requested service
type are available for the **entire** service duration, then persists a
confirmed appointment that ties together the customer, vehicle, technician and
bay.

The frontend layer is intentionally mocked (per the brief) with a live,
interactive **OpenAPI / Swagger UI**, **cURL examples**, and an executable
**demo script**.

---

## Features

- **Real-time availability check** — `GET /availability` returns the qualified
  technicians and bays free for a given window.
- **Resource-constrained booking** — `POST /appointments` checks both resources
  and atomically assigns a technician + bay, or returns `409` when no slot
  exists.
- **Persistent appointments** — full relational model (customer → vehicle,
  dealership, service type, technician, bay) with timezone-safe UTC timestamps.
- **Cancellation** — cancelling an appointment immediately frees its resources.
- **Observability** — request-id propagation, structured JSON logs, and a
  Prometheus-format `/metrics` endpoint.
- **OpenAPI contract** — auto-generated at `/openapi.json` and committed to
  [`docs/openapi.json`](docs/openapi.json).

---

## Tech stack

| Concern | Choice | Why |
|---|---|---|
| API framework | **FastAPI** | Async-capable, Pydantic validation, auto OpenAPI/Swagger |
| Persistence | **SQLAlchemy 2 + SQLite / PostgreSQL** | Zero-setup SQLite for dev; PostgreSQL via Docker Compose for prod |
| Validation | **Pydantic v2** | Request/response contract, serialization |
| Tests | **pytest + httpx** | Fast, readable unit + integration tests |
| Language | **Python 3.11** | Expressive, quick to reason about, first-class typing |
| Packaging | **Docker + Compose** | Multi-stage non-root image, Postgres sidecar, healthchecks |

See [`SYSTEM-DESIGN.md`](SYSTEM-DESIGN.md) for the full rationale.

---

## Quick start

```bash
# 1. Create a virtualenv and install dependencies
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt

# 2. (Optional) seed reference data — dealerships, technicians, bays, services
python -m app.seed

# 3. Run the API
uvicorn app.main:app --reload
```

Then open:

- **Interactive docs / mock client:** http://127.0.0.1:8000/docs
- **Raw OpenAPI contract:** http://127.0.0.1:8000/openapi.json
- **Health:** http://127.0.0.1:8000/health

---

## Run with Docker (PostgreSQL)

The production-ready path: a minimal **non-root** image backed by **PostgreSQL
16**, with healthchecks, structured logs, and a persistent data volume.

```bash
docker compose up --build -d
```

- **API + Swagger UI:** http://127.0.0.1:8000/docs
- **Health:** http://127.0.0.1:8000/health
- `docker compose logs -f app` — follow the structured JSON request logs
- `docker compose down` — stop (add `-v` to also wipe the database volume)

The `app` service auto-seeds reference data on first start (`AUTO_SEED=true`,
idempotent). To run the test suite inside the image:

```bash
docker build --target test .
```

---

## Running the tests

```bash
pytest
```

The suite covers the core business logic (overlap detection, technician
qualification, cancellation) and the HTTP layer (booking, conflict `409`,
availability, listing, OpenAPI exposure). Tests run against an isolated
throwaway SQLite database — no external services required.

```bash
pytest -v            # verbose
pytest tests/test_booking.py   # a single module
```

---

## Demo (end-to-end against a running server)

```bash
# terminal 1
python -m app.seed
uvicorn app.main:app

# terminal 2
python scripts/demo.py
```

The script walks through availability → book (`201`) → book the same slot again
(`201`, next free technician + bay) → a third time (`409`, no resources left) →
list → cancel → metrics. Run it against a freshly seeded database.

---

## API reference

Base path: `/api/v1`

| Method | Path | Description |
|---|---|---|
| `GET` | `/availability` | Check technician + bay availability for a window |
| `POST` | `/appointments` | Book an appointment (201) or 409 on conflict |
| `GET` | `/appointments` | List (filter by dealership, technician, status) |
| `GET` | `/appointments/{id}` | Fetch one appointment |
| `POST` | `/appointments/{id}/cancel` | Cancel, freeing the slot |
| `GET` | `/dealerships` | List dealerships |
| `GET` | `/service-types` | List service types |
| `GET` | `/technicians` | List technicians (with skills) |
| `GET` | `/service-bays` | List bays |
| `GET` | `/customers` | List customers (with vehicles) |
| `GET` | `/vehicles` | List vehicles |
| `GET` | `/health` | Liveness |
| `GET` | `/metrics` | Prometheus-format metrics |

### cURL examples

```bash
# Availability for an oil change at dealership 1, 10:00 UTC
curl "http://127.0.0.1:8000/api/v1/availability?dealership_id=1&service_type_id=1&start_time=2026-12-01T10:00:00Z"

# Book it
curl -X POST http://127.0.0.1:8000/api/v1/appointments \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": 1,
    "vehicle_id": 1,
    "dealership_id": 1,
    "service_type_id": 1,
    "start_time": "2026-12-01T10:00:00Z"
  }'

# Run the same request twice more: the 2nd gets the other technician + bay,
# the 3rd returns 409 (seed data has 2 oil-change technicians, 2 bays)
curl -X POST http://127.0.0.1:8000/api/v1/appointments \
  -H "Content-Type: application/json" \
  -d '{"customer_id":1,"vehicle_id":1,"dealership_id":1,"service_type_id":1,"start_time":"2026-12-01T10:00:00Z"}'

# Cancel
curl -X POST http://127.0.0.1:8000/api/v1/appointments/1/cancel
```

---

## Project structure

```
app/
  main.py               # FastAPI app, lifespan, middleware, health/metrics
  config.py             # env-driven settings
  db.py                 # engine, session factory, get_db dependency
  models.py             # SQLAlchemy ORM models
  schemas.py            # Pydantic request/response contracts
  time.py               # UTC time helpers
  errors.py             # domain exceptions -> HTTP mapping
  observability.py      # request-id + structured logging + metrics registry
  seed.py               # idempotent reference data
  services/
    availability.py     # CORE: overlap + qualification rules
    booking.py          # CORE: orchestration + persistence
  routers/              # HTTP layer (thin)
tests/                  # unit + integration tests
scripts/demo.py         # end-to-end demo
docs/openapi.json       # committed API contract
Dockerfile              # multi-stage, non-root image
docker-compose.yml      # app + PostgreSQL 16
.github/workflows/ci.yml
```

---

## Design decisions & assumptions

Full details (architecture diagram, data flow, observability strategy,
scalability notes, and the GenAI design narrative) are in
[`SYSTEM-DESIGN.md`](SYSTEM-DESIGN.md). Key assumptions made where the brief
was ambiguous:

1. **Time is UTC.** All timestamps are stored as naive UTC; the API accepts
   RFC 3339 (with or without offset) and returns UTC with a `Z` suffix.
2. **Appointments are half-open intervals** `[start, end)`, so a 10:00–10:30
   appointment can be immediately followed by one at 10:30.
3. **Technicians and bays belong to one dealership.** A technician must be
   *qualified* (many-to-many skill) for the service type to be eligible.
4. **Cancelled appointments never block availability.**
5. **Deterministic assignment** picks the first free technician and bay; a
   production scheduler could rank by utilisation.

---

## AI Collaboration Narrative

**Strategy.** I used Claude Code as an AI pair-programmer and implementer,
following a *spec-first* loop: I first fixed the domain model and API contract
in plain language (entities, the overlap rule, the `409` conflict semantics),
then asked the AI to generate the scaffolding, schemas, and routes from that
contract.

**Process and verification.** Rather than accepting the first generated draft,
I drove the AI through a test-first cycle: I defined the acceptance criteria as
tests (overlap detection, technician qualification, cancellation, the HTTP
`201`/`409`/`404` paths), had the implementation generated against them, then
ran `pytest` and fed every failure back as a precise fix instruction. This
surfaced and fixed two real bugs the first draft contained — a Python
`and`-vs-SQLAlchemy `and_()` mistake in the overlap predicate, and invalid
string-based loader options in the ORM eager-loading.

**Quality gates.** The final code passes 20 tests, is type-annotated throughout,
and was verified **twice**: once through the `TestClient` integration suite, and
once against a live `uvicorn` server via `scripts/demo.py`, which exercised the
real happy path, the `409` conflict, cancellation, and the `/metrics` output.
The committed `docs/openapi.json` was regenerated after the final schema change
so the contract and the code can never drift.
