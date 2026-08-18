import asyncio
from contextlib import asynccontextmanager
from typing import List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException, Request as FastAPIRequest
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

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
        SimulationRun,
        SystemStatusResponse,
        get_sample_system,
    )
    from backend.simulator import (
        simulate_system,
        simulate_request_flow,
        simulate_failure,
        simulate_recovery,
        get_active_system,
        get_system_by_id,
        get_current_simulation_snapshot,
        get_simulation_runs,
        get_simulation_run,
        get_system_status,
        get_all_systems,
    )
    from backend.events import get_all_events
    from backend.database import engine, Base, get_db, SessionLocal
    from backend.logger import logger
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
        SimulationRun,
        SystemStatusResponse,
        get_sample_system,
    )
    from simulator import (
        simulate_system,
        simulate_request_flow,
        simulate_failure,
        simulate_recovery,
        get_active_system,
        get_system_by_id,
        get_current_simulation_snapshot,
        get_simulation_runs,
        get_simulation_run,
        get_system_status,
        get_all_systems,
    )
    from events import get_all_events
    from database import engine, Base, get_db, SessionLocal
    from logger import logger


# Lifespan context manager for application startup and shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("MIRROR backend application starting up...")
    Base.metadata.create_all(bind=engine)
    logger.info("MIRROR database initialized successfully.")
    yield
    logger.info("MIRROR backend application shutting down...")


# Tags metadata for OpenAPI / Swagger documentation
tags_metadata = [
    {"name": "General", "description": "Core health checks and service information."},
    {"name": "Systems", "description": "System architecture definitions and live health statuses."},
    {"name": "Simulation", "description": "Deterministic simulation engine and single request flows."},
    {"name": "Simulation Runs", "description": "Historical records and analytics of completed simulation runs."},
    {"name": "Events", "description": "Lifecycle and alert events stream."},
    {"name": "Chaos & Recovery", "description": "Controlled failure injection and service recovery actions."},
]

# Initialize the FastAPI application with the title "MIRROR"
app = FastAPI(
    title="MIRROR",
    description="MIRROR - Digital Twin & Distributed System Simulator API",
    version="0.3.0",
    lifespan=lifespan,
    openapi_tags=tags_metadata,
)

import os

# Configure CORS for local development and deployed frontend domains
cors_env = os.environ.get("CORS_ORIGINS", "")
custom_origins = [orig.strip() for orig in cors_env.split(",") if orig.strip()]

default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
]

is_wildcard = "*" in custom_origins
allowed_origins = ["*"] if is_wildcard else list(set(default_origins + custom_origins))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|.*\.vercel\.app|.*\.onrender\.com|.*\.netlify\.app|.*\.fly\.dev)(:\d+)?$",
    allow_credentials=False if is_wildcard else True,
    allow_methods=["*"],
    allow_headers=["*"],
)



from fastapi.encoders import jsonable_encoder

@app.exception_handler(HTTPException)
async def http_exception_handler(request: FastAPIRequest, exc: HTTPException):
    logger.warning("HTTP %d error on %s %s: %s", exc.status_code, request.method, request.url.path, exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: FastAPIRequest, exc: RequestValidationError):
    logger.warning("Validation error on %s %s: %s", request.method, request.url.path, exc.errors())
    return JSONResponse(
        status_code=422,
        content={"detail": jsonable_encoder(exc.errors())},
    )



@app.exception_handler(Exception)
async def global_exception_handler(request: FastAPIRequest, exc: Exception):
    logger.error("Unexpected error handling %s %s: %s", request.method, request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error occurred."},
    )


@app.get("/", tags=["General"], summary="Root Welcome")
def read_root():
    """Root endpoint welcoming users to the MIRROR API."""
    logger.debug("GET / called")
    return {"message": "Welcome to MIRROR API"}


@app.get("/health", tags=["General"], summary="Backend Health Check")
def health_check():
    """Health check endpoint to verify backend service status."""
    logger.debug("GET /health called")
    return {"status": "ok"}


@app.get("/systems", response_model=List[System], tags=["Systems"], summary="List Available Systems")
def get_systems(db: Session = Depends(get_db)):
    """Returns all predefined and configured system architectures from database."""
    logger.debug("GET /systems called")
    return get_all_systems(db)


@app.get("/systems/{id}", response_model=System, tags=["Systems"], summary="Get System Architecture")
def get_system(id: str, db: Session = Depends(get_db)):
    """Returns a specific system architecture by id from database."""
    system = get_system_by_id(db, id)
    if not system:
        logger.warning("System lookup failed: System '%s' not found", id)
        raise HTTPException(status_code=404, detail=f"System '{id}' not found")
    return system



@app.get("/systems/{id}/status", response_model=SystemStatusResponse, tags=["Systems"], summary="Get Live System Status")
def get_system_health_status(id: str, db: Session = Depends(get_db)):
    """
    Returns calculated health, utilization, latency, error rate, queue size, and categorized services for a system.
    """
    status = get_system_status(db=db, system_id=id)
    if not status:
        logger.warning("System status lookup failed: System '%s' not found", id)
        raise HTTPException(status_code=404, detail=f"System '{id}' not found")
    logger.info("System status retrieved: system_id='%s', health='%s'", id, status.system_health)
    return status


@app.post("/simulate", response_model=SystemSimulationResponse, tags=["Simulation"], summary="Simulate System Traffic")
def simulate(request: SystemSimulationRequest, db: Session = Depends(get_db)):
    """
    Simulates performance across all services in the specified system under the given traffic.
    Returns per-service metrics (utilization, queue size, latency, error rate, health) and overall system health.
    """
    if request.system is not None:
        target_system = request.system
    elif request.system_id:
        target_system = get_system_by_id(db, request.system_id)
        if not target_system:
            logger.warning("Simulation request failed: System '%s' not found", request.system_id)
            raise HTTPException(status_code=404, detail=f"System '{request.system_id}' not found")
    else:
        target_system = get_active_system(db)

    return simulate_system(db=db, system=target_system, traffic=request.traffic)


@app.get("/simulations", response_model=List[SimulationRun], tags=["Simulation Runs"], summary="List Simulation History")
def list_simulations(limit: int = 50, db: Session = Depends(get_db)):
    """
    Returns recent simulation runs.
    """
    logger.debug("GET /simulations called (limit=%d)", limit)
    return get_simulation_runs(db=db, limit=limit)


@app.get("/simulations/{id}", response_model=SimulationRun, tags=["Simulation Runs"], summary="Get Simulation Run Details")
def get_simulation(id: str, db: Session = Depends(get_db)):
    """
    Returns details of a specific simulation run.
    """
    run = get_simulation_run(db=db, run_id=id)
    if not run:
        logger.warning("Simulation run lookup failed: Run '%s' not found", id)
        raise HTTPException(status_code=404, detail=f"Simulation run '{id}' not found")
    logger.info("Simulation run retrieved: run_id='%s', status='%s'", id, run.status)
    return run


@app.post("/simulate/request", response_model=SingleRequestSimulation, tags=["Simulation"], summary="Simulate Request Trace")
def simulate_request(req: Request = Request(), db: Session = Depends(get_db)):
    """
    Simulates a single request traveling through the system.
    Tracks per-service processing time, total latency, success/failure, and the bottleneck service.
    """
    target_system = req.system if req.system is not None else get_active_system(db)
    return simulate_request_flow(db=db, request=req, system=target_system)


@app.get("/events", response_model=List[Event], tags=["Events"], summary="List Recent Events")
def get_events(limit: int = 50, db: Session = Depends(get_db)):
    """
    Returns recent system and request lifecycle events.
    """
    logger.debug("GET /events called (limit=%d)", limit)
    return get_all_events(db=db, limit=limit)


@app.post("/simulate/failure", response_model=FailureSimulationResponse, tags=["Chaos & Recovery"], summary="Inject Service Failure")
def simulate_service_failure(request: FailureSimulationRequest, db: Session = Depends(get_db)):
    """
    Simulates controlled failure injection on a service.
    """
    try:
        return simulate_failure(
            db=db,
            target_service_identifier=request.service,
            failure_type=request.failure_type,
            severity=request.severity,
            system=request.system,
            traffic=request.traffic or 100.0,
        )
    except ValueError as e:
        logger.warning("Failure simulation rejected: %s", e)
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/simulate/recover", response_model=RecoveryResponse, tags=["Chaos & Recovery"], summary="Recover Degraded/Failed Service")
def simulate_service_recovery(request: RecoveryRequest, db: Session = Depends(get_db)):
    """
    Restores a failed or degraded service back to healthy status.
    """
    try:
        return simulate_recovery(db=db, service_identifier=request.service)
    except ValueError as e:
        logger.warning("Recovery request rejected: %s", e)
        raise HTTPException(status_code=404, detail=str(e))


@app.websocket("/ws/simulation")
async def websocket_simulation(websocket: WebSocket):
    """
    WebSocket endpoint streaming live simulation state snapshots periodically.
    """
    await websocket.accept()
    logger.info("WebSocket client connected to /ws/simulation")
    try:
        while True:
            # Create a fresh DB session per tick for latest data
            db = SessionLocal()
            try:
                state_snapshot = get_current_simulation_snapshot(db=db)
                await websocket.send_json(state_snapshot)
            finally:
                db.close()
            await asyncio.sleep(1.0)
    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected from /ws/simulation")
    except Exception as exc:
        logger.error("WebSocket streaming error: %s", exc, exc_info=True)
