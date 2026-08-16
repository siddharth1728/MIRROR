import asyncio
from typing import List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

try:
    from backend.models import (
        Service,
        Dependency,
        System,
        SystemSimulationRequest,
        SystemSimulationResponse,
        Request,
        SingleRequestSimulation,
        Event,
        FailureSimulationRequest,
        FailureSimulationResponse,
        RecoveryRequest,
        RecoveryResponse,
        get_sample_system,
    )
    from backend.simulator import (
        simulate_system,
        simulate_request_flow,
        simulate_failure,
        simulate_recovery,
        get_active_system,
        get_current_simulation_snapshot,
    )
    from backend.events import get_all_events

except ImportError:
    from models import (
        Service,
        Dependency,
        System,
        SystemSimulationRequest,
        SystemSimulationResponse,
        Request,
        SingleRequestSimulation,
        Event,
        FailureSimulationRequest,
        FailureSimulationResponse,
        RecoveryRequest,
        RecoveryResponse,
        get_sample_system,
    )
    from simulator import (
        simulate_system,
        simulate_request_flow,
        simulate_failure,
        simulate_recovery,
        get_active_system,
        get_current_simulation_snapshot,
    )
    from events import get_all_events






# Initialize the FastAPI application with the title "MIRROR"
app = FastAPI(title="MIRROR", version="0.2.0")




@app.get("/")
def read_root():
    """Root endpoint welcoming users to the MIRROR API."""
    return {"message": "Welcome to MIRROR API"}


@app.get("/health")
def health_check():
    """Health check endpoint to verify backend service status."""
    return {"status": "ok"}


@app.get("/systems", response_model=List[System])
def get_systems():
    """Returns the current state of systems in memory."""
    return [get_active_system()]


@app.post("/simulate", response_model=SystemSimulationResponse)
def simulate(request: SystemSimulationRequest):
    """
    Simulates performance across all services in the specified system under the given traffic.
    Returns per-service metrics (utilization, queue size, latency, error rate, health) and overall system health.
    """
    # Use the provided custom system or default to the active system
    target_system = request.system if request.system is not None else get_active_system()

    return simulate_system(system=target_system, traffic=request.traffic)


@app.post("/simulate/request", response_model=SingleRequestSimulation)
def simulate_request(req: Request = Request()):
    """
    Simulates a single request traveling through the system (API -> Orders -> Database).
    Tracks per-service processing time, total latency, success/failure, and the bottleneck service.
    """
    target_system = req.system if req.system is not None else get_active_system()
    return simulate_request_flow(request=req, system=target_system)


@app.get("/events", response_model=List[Event])
def get_events(limit: int = 50):
    """
    Returns recent system and request lifecycle events.
    Events include request started/succeeded/failed, service overloaded, and bottleneck detected.
    """
    return get_all_events(limit=limit)


@app.post("/simulate/failure", response_model=FailureSimulationResponse)
def simulate_service_failure(request: FailureSimulationRequest):
    """
    Simulates controlled failure injection on a service (service_down, high_latency, reduced_capacity)
    and calculates ripple effects on dependent services.
    """
    return simulate_failure(
        target_service_identifier=request.service,
        failure_type=request.failure_type,
        severity=request.severity,
        system=request.system,
        traffic=request.traffic or 100.0,
    )


@app.post("/simulate/recover", response_model=RecoveryResponse)
def simulate_service_recovery(request: RecoveryRequest):
    """
    Restores a failed or degraded service back to healthy status,
    resets its capacity and latency, recalculates dependent services, and records recovery events.
    """
    return simulate_recovery(service_identifier=request.service)


@app.websocket("/ws/simulation")
async def websocket_simulation(websocket: WebSocket):
    """
    WebSocket endpoint streaming live simulation state snapshots periodically (every 1 second).
    Includes system health, service states, utilization, latency, queue sizes, error rates, and recent events.
    Handles clean disconnects gracefully.
    """
    await websocket.accept()
    try:
        while True:
            state_snapshot = get_current_simulation_snapshot()
            await websocket.send_json(state_snapshot)
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        # Client disconnected cleanly
        pass
    except Exception:
        # Graceful handling for client closed/aborted connections
        pass











