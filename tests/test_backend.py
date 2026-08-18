import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.main import app
from backend.database import Base, get_db
from backend.events import clear_events
from backend.simulator import reset_active_system

# Use in-memory SQLite for tests with StaticPool
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, 
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_and_teardown():
    """Resets in-memory system and events before each test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    
    db = TestingSessionLocal()
    reset_active_system(db)
    clear_events(db)
    db.close()
    
    yield
    
    db = TestingSessionLocal()
    reset_active_system(db)
    clear_events(db)
    db.close()
    Base.metadata.drop_all(bind=engine)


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
    """Test GET /systems returns all 3 predefined system presets."""
    response = client.get("/systems")
    assert response.status_code == 200
    systems = response.json()
    assert len(systems) == 3
    
    system_ids = [s["id"] for s in systems]
    assert "system-basic" in system_ids
    assert "system-1" in system_ids
    assert "system-microservices" in system_ids

    # Check E-Commerce preset
    ecom = next(s for s in systems if s["id"] == "system-1")
    assert ecom["name"] == "E-Commerce"
    assert len(ecom["services"]) == 3
    assert len(ecom["dependencies"]) == 2
    service_ids = [s["id"] for s in ecom["services"]]
    assert "api" in service_ids
    assert "orders" in service_ids
    assert "database" in service_ids

    # Check Basic Web App preset
    basic = next(s for s in systems if s["id"] == "system-basic")
    assert basic["name"] == "Basic Web App"
    assert len(basic["services"]) == 2
    assert len(basic["dependencies"]) == 1

    # Check Microservices preset
    micro = next(s for s in systems if s["id"] == "system-microservices")
    assert micro["name"] == "Microservices"
    assert len(micro["services"]) == 5
    assert len(micro["dependencies"]) == 4


def test_get_system_by_id_endpoints(client):
    """Test GET /systems/{id} for each preset and 404 for invalid."""
    for sys_id in ["system-basic", "system-1", "system-microservices"]:
        resp = client.get(f"/systems/{sys_id}")
        assert resp.status_code == 200
        assert resp.json()["id"] == sys_id

    resp_404 = client.get("/systems/non-existent-system")
    assert resp_404.status_code == 404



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


def test_list_and_get_simulation_runs(client):
    """Test POST /simulate records a SimulationRun and it can be retrieved via GET /simulations and GET /simulations/{id}."""
    # Initially no simulation runs
    res_initial = client.get("/simulations")
    assert res_initial.status_code == 200
    assert res_initial.json() == []

    # Run a simulation
    sim_res = client.post("/simulate", json={"traffic": 250.0})
    assert sim_res.status_code == 200

    # Retrieve simulation list
    res_list = client.get("/simulations")
    assert res_list.status_code == 200
    runs = res_list.json()
    assert len(runs) == 1

    run = runs[0]
    assert "id" in run
    assert run["system_id"] == "system-1"
    assert run["traffic"] == 250.0
    assert run["status"] == "completed"
    assert "started_at" in run
    assert "completed_at" in run
    assert "system_health" in run
    assert "average_latency" in run
    assert "error_rate" in run

    # Get specific simulation run by id
    run_id = run["id"]
    res_get = client.get(f"/simulations/{run_id}")
    assert res_get.status_code == 200
    single_run = res_get.json()
    assert single_run["id"] == run_id
    assert single_run["traffic"] == 250.0

    # Test 404 for non-existent simulation run
    res_404 = client.get("/simulations/non-existent-sim-id")
    assert res_404.status_code == 404


def test_system_status_healthy(client):
    """Test GET /systems/{id}/status for healthy system state."""
    response = client.get("/systems/system-1/status")
    assert response.status_code == 200
    data = response.json()

    assert data["system_id"] == "system-1"
    assert data["system_health"] == "healthy"
    assert data["overall_utilization"] > 0.0
    assert data["average_latency"] == 20.0  # (15 + 35 + 10) / 3
    assert data["error_rate"] == 0.0
    assert data["queue_size"] == 0.0
    assert len(data["healthy_services"]) == 3
    assert len(data["degraded_services"]) == 0
    assert len(data["failed_services"]) == 0
    assert "API Gateway" in data["healthy_services"]
    assert "Orders Service" in data["healthy_services"]
    assert "Database" in data["healthy_services"]


def test_system_status_after_failure_and_recovery(client):
    """Test GET /systems/{id}/status reflects failed and recovered service states."""
    # 1. Inject failure
    client.post(
        "/simulate/failure",
        json={"service": "database", "failure_type": "service_down", "severity": 1.0}
    )

    res_failed = client.get("/systems/system-1/status")
    assert res_failed.status_code == 200
    failed_data = res_failed.json()

    assert failed_data["system_health"] == "unhealthy"
    assert failed_data["error_rate"] == 1.0
    assert "Database" in failed_data["failed_services"]
    assert "Orders Service" in failed_data["degraded_services"]

    # 2. Recover
    client.post("/simulate/recover", json={"service": "database"})

    res_rec = client.get("/systems/system-1/status")
    assert res_rec.status_code == 200
    rec_data = res_rec.json()

    assert rec_data["system_health"] == "healthy"
    assert rec_data["error_rate"] == 0.0
    assert len(rec_data["healthy_services"]) == 3
    assert len(rec_data["failed_services"]) == 0


def test_system_status_not_found(client):
    """Test GET /systems/{id}/status returns 404 for unknown system."""
    response = client.get("/systems/non-existent-system/status")
    assert response.status_code == 404


def test_invalid_system_id_in_simulate(client):
    """Test POST /simulate returns 404 when system_id is not found."""
    response = client.post("/simulate", json={"traffic": 100.0, "system_id": "non-existent-sys"})
    assert response.status_code == 404


def test_invalid_service_id_in_failure_and_recover(client):
    """Test POST /simulate/failure and POST /simulate/recover return 404 when service does not exist."""
    res_fail = client.post(
        "/simulate/failure",
        json={"service": "unknown_service", "failure_type": "service_down"}
    )
    assert res_fail.status_code == 404

    res_rec = client.post(
        "/simulate/recover",
        json={"service": "unknown_service"}
    )
    assert res_rec.status_code == 404


def test_negative_traffic_validation(client):
    """Test POST /simulate returns 422 when traffic is negative."""
    response = client.post("/simulate", json={"traffic": -50.0})
    assert response.status_code == 422


def test_invalid_failure_type_validation(client):
    """Test POST /simulate/failure returns 422 when failure_type is invalid."""
    response = client.post(
        "/simulate/failure",
        json={"service": "database", "failure_type": "exploding_nodes"}
    )
    assert response.status_code == 422


def test_duplicate_services_validation(client):
    """Test POST /simulate returns 422 when system contains duplicate service IDs."""
    invalid_system = {
        "id": "sys-dup",
        "name": "Duplicate Services Arch",
        "services": [
            {"id": "api", "name": "API 1", "capacity": 100, "latency": 10},
            {"id": "api", "name": "API 2", "capacity": 200, "latency": 20},
        ],
        "dependencies": []
    }
    response = client.post("/simulate", json={"traffic": 100.0, "system": invalid_system})
    assert response.status_code == 422


def test_missing_dependencies_validation(client):
    """Test POST /simulate returns 422 when a dependency refers to a missing service."""
    invalid_system = {
        "id": "sys-missing-dep",
        "name": "Missing Dep Arch",
        "services": [
            {"id": "api", "name": "API Gateway", "capacity": 100, "latency": 10},
            {"id": "orders", "name": "Orders Service", "capacity": 200, "latency": 20},
        ],
        "dependencies": [
            {"source": "api", "target": "non_existent_service"}
        ]
    }
    response = client.post("/simulate", json={"traffic": 100.0, "system": invalid_system})
    assert response.status_code == 422


def test_structured_logging(client, caplog):
    """Test that important operations emit structured log messages."""
    import logging
    with caplog.at_level(logging.INFO, logger="mirror"):
        client.post("/simulate", json={"traffic": 150.0})
        client.post("/simulate/failure", json={"service": "database", "failure_type": "service_down"})
        client.post("/simulate/recover", json={"service": "database"})

        logs = [record.message for record in caplog.records]
        assert any("Simulation started" in m for m in logs)
        assert any("Simulation completed" in m for m in logs)
        assert any("Failure injected" in m for m in logs)
        assert any("Service recovery performed" in m or "Service recovered" in m for m in logs)


def test_cors_headers_present(client):
    """Test that CORS headers are returned for frontend origins like localhost:5173."""
    response = client.options(
        "/systems",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        }
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_swagger_and_openapi_docs(client):
    """Test that Swagger UI and OpenAPI JSON schemas are accessible and list endpoints."""
    res_docs = client.get("/docs")
    assert res_docs.status_code == 200

    res_openapi = client.get("/openapi.json")
    assert res_openapi.status_code == 200
    schema = res_openapi.json()
    assert "paths" in schema
    assert "/systems" in schema["paths"]
    assert "/systems/{id}/status" in schema["paths"]
    assert "/simulate" in schema["paths"]
    assert "/simulations" in schema["paths"]
    assert "/simulations/{id}" in schema["paths"]
    assert "/simulate/request" in schema["paths"]
    assert "/events" in schema["paths"]
    assert "/simulate/failure" in schema["paths"]
    assert "/simulate/recover" in schema["paths"]





