"""End-to-end demo of the scheduler API against a running server.

Usage:
    python -m app.seed          # once
    uvicorn app.main:app        # start the server
    python scripts/demo.py      # in another terminal

Illustrates the happy path, resource assignment, the availability conflict
(409), and cancellation. Expects a freshly seeded database.
"""
from __future__ import annotations

import sys

import httpx

BASE = "http://localhost:8000"


def show(title: str, response: httpx.Response) -> None:
    print(f"\n== {title} ==  [{response.status_code}]")
    try:
        import json

        print(json.dumps(response.json(), indent=2)[:1500])
    except Exception:  # noqa: BLE001
        print(response.text)


def main() -> int:
    with httpx.Client(base_url=BASE, timeout=10.0) as c:
        c.get("/health")

        dealerships = c.get("/api/v1/dealerships").json()
        services = c.get("/api/v1/service-types").json()
        technicians = c.get("/api/v1/technicians").json()
        bays = c.get("/api/v1/service-bays").json()

        # The seed data has one customer (Alice) with two vehicles.
        customers = c.get("/api/v1/customers").json()
        customer = customers[0]
        vehicle = customer["vehicles"][0]
        dealership = dealerships[0]
        oil = next(s for s in services if s["name"] == "Oil Change")

        payload = {
            "customer_id": customer["id"],
            "vehicle_id": vehicle["id"],
            "dealership_id": dealership["id"],
            "service_type_id": oil["id"],
            "start_time": "2026-12-01T10:00:00Z",
        }

        # 1. Availability check
        show("Availability check", c.get(
            "/api/v1/availability",
            params={"dealership_id": dealership["id"],
                    "service_type_id": oil["id"],
                    "start_time": "2026-12-01T10:00:00Z"},
        ))

        # 2. Book: Central Motors has two oil-change technicians and two bays,
        #    so the same slot can be booked twice, each time on different resources.
        first = c.post("/api/v1/appointments", json=payload)
        show("Book #1 (first technician + bay)", first)
        show("Book #2 same slot (next free technician + bay)",
             c.post("/api/v1/appointments", json=payload))

        # 3. Third request for the same slot: no resources left -> 409
        show("Book #3 same slot (conflict)", c.post("/api/v1/appointments", json=payload))

        # 4. List
        show("List appointments", c.get("/api/v1/appointments"))

        # 5. Cancel
        appt_id = first.json()["id"]
        show("Cancel appointment", c.post(f"/api/v1/appointments/{appt_id}/cancel"))

        # 6. Metrics
        show("Metrics", c.get("/metrics"))

    return 0


if __name__ == "__main__":
    sys.exit(main())
