import time
import uuid
from typing import List, Optional
from pydantic import BaseModel, Field


class Event(BaseModel):
    id: str = Field(default_factory=lambda: f"evt-{uuid.uuid4().hex[:8]}")
    type: str
    message: str
    timestamp: float = Field(default_factory=time.time)
    service: Optional[str] = None




class Service(BaseModel):
    id: str
    name: str
    capacity: float
    latency: float
    health: str = "healthy"


class Dependency(BaseModel):
    source: str
    target: str


class System(BaseModel):
    id: str
    name: str
    services: List[Service]
    dependencies: List[Dependency]


class ServiceSimulationResult(BaseModel):
    service_id: str
    service_name: str
    utilization: float
    queue_size: float
    latency: float
    error_rate: float
    health_status: str


class SystemSimulationRequest(BaseModel):
    traffic: float
    system_id: Optional[str] = "system-1"
    system: Optional[System] = None


class SystemSimulationResponse(BaseModel):
    system_id: str
    system_name: str
    traffic: float
    services: List[ServiceSimulationResult]
    overall_system_health: str
    total_latency: float
    bottleneck_service: Optional[str] = None


def get_sample_system() -> System:
    """Returns the default sample API -> Orders -> Database system."""
    return System(
        id="system-1",
        name="Sample E-Commerce Architecture",
        services=[
            Service(
                id="api",
                name="API Gateway",
                capacity=1000.0,
                latency=15.0,
                health="healthy",
            ),
            Service(
                id="orders",
                name="Orders Service",
                capacity=500.0,
                latency=35.0,
                health="healthy",
            ),
            Service(
                id="database",
                name="Database",
                capacity=200.0,
                latency=10.0,
                health="healthy",
            ),
        ],
        dependencies=[
            Dependency(source="api", target="orders"),
            Dependency(source="orders", target="database"),
        ],
    )


class Request(BaseModel):
    id: str = "req-1"
    source: str = "client"
    target: str = "database"
    timestamp: float = Field(default_factory=time.time)
    status: str = "pending"
    system: Optional[System] = None



class ServiceProcessingRecord(BaseModel):
    service_id: str
    service_name: str
    processing_time: float
    status: str = "success"


class SingleRequestSimulation(BaseModel):
    request: Request
    path: List[ServiceProcessingRecord]
    total_latency: float
    success: bool
    bottleneck_service: Optional[str] = None


class SimulateRequestInput(BaseModel):
    id: Optional[str] = "req-1"
    source: Optional[str] = "client"
    target: Optional[str] = "database"
    traffic_load: Optional[float] = None
    system: Optional[System] = None


class FailureSimulationRequest(BaseModel):
    service: str
    failure_type: str
    severity: float = 1.0
    traffic: Optional[float] = 100.0
    system: Optional[System] = None


class AffectedServiceDetail(BaseModel):
    service_id: str
    service_name: str
    impact: str
    latency: float
    error_rate: float
    health_status: str


class FailureSimulationResponse(BaseModel):
    failure_type: str
    target_service: str
    severity: float
    affected_services: List[str]
    changed_latency: float
    changed_error_rate: float
    system_health: str
    generated_events: List[Event]
    details: Optional[List[AffectedServiceDetail]] = None


class RecoveryRequest(BaseModel):
    service: str = "database"


class RecoveryResponse(BaseModel):
    recovered_service: str
    current_system_health: str
    updated_service_states: List[Service]
    generated_events: List[Event]





