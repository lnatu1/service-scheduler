"""HTTP integration tests against the full REST API."""
from __future__ import annotations

from . import factories as f


def _seed(db):
    dealership = f.make_dealership(db, "Central Motors")
    oil = f.make_service_type(db, "Oil Change", 30)
    tech = f.make_technician(db, dealership, "Dave", skills=[oil])
    bay = f.make_bay(db, dealership, "Bay A")
    customer = f.make_customer(db, "Alice")
    vehicle = f.make_vehicle(db, customer)
    return dealership, oil, tech, bay, customer, vehicle


def _payload(customer, vehicle, dealership, service_type, start="2026-12-01T10:00:00Z"):
    return {
        "customer_id": customer.id,
        "vehicle_id": vehicle.id,
        "dealership_id": dealership.id,
        "service_type_id": service_type.id,
        "start_time": start,
    }


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_create_appointment_returns_201(client, db):
    dealership, oil, tech, bay, customer, vehicle = _seed(db)
    r = client.post("/api/v1/appointments", json=_payload(customer, vehicle, dealership, oil))
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "confirmed"
    assert body["technician"]["id"] == tech.id
    assert body["service_bay"]["id"] == bay.id
    assert body["end_time"] == "2026-12-01T10:30:00Z"


def test_conflict_returns_409(client, db):
    dealership, oil, tech, bay, customer, vehicle = _seed(db)
    payload = _payload(customer, vehicle, dealership, oil)
    assert client.post("/api/v1/appointments", json=payload).status_code == 201
    r = client.post("/api/v1/appointments", json=payload)
    assert r.status_code == 409
    assert r.json()["detail"].startswith("No availability")


def test_missing_reference_returns_404(client, db):
    dealership, oil, tech, bay, customer, vehicle = _seed(db)
    payload = _payload(customer, vehicle, dealership, oil)
    payload["service_type_id"] = 9999
    r = client.post("/api/v1/appointments", json=payload)
    assert r.status_code == 404


def test_availability_endpoint(client, db):
    dealership, oil, tech, bay, customer, vehicle = _seed(db)
    r = client.get(
        "/api/v1/availability",
        params={"dealership_id": dealership.id, "service_type_id": oil.id,
                "start_time": "2026-12-01T10:00:00Z"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    assert body["available_technicians"][0]["id"] == tech.id
    assert body["available_service_bays"][0]["id"] == bay.id


def test_list_and_get_appointment(client, db):
    dealership, oil, tech, bay, customer, vehicle = _seed(db)
    created = client.post("/api/v1/appointments", json=_payload(customer, vehicle, dealership, oil)).json()

    listing = client.get("/api/v1/appointments", params={"dealership_id": dealership.id})
    assert listing.status_code == 200
    assert [a["id"] for a in listing.json()] == [created["id"]]

    one = client.get(f"/api/v1/appointments/{created['id']}")
    assert one.status_code == 200
    assert one.json()["id"] == created["id"]


def test_cancel_endpoint(client, db):
    dealership, oil, tech, bay, customer, vehicle = _seed(db)
    created = client.post("/api/v1/appointments", json=_payload(customer, vehicle, dealership, oil)).json()
    r = client.post(f"/api/v1/appointments/{created['id']}/cancel")
    assert r.status_code == 200
    assert r.json()["status"] == "cancelled"


def test_openapi_schema_exposed(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    assert "/api/v1/appointments" in r.json()["paths"]
