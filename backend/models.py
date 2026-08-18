import time
import uuid
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class Event(BaseModel):
    id: str = Field(default_factory=lambda: f"evt-{uuid.uuid4().hex[:8]}")
    type: str
    message: str
    timestamp: float = Field(default_factory=time.time)
    service: Optional[str] = None
    model_config = {"from_attributes": True}


class Service(BaseModel):
    id: str
    name: str
    capacity: float = Field(..., ge=0, description="Capacity must be non-negative")
    latency: float = Field(..., ge=0, description="Latency must be non-negative")
    health: str = "healthy"
    model_config = {"from_attributes": True}


class Dependency(BaseModel):
    source: str
    target: str
    model_config = {"from_attributes": True}


class System(BaseModel):
    id: str
    name: str
    services: List[Service]
    dependencies: List[Dependency]
    model_config = {"from_attributes": True}

    @model_validator(mode="after")
    def validate_system(self):
        service_ids = [s.id for s in self.services]
        if len(service_ids) != len(set(service_ids)):
            raise ValueError("Duplicate service IDs found in system")
        service_id_set = set(service_ids)
        for dep in self.dependencies:
            if dep.source not in service_id_set:
                raise ValueError(f"Dependency source '{dep.source}' does not exist in services")
            if dep.target not in service_id_set:
                raise ValueError(f"Dependency target '{dep.target}' does not exist in services")
        return self


class ServiceSimulationResult(BaseModel):
    service_id: str
    service_name: str
    utilization: float
    queue_size: float
    latency: float
    error_rate: float
    health_status: str
    model_config = {"from_attributes": True}


class SystemSimulationRequest(BaseModel):
    traffic: float = Field(..., ge=0, description="Traffic must be non-negative")
    system_id: Optional[str] = "system-1"
    system: Optional[System] = None
    model_config = {"from_attributes": True}



class SystemSimulationResponse(BaseModel):
    system_id: str
    system_name: str
    traffic: float
    services: List[ServiceSimulationResult]
    overall_system_health: str
    total_latency: float
    bottleneck_service: Optional[str] = None
    model_config = {"from_attributes": True}


def get_basic_web_system() -> System:
    """Returns the Basic Web App preset (Web Server -> Database)."""
    return System(
        id="system-basic",
        name="Basic Web App",
        services=[
            Service(
                id="web",
                name="Web Server",
                capacity=800.0,
                latency=10.0,
                health="healthy",
            ),
            Service(
                id="database",
                name="Database",
                capacity=300.0,
                latency=20.0,
                health="healthy",
            ),
        ],
        dependencies=[
            Dependency(source="web", target="database"),
        ],
    )


def get_ecommerce_system() -> System:
    """Returns the E-Commerce architecture preset (API -> Orders -> Database)."""
    return System(
        id="system-1",
        name="E-Commerce",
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


def get_sample_system() -> System:
    """Default fallback sample system (alias to E-Commerce)."""
    return get_ecommerce_system()


def get_microservices_system() -> System:
    """Returns the Microservices architecture preset (API -> Auth -> Orders -> Payment -> Database)."""
    return System(
        id="system-microservices",
        name="Microservices",
        services=[
            Service(
                id="api",
                name="API Gateway",
                capacity=1200.0,
                latency=10.0,
                health="healthy",
            ),
            Service(
                id="auth",
                name="Auth Service",
                capacity=800.0,
                latency=15.0,
                health="healthy",
            ),
            Service(
                id="orders",
                name="Orders Service",
                capacity=600.0,
                latency=25.0,
                health="healthy",
            ),
            Service(
                id="payment",
                name="Payment Gateway",
                capacity=400.0,
                latency=40.0,
                health="healthy",
            ),
            Service(
                id="database",
                name="Database",
                capacity=250.0,
                latency=15.0,
                health="healthy",
            ),
        ],
        dependencies=[
            Dependency(source="api", target="auth"),
            Dependency(source="auth", target="orders"),
            Dependency(source="orders", target="payment"),
            Dependency(source="payment", target="database"),
        ],
    )


def get_all_preset_systems() -> List[System]:
    """Returns all predefined system presets."""
    return [get_basic_web_system(), get_ecommerce_system(), get_microservices_system()]



class Request(BaseModel):
    id: str = "req-1"
    endpoint: Optional[str] = "/api/v1/orders"
    source: str = "client"
    target: str = "database"
    timestamp: float = Field(default_factory=time.time)
    status: str = "pending"
    system: Optional[System] = None
    model_config = {"from_attributes": True}



class ServiceProcessingRecord(BaseModel):
    service_id: str
    service_name: str
    processing_time: float
    status: str = "success"
    model_config = {"from_attributes": True}


class SingleRequestSimulation(BaseModel):
    request: Request
    path: List[ServiceProcessingRecord]
    total_latency: float
    success: bool
    bottleneck_service: Optional[str] = None
    model_config = {"from_attributes": True}


VALID_FAILURE_TYPES = {"service_down", "high_latency", "reduced_capacity"}


class FailureSimulationRequest(BaseModel):
    service: str = Field(..., min_length=1, description="Service identifier or name")
    failure_type: str
    severity: float = Field(1.0, ge=0, description="Severity must be non-negative")
    traffic: Optional[float] = Field(100.0, ge=0, description="Traffic must be non-negative")
    system: Optional[System] = None
    model_config = {"from_attributes": True}

    @field_validator("failure_type")
    @classmethod
    def validate_failure_type(cls, v: str) -> str:
        if v not in VALID_FAILURE_TYPES:
            raise ValueError(f"Invalid failure_type '{v}'. Must be one of: {', '.join(sorted(VALID_FAILURE_TYPES))}")
        return v



class AffectedServiceDetail(BaseModel):
    service_id: str
    service_name: str
    impact: str
    latency: float
    error_rate: float
    health_status: str
    model_config = {"from_attributes": True}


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
    model_config = {"from_attributes": True}


class RecoveryRequest(BaseModel):
    service: str = "database"
    model_config = {"from_attributes": True}


class RecoveryResponse(BaseModel):
    recovered_service: str
    current_system_health: str
    updated_service_states: List[Service]
    generated_events: List[Event]
    model_config = {"from_attributes": True}


class SimulationRun(BaseModel):
    id: str = Field(default_factory=lambda: f"sim-{uuid.uuid4().hex[:8]}")
    system_id: str
    started_at: float = Field(default_factory=time.time)
    completed_at: float = Field(default_factory=time.time)
    traffic: float
    system_health: str
    average_latency: float
    error_rate: float
    status: str = "completed"
    model_config = {"from_attributes": True}


class SystemStatusResponse(BaseModel):
    system_id: str
    system_name: str
    system_health: str
    overall_utilization: float
    average_latency: float
    error_rate: float
    queue_size: float
    healthy_services: List[str]
    degraded_services: List[str]
    failed_services: List[str]
    model_config = {"from_attributes": True}








