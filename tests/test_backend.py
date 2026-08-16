import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.events import clear_events
from backend.simulator import reset_active_system


@pytest.fixture(autouse=True)
def setup_and_teardown():
    """Resets in-memory system and events before each test."""
    reset_active_system()
    clear_events()
    yield
    reset_active_system()
    clear_events()


@pytest.fixture
def client():
    return TestClient(app)


def test_health_endpoint(client):
    """Test GET /health returns 200 OK and status ok."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_root_endpoint(client):
    """Test GET / returns welcome message."""
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()


def test_get_systems_retrieval(client):
    """Test GET /systems returns the sample system architecture."""
    response = client.get("/systems")
    assert response.status_code == 200
    systems = response.json()
    assert len(systems) == 1
    
    system = systems[0]
    assert system["id"] == "system-1"
    assert len(system["services"]) == 3
    assert len(system["dependencies"]) == 2

    service_ids = [s["id"] for s in system["services"]]
    assert "api" in service_ids
    assert "orders" in service_ids
    assert "database" in service_ids


def test_normal_traffic_simulation(client):
    """Test POST /simulate under normal load (traffic within capacity limits)."""
    response = client.post("/simulate", json={"traffic": 100.0})
    assert response.status_code == 200
    data = response.json()

    assert data["overall_system_health"] == "healthy"
    assert data["traffic"] == 100.0
    assert len(data["services"]) == 3

    for s in data["services"]:
        assert s["health_status"] == "healthy"
        assert s["queue_size"] == 0.0
        assert s["error_rate"] == 0.0


def test_overloaded_service_simulation(client):
    """Test POST /simulate under high traffic exceeding database capacity."""
    response = client.post("/simulate", json={"traffic": 400.0})
    assert response.status_code == 200
    data = response.json()

    assert data["overall_system_health"] == "overloaded"
    assert data["bottleneck_service"] == "Database"

    db = next(s for s in data["services"] if s["service_name"] == "Database")
    assert db["health_status"] == "overloaded"
    assert db["utilization"] == 2.0  # 400 traffic / 200 capacity
    assert db["queue_size"] == 200.0
    assert db["error_rate"] == 0.5


def test_request_success_flow(client):
    """Test POST /simulate/request for successful single request routing."""
    response = client.post(
        "/simulate/request",
        json={"id": "req-test-1", "source": "client", "target": "database"}
    )
    assert response.status_code == 200
    data = response.json()

    assert data["success"] is True
    assert data["total_latency"] == 60.0  # 15 (api) + 35 (orders) + 10 (database)
    assert data["request"]["status"] == "success"
    assert len(data["path"]) == 3
    assert data["bottleneck_service"] == "Orders Service"


def test_request_failure_flow(client):
    """Test POST /simulate/request when a downstream service is down."""
    failing_request = {
        "id": "req-fail-1",
        "system": {
            "id": "sys-fail",
            "name": "Failing Architecture",
            "services": [
                {"id": "api", "name": "API Gateway", "capacity": 1000, "latency": 15.0, "health": "healthy"},
                {"id": "orders", "name": "Orders Service", "capacity": 500, "latency": 35.0, "health": "down"},
                {"id": "database", "name": "Database", "capacity": 200, "latency": 10.0, "health": "healthy"}
            ],
            "dependencies": [
                {"source": "api", "target": "orders"},
                {"source": "orders", "target": "database"}
            ]
        }
    }
    response = client.post("/simulate/request", json=failing_request)
    assert response.status_code == 200
    data = response.json()

    assert data["success"] is False
    assert data["request"]["status"] == "failed"
    assert any(hop["status"] == "failed" for hop in data["path"])


def test_controlled_service_failure(client):
    """Test POST /simulate/failure with service_down, high_latency, and reduced_capacity."""
    # 1. service_down
    res_down = client.post(
        "/simulate/failure",
        json={"service": "database", "failure_type": "service_down", "severity": 1.0}
    )
    assert res_down.status_code == 200
    data_down = res_down.json()
    assert data_down["system_health"] == "unhealthy"
    assert data_down["changed_error_rate"] == 1.0
    assert "Database" in data_down["affected_services"]
    assert "Orders Service" in data_down["affected_services"]

    # 2. high_latency
    res_lat = client.post(
        "/simulate/failure",
        json={"service": "orders", "failure_type": "high_latency", "severity": 3.0}
    )
    assert res_lat.status_code == 200
    data_lat = res_lat.json()
    assert data_lat["system_health"] == "degraded"
    assert data_lat["changed_latency"] > 60.0

    # 3. reduced_capacity
    res_cap = client.post(
        "/simulate/failure",
        json={"service": "database", "failure_type": "reduced_capacity", "severity": 0.8, "traffic": 100.0}
    )
    assert res_cap.status_code == 200
    data_cap = res_cap.json()
    assert data_cap["system_health"] == "overloaded"
    assert data_cap["changed_error_rate"] > 0.0


def test_service_recovery(client):
    """Test POST /simulate/recover restores healthy state after failure."""
    # First, inject failure
    client.post(
        "/simulate/failure",
        json={"service": "database", "failure_type": "service_down", "severity": 1.0}
    )

    # Then recover database
    res_rec = client.post("/simulate/recover", json={"service": "database"})
    assert res_rec.status_code == 200
    data = res_rec.json()

    assert data["recovered_service"] == "Database"
    assert data["current_system_health"] == "healthy"
    assert all(s["health"] == "healthy" for s in data["updated_service_states"])
    assert any(e["type"] == "service_recovered" for e in data["generated_events"])


def test_event_generation_and_retrieval(client):
    """Test event emission across simulations and retrieval via GET /events."""
    # Perform actions that emit events
    client.post("/simulate/request", json={"id": "req-evt"})
    client.post("/simulate", json={"traffic": 300.0})
    client.post("/simulate/failure", json={"service": "database", "failure_type": "service_down"})
    client.post("/simulate/recover", json={"service": "database"})

    # Fetch events
    res_events = client.get("/events")
    assert res_events.status_code == 200
    events = res_events.json()
    assert len(events) > 0

    event_types = {e["type"] for e in events}
    assert "request_started" in event_types
    assert "request_success" in event_types
    assert "service_overloaded" in event_types
    assert "bottleneck_detected" in event_types
    assert "service_down" in event_types
    assert "service_recovered" in event_types


def test_websocket_simulation_stream(client):
    """Test WS /ws/simulation streams periodic state snapshots and disconnects cleanly."""
    with client.websocket_connect("/ws/simulation") as ws:
        snapshot = ws.receive_json()
        assert "system_health" in snapshot
        assert "service_states" in snapshot
        assert "recent_events" in snapshot
        assert len(snapshot["service_states"]) == 3
        
        for service in snapshot["service_states"]:
            assert "utilization" in service
            assert "latency" in service
            assert "queue_size" in service
            assert "error_rate" in service
            assert "health" in service
            
        ws.close()

