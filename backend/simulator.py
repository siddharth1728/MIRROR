import time
import uuid
from typing import List, Optional
from sqlalchemy.orm import Session

try:
    from backend.models import (
        Service,
        System,
        Dependency,
        ServiceSimulationResult,
        SystemSimulationResponse,
        Request,
        ServiceProcessingRecord,
        SingleRequestSimulation,
        FailureSimulationResponse,
        AffectedServiceDetail,
        RecoveryResponse,
        Event,
        SimulationRun,
        SystemStatusResponse,
        get_sample_system,
        get_basic_web_system,
        get_ecommerce_system,
        get_microservices_system,
        get_all_preset_systems,
    )
    from backend.events import record_event, get_all_events
    from backend.db_models import SystemModel, ServiceModel, DependencyModel, SimulationRunModel
    from backend.logger import logger
except ImportError:
    from models import (
        Service,
        System,
        Dependency,
        ServiceSimulationResult,
        SystemSimulationResponse,
        Request,
        ServiceProcessingRecord,
        SingleRequestSimulation,
        FailureSimulationResponse,
        AffectedServiceDetail,
        RecoveryResponse,
        Event,
        SimulationRun,
        SystemStatusResponse,
        get_sample_system,
        get_basic_web_system,
        get_ecommerce_system,
        get_microservices_system,
        get_all_preset_systems,
    )
    from events import record_event, get_all_events
    from db_models import SystemModel, ServiceModel, DependencyModel, SimulationRunModel
    from logger import logger


# Default baseline specifications for services
DEFAULT_SPECS = {
    "api": {"name": "API Gateway", "capacity": 1000.0, "latency": 15.0},
    "orders": {"name": "Orders Service", "capacity": 500.0, "latency": 35.0},
    "database": {"name": "Database", "capacity": 200.0, "latency": 10.0},
    "web": {"name": "Web Server", "capacity": 800.0, "latency": 10.0},
    "auth": {"name": "Auth Service", "capacity": 800.0, "latency": 15.0},
    "payment": {"name": "Payment Gateway", "capacity": 400.0, "latency": 40.0},
}


def _seed_single_preset(db: Session, preset: System):
    """Helper to seed a single preset system into the database."""
    db.query(ServiceModel).filter(ServiceModel.system_id == preset.id).delete()
    db.query(DependencyModel).filter(DependencyModel.system_id == preset.id).delete()
    db.query(SystemModel).filter(SystemModel.id == preset.id).delete()
    db.commit()

    db_system = SystemModel(id=preset.id, name=preset.name)
    db.add(db_system)

    for svc in preset.services:
        db_svc = ServiceModel(
            id_str=svc.id,
            system_id=preset.id,
            name=svc.name,
            capacity=svc.capacity,
            latency=svc.latency,
            health=svc.health,
        )
        db.add(db_svc)

    for dep in preset.dependencies:
        db_dep = DependencyModel(
            system_id=preset.id,
            source=dep.source,
            target=dep.target,
        )
        db.add(db_dep)

    db.commit()


def _seed_system(db: Session) -> System:
    """Seeds all predefined presets into the database and returns the primary system."""
    for preset in get_all_preset_systems():
        _seed_single_preset(db, preset)
    return get_system_by_id(db, "system-1") or get_ecommerce_system()


def get_all_systems(db: Session) -> List[System]:
    """Returns all available system architectures stored in the database."""
    preset_systems = get_all_preset_systems()
    db_systems = db.query(SystemModel).all()
    existing_ids = {s.id for s in db_systems}

    for preset in preset_systems:
        if preset.id not in existing_ids:
            _seed_single_preset(db, preset)

    db_systems = db.query(SystemModel).all()

    results = []
    for sys_model in db_systems:
        services = [
            Service(id=s.id_str, name=s.name, capacity=s.capacity, latency=s.latency, health=s.health)
            for s in sys_model.services
        ]
        dependencies = [
            Dependency(source=d.source, target=d.target)
            for d in sys_model.dependencies
        ]
        results.append(System(
            id=sys_model.id,
            name=sys_model.name,
            services=services,
            dependencies=dependencies,
        ))
    return results


def get_active_system(db: Session, system_id: Optional[str] = None) -> System:
    """Returns the current active system from the database."""
    target_id = system_id or "system-1"
    sys = get_system_by_id(db, target_id)
    if not sys:
        _seed_system(db)
        sys = get_system_by_id(db, target_id) or get_ecommerce_system()
    return sys


def get_system_by_id(db: Session, system_id: str) -> Optional[System]:
    """Returns a system by id from the database or None if not found."""
    db_system = db.query(SystemModel).filter(SystemModel.id == system_id).first()
    if not db_system:
        preset = next((p for p in get_all_preset_systems() if p.id == system_id), None)
        if preset:
            _seed_single_preset(db, preset)
            db_system = db.query(SystemModel).filter(SystemModel.id == system_id).first()
        else:
            return None

    if not db_system:
        return None

    services = [
        Service(id=s.id_str, name=s.name, capacity=s.capacity, latency=s.latency, health=s.health)
        for s in db_system.services
    ]
    dependencies = [
        Dependency(source=d.source, target=d.target)
        for d in db_system.dependencies
    ]

    return System(
        id=db_system.id,
        name=db_system.name,
        services=services,
        dependencies=dependencies,
    )





def get_system_status(db: Session, system_id: str) -> Optional[SystemStatusResponse]:
    """Calculates the system status from the current persisted system state."""
    system = get_system_by_id(db, system_id)
    if not system:
        return None

    healthy_services: List[str] = []
    degraded_services: List[str] = []
    failed_services: List[str] = []

    utils = []
    queues = []
    errors = []

    for s in system.services:
        health_lower = s.health.lower()
        if health_lower in ["down", "failed", "unhealthy"]:
            failed_services.append(s.name)
            utils.append(0.0)
            queues.append(0.0)
            errors.append(1.0)
        elif health_lower in ["degraded", "overloaded"]:
            degraded_services.append(s.name)
            if s.capacity <= 0:
                utils.append(1.0)
                queues.append(100.0)
                errors.append(1.0)
            elif s.capacity < 100.0:
                traffic = 100.0
                utils.append(round(traffic / s.capacity, 4))
                queues.append(round(traffic - s.capacity, 2))
                errors.append(round((traffic - s.capacity) / traffic, 4))
            else:
                traffic = 100.0
                utils.append(round(traffic / s.capacity, 4))
                queues.append(0.0)
                errors.append(0.0)
        else:
            healthy_services.append(s.name)
            traffic = 100.0
            util = round(traffic / s.capacity, 4) if s.capacity > 0 else 0.0
            utils.append(util)
            queues.append(0.0)
            errors.append(0.0)

    if failed_services:
        system_health = "unhealthy"
    elif any(s.health.lower() == "overloaded" for s in system.services):
        system_health = "overloaded"
    elif degraded_services:
        system_health = "degraded"
    else:
        system_health = "healthy"

    total_latency = sum(s.latency for s in system.services)
    avg_latency = round(total_latency / len(system.services), 2) if system.services else 0.0
    overall_util = round(sum(utils) / len(utils), 4) if utils else 0.0
    total_queue = round(sum(queues), 2)
    overall_err = round(max(errors, default=0.0), 4)

    return SystemStatusResponse(
        system_id=system.id,
        system_name=system.name,
        system_health=system_health,
        overall_utilization=overall_util,
        average_latency=avg_latency,
        error_rate=overall_err,
        queue_size=total_queue,
        healthy_services=healthy_services,
        degraded_services=degraded_services,
        failed_services=failed_services,
    )


def reset_active_system(db: Session, system_id: Optional[str] = None) -> System:
    """Resets systems to clean default preset systems in the database."""
    if system_id:
        db.query(ServiceModel).filter(ServiceModel.system_id == system_id).delete()
        db.query(DependencyModel).filter(DependencyModel.system_id == system_id).delete()
        db.query(SystemModel).filter(SystemModel.id == system_id).delete()
        db.commit()
        preset = next((p for p in get_all_preset_systems() if p.id == system_id), None)
        if preset:
            _seed_single_preset(db, preset)
        return get_system_by_id(db, system_id) or _seed_system(db)
    else:
        db.query(ServiceModel).delete()
        db.query(DependencyModel).delete()
        db.query(SystemModel).delete()
        db.commit()
        return _seed_system(db)





def _update_service_state(db: Session, system_id: str, service_id_str: str, **kwargs):
    """Updates specific fields of a service in the database."""
    db_svc = db.query(ServiceModel).filter(ServiceModel.system_id == system_id, ServiceModel.id_str == service_id_str).first()
    if db_svc:
        for k, v in kwargs.items():
            setattr(db_svc, k, v)
        db.commit()


def simulate_service(traffic: float, capacity: float, latency: float, service_id: str = "", service_name: str = "") -> ServiceSimulationResult:
    """Simulates an individual service under a given traffic load."""
    if capacity <= 0:
        return ServiceSimulationResult(
            service_id=service_id,
            service_name=service_name,
            utilization=1.0 if traffic > 0 else 0.0,
            queue_size=traffic,
            latency=round(latency * 2.0, 2),
            error_rate=1.0 if traffic > 0 else 0.0,
            health_status="overloaded" if traffic > 0 else "healthy",
        )

    if traffic <= 0:
        return ServiceSimulationResult(
            service_id=service_id,
            service_name=service_name,
            utilization=0.0,
            queue_size=0.0,
            latency=latency,
            error_rate=0.0,
            health_status="healthy",
        )

    utilization = round(traffic / capacity, 4)

    if traffic <= capacity:
        queue_size = 0.0
        estimated_latency = round(latency, 2)
        error_rate = 0.0
        health_status = "degraded" if utilization >= 0.8 else "healthy"
    else:
        excess_traffic = traffic - capacity
        queue_size = round(excess_traffic, 2)
        load_ratio = traffic / capacity
        estimated_latency = round(latency * load_ratio, 2)
        error_rate = round(excess_traffic / traffic, 4)
        health_status = "overloaded"

    return ServiceSimulationResult(
        service_id=service_id,
        service_name=service_name,
        utilization=utilization,
        queue_size=queue_size,
        latency=estimated_latency,
        error_rate=error_rate,
        health_status=health_status,
    )


def simulate_system(db: Session, system: System, traffic: float) -> SystemSimulationResponse:
    """Simulates every service in the specified system under the given traffic level."""
    started_at = time.time()
    logger.info("Simulation started [system_id=%s, traffic=%.1f]", system.id, traffic)
    service_results: List[ServiceSimulationResult] = []
    total_latency = 0.0
    bottleneck_service: Optional[str] = None
    max_utilization = -1.0

    for service in system.services:
        result = simulate_service(
            traffic=traffic,
            capacity=service.capacity,
            latency=service.latency,
            service_id=service.id,
            service_name=service.name,
        )
        service_results.append(result)
        total_latency += result.latency

        if result.health_status == "overloaded":
            record_event(
                db=db,
                type="service_overloaded",
                message=f"Service '{service.name}' is overloaded (utilization: {result.utilization * 100:.1f}%, queue: {result.queue_size})",
                service=service.name,
            )

        if result.utilization > max_utilization:
            max_utilization = result.utilization
            bottleneck_service = service.name

    if any(s.health_status == "overloaded" for s in service_results):
        overall_health = "overloaded"
    elif any(s.health_status == "degraded" for s in service_results):
        overall_health = "degraded"
    else:
        overall_health = "healthy"

    if bottleneck_service:
        record_event(
            db=db,
            type="bottleneck_detected",
            message=f"Bottleneck detected at '{bottleneck_service}' with highest utilization ({max_utilization * 100:.1f}%)",
            service=bottleneck_service,
        )

    completed_at = time.time()
    num_services = len(service_results) if service_results else 1
    average_latency = round(total_latency / num_services, 2)
    overall_error_rate = round(max((s.error_rate for s in service_results), default=0.0), 4)

    # Persist simulation run
    sim_id = f"sim-{uuid.uuid4().hex[:8]}"
    sim_run = SimulationRunModel(
        id=sim_id,
        system_id=system.id,
        started_at=started_at,
        completed_at=completed_at,
        traffic=traffic,
        system_health=overall_health,
        average_latency=average_latency,
        error_rate=overall_error_rate,
        status="completed",
    )
    db.add(sim_run)
    db.commit()

    logger.info(
        "Simulation completed [simulation_id=%s, system_id=%s, health=%s, avg_latency=%.2fms, error_rate=%.4f, bottleneck=%s]",
        sim_id,
        system.id,
        overall_health,
        average_latency,
        overall_error_rate,
        bottleneck_service or "none",
    )

    return SystemSimulationResponse(
        system_id=system.id,
        system_name=system.name,
        traffic=traffic,
        services=service_results,
        overall_system_health=overall_health,
        total_latency=round(total_latency, 2),
        bottleneck_service=bottleneck_service,
    )


def get_simulation_runs(db: Session, limit: int = 50) -> List[SimulationRun]:
    """Returns the most recent simulation runs in reverse chronological order."""
    db_runs = db.query(SimulationRunModel).order_by(SimulationRunModel.started_at.desc()).limit(limit).all()
    return [SimulationRun.model_validate(r) for r in db_runs]


def get_simulation_run(db: Session, run_id: str) -> Optional[SimulationRun]:
    """Returns a specific simulation run by id or None if not found."""
    db_run = db.query(SimulationRunModel).filter(SimulationRunModel.id == run_id).first()
    if not db_run:
        return None
    return SimulationRun.model_validate(db_run)



def simulate_request_flow(
    db: Session,
    request: Request,
    system: System,
    traffic_load: Optional[float] = None
) -> SingleRequestSimulation:
    """Simulates a single request traveling through the services in the system."""
    entry_service = system.services[0].name if system.services else None
    logger.info("Request flow started [request_id=%s, source=%s, target=%s]", request.id, request.source, request.target)
    record_event(
        db=db,
        type="request_started",
        message=f"Request '{request.id}' started from '{request.source}' to '{request.target}'",
        service=entry_service,
    )

    path: List[ServiceProcessingRecord] = []
    total_latency = 0.0
    success = True
    bottleneck_service: Optional[str] = None
    max_processing_time = -1.0

    for service in system.services:
        if service.health.lower() in ["down", "failed", "unhealthy"]:
            path.append(
                ServiceProcessingRecord(
                    service_id=service.id,
                    service_name=service.name,
                    processing_time=0.0,
                    status="failed",
                )
            )
            success = False
            
            record_event(
                db=db,
                type="request_failed",
                message=f"Request '{request.id}' failed at service '{service.name}' (service is {service.health})",
                service=service.name,
            )
            break

        if traffic_load and traffic_load > service.capacity and service.capacity > 0:
            processing_time = round(service.latency * (traffic_load / service.capacity), 2)
        else:
            processing_time = round(service.latency, 2)

        path.append(
            ServiceProcessingRecord(
                service_id=service.id,
                service_name=service.name,
                processing_time=processing_time,
                status="success",
            )
        )
        total_latency += processing_time

        if processing_time > max_processing_time:
            max_processing_time = processing_time
            bottleneck_service = service.name

    request.status = "success" if success else "failed"

    if success:
        record_event(
            db=db,
            type="request_success",
            message=f"Request '{request.id}' completed successfully in {round(total_latency, 2)}ms",
            service=request.target,
        )

    if bottleneck_service:
        record_event(
            db=db,
            type="bottleneck_detected",
            message=f"Bottleneck detected at '{bottleneck_service}' with {max_processing_time}ms latency",
            service=bottleneck_service,
        )

    logger.info(
        "Request flow finished [request_id=%s, status=%s, total_latency=%.2fms, bottleneck=%s]",
        request.id,
        request.status,
        total_latency,
        bottleneck_service or "none",
    )

    return SingleRequestSimulation(
        request=request,
        path=path,
        total_latency=round(total_latency, 2),
        success=success,
        bottleneck_service=bottleneck_service,
    )



def simulate_failure(
    db: Session,
    target_service_identifier: str,
    failure_type: str,
    severity: float = 1.0,
    system: Optional[System] = None,
    traffic: float = 100.0,
) -> FailureSimulationResponse:
    """Simulates controlled failure injection on a service and propagates impact."""
    current_system = system if system is not None else get_active_system(db)
    generated_events: List[Event] = []

    target_service = None
    for s in current_system.services:
        if s.id.lower() == target_service_identifier.lower() or s.name.lower() == target_service_identifier.lower():
            target_service = s
            break

    if not target_service:
        raise ValueError(f"Service '{target_service_identifier}' not found in system")


    upstream_ids: List[str] = []
    queue = [target_service.id.lower()]
    visited = set(queue)

    while queue:
        curr = queue.pop(0)
        for dep in current_system.dependencies:
            if dep.target.lower() == curr and dep.source.lower() not in visited:
                visited.add(dep.source.lower())
                upstream_ids.append(dep.source.lower())
                queue.append(dep.source.lower())

    affected_services: List[str] = [target_service.name]
    details: List[AffectedServiceDetail] = []
    
    total_latency = 0.0
    error_rate = 0.0
    system_health = "healthy"

    if failure_type == "service_down":
        target_service.health = "down"
        _update_service_state(db, current_system.id, target_service.id, health="down")
        system_health = "unhealthy"
        error_rate = 1.0
        
        evt1 = record_event(
            db=db,
            type="service_down",
            message=f"Service '{target_service.name}' marked down (severity: {severity})",
            service=target_service.name,
        )
        generated_events.append(evt1)

        details.append(AffectedServiceDetail(
            service_id=target_service.id, service_name=target_service.name,
            impact="Direct failure: Service is completely down and unserviceable",
            latency=0.0, error_rate=1.0, health_status="down",
        ))

        for s in current_system.services:
            if s.id.lower() in upstream_ids:
                s.health = "degraded"
                _update_service_state(db, current_system.id, s.id, health="degraded")
                affected_services.append(s.name)
                evt_dep = record_event(
                    db=db,
                    type="service_down",
                    message=f"Cascading failure: '{s.name}' cannot communicate with down dependency '{target_service.name}'",
                    service=s.name,
                )
                generated_events.append(evt_dep)
                details.append(AffectedServiceDetail(
                    service_id=s.id, service_name=s.name,
                    impact=f"Cascading failure: Downstream dependency '{target_service.name}' is unreachable",
                    latency=s.latency, error_rate=1.0, health_status="degraded",
                ))

        total_latency = sum(s.latency for s in current_system.services if s.id.lower() in upstream_ids)

    elif failure_type == "high_latency":
        latency_mult = (1.0 + severity * 2.0) if severity < 2.0 else severity
        new_latency = round(target_service.latency * latency_mult, 2)
        target_service.latency = new_latency
        target_service.health = "degraded"
        _update_service_state(db, current_system.id, target_service.id, latency=new_latency, health="degraded")
        system_health = "degraded"
        error_rate = 0.0

        evt1 = record_event(db=db, type="high_latency", message=f"High latency injected on '{target_service.name}': latency increased to {new_latency}ms", service=target_service.name)
        generated_events.append(evt1)

        evt_btl = record_event(db=db, type="bottleneck_detected", message=f"Bottleneck detected at '{target_service.name}' with elevated latency {new_latency}ms", service=target_service.name)
        generated_events.append(evt_btl)

        details.append(AffectedServiceDetail(
            service_id=target_service.id, service_name=target_service.name,
            impact=f"Direct latency spike: increased to {new_latency}ms",
            latency=new_latency, error_rate=0.0, health_status="degraded",
        ))

        for s in current_system.services:
            if s.id.lower() in upstream_ids:
                s.health = "degraded"
                _update_service_state(db, current_system.id, s.id, health="degraded")
                affected_services.append(s.name)
                details.append(AffectedServiceDetail(
                    service_id=s.id, service_name=s.name,
                    impact=f"Elevated round-trip time: Downstream '{target_service.name}' is slow",
                    latency=s.latency, error_rate=0.0, health_status="degraded",
                ))

        total_latency = sum(s.latency for s in current_system.services)

    elif failure_type == "reduced_capacity":
        reduction_ratio = min(0.9, severity if severity < 1.0 else 0.8)
        new_capacity = max(1.0, round(target_service.capacity * (1.0 - reduction_ratio), 2))
        target_service.capacity = new_capacity
        _update_service_state(db, current_system.id, target_service.id, capacity=new_capacity)
        
        evt1 = record_event(db=db, type="reduced_capacity", message=f"Capacity reduced on '{target_service.name}' from {target_service.capacity} to {new_capacity} req/s", service=target_service.name)
        generated_events.append(evt1)

        if traffic > new_capacity:
            utilization = round(traffic / new_capacity, 4)
            error_rate = round((traffic - new_capacity) / traffic, 4)
            target_latency = round(target_service.latency * utilization, 2)
            target_service.health = "overloaded"
            _update_service_state(db, current_system.id, target_service.id, health="overloaded")
            system_health = "overloaded"

            evt_ovr = record_event(db=db, type="service_overloaded", message=f"Service '{target_service.name}' overloaded due to reduced capacity", service=target_service.name)
            generated_events.append(evt_ovr)

            details.append(AffectedServiceDetail(
                service_id=target_service.id, service_name=target_service.name,
                impact=f"Overload: Capacity reduced to {new_capacity} req/s, error rate {error_rate * 100:.1f}%",
                latency=target_latency, error_rate=error_rate, health_status="overloaded",
            ))

            for s in current_system.services:
                if s.id.lower() in upstream_ids:
                    s.health = "overloaded"
                    _update_service_state(db, current_system.id, s.id, health="overloaded")
                    affected_services.append(s.name)
                    details.append(AffectedServiceDetail(
                        service_id=s.id, service_name=s.name,
                        impact=f"Backpressure & degraded success rate from downstream '{target_service.name}'",
                        latency=s.latency, error_rate=error_rate, health_status="overloaded",
                    ))
            
            total_latency = sum((target_latency if s.id.lower() == target_service.id.lower() else s.latency) for s in current_system.services)
        else:
            target_service.health = "degraded"
            _update_service_state(db, current_system.id, target_service.id, health="degraded")
            system_health = "degraded"
            error_rate = 0.0
            total_latency = sum(s.latency for s in current_system.services)
            details.append(AffectedServiceDetail(
                service_id=target_service.id, service_name=target_service.name,
                impact=f"Capacity reduced to {new_capacity} req/s (currently within traffic load {traffic} req/s)",
                latency=target_service.latency, error_rate=0.0, health_status="degraded",
            ))

    logger.warning(
        "Failure injected [service=%s, failure_type=%s, severity=%.2f, system_id=%s, affected_services=%s]",
        target_service.name,
        failure_type,
        severity,
        current_system.id,
        affected_services,
    )

    return FailureSimulationResponse(
        failure_type=failure_type,
        target_service=target_service.name,
        severity=severity,
        affected_services=affected_services,
        changed_latency=round(total_latency, 2),
        changed_error_rate=round(error_rate, 4),
        system_health=system_health,
        generated_events=generated_events,
        details=details,
    )


def simulate_recovery(
    db: Session,
    service_identifier: str,
    system: Optional[System] = None,
) -> RecoveryResponse:
    """Restores a failed/degraded service back to its healthy baseline specifications."""
    current_system = system if system is not None else get_active_system(db)
    generated_events: List[Event] = []

    if service_identifier.lower() in ["all", "system", "everything", "*"]:
        for s in current_system.services:
            spec = DEFAULT_SPECS.get(s.id.lower(), {})
            s.capacity = spec.get("capacity", s.capacity)
            s.latency = spec.get("latency", s.latency)
            s.health = "healthy"
            _update_service_state(db, current_system.id, s.id, capacity=s.capacity, latency=s.latency, health="healthy")

        evt = record_event(db=db, type="service_recovered", message="Entire system recovered to healthy baseline state", service="System")
        generated_events.append(evt)

        logger.info("All services recovered [system_id=%s, system_health=healthy]", current_system.id)

        return RecoveryResponse(
            recovered_service="All Services",
            current_system_health="healthy",
            updated_service_states=current_system.services,
            generated_events=generated_events,
        )

    target_service = None
    for s in current_system.services:
        if s.id.lower() == service_identifier.lower() or s.name.lower() == service_identifier.lower():
            target_service = s
            break

    if not target_service:
        raise ValueError(f"Service '{service_identifier}' not found in system")


    default_spec = DEFAULT_SPECS.get(target_service.id.lower(), {"capacity": 500.0, "latency": 20.0})
    target_service.capacity = default_spec.get("capacity", target_service.capacity)
    target_service.latency = default_spec.get("latency", target_service.latency)
    target_service.health = "healthy"
    _update_service_state(db, current_system.id, target_service.id, capacity=target_service.capacity, latency=target_service.latency, health="healthy")

    evt_target = record_event(db=db, type="service_recovered", message=f"Service '{target_service.name}' recovered", service=target_service.name)
    generated_events.append(evt_target)

    down_service_ids = {s.id.lower() for s in current_system.services if s.health.lower() in ["down", "failed", "unhealthy"]}

    for s in current_system.services:
        if s.id.lower() == target_service.id.lower():
            continue

        downstream_targets = [dep.target.lower() for dep in current_system.dependencies if dep.source.lower() == s.id.lower()]
        has_broken_dependency = any(target_id in down_service_ids for target_id in downstream_targets)
        
        if not has_broken_dependency and s.health != "healthy":
            spec = DEFAULT_SPECS.get(s.id.lower(), {})
            s.capacity = spec.get("capacity", s.capacity)
            s.latency = spec.get("latency", s.latency)
            s.health = "healthy"
            _update_service_state(db, current_system.id, s.id, capacity=s.capacity, latency=s.latency, health="healthy")

            evt_dep = record_event(db=db, type="service_recovered", message=f"Service '{s.name}' recovered following downstream recovery of '{target_service.name}'", service=s.name)
            generated_events.append(evt_dep)

    if any(s.health.lower() in ["down", "unhealthy", "failed"] for s in current_system.services):
        system_health = "unhealthy"
    elif any(s.health.lower() == "overloaded" for s in current_system.services):
        system_health = "overloaded"
    elif any(s.health.lower() == "degraded" for s in current_system.services):
        system_health = "degraded"
    else:
        system_health = "healthy"

    logger.info("Service recovered [service=%s, system_id=%s, resulting_health=%s]", target_service.name, current_system.id, system_health)


    return RecoveryResponse(
        recovered_service=target_service.name,
        current_system_health=system_health,
        updated_service_states=current_system.services,
        generated_events=generated_events,
    )


def get_current_simulation_snapshot(db: Session, traffic: float = 100.0) -> dict:
    """Generates a full real-time snapshot of the simulation state for WebSocket streaming."""
    system = get_active_system(db)
    service_states = []
    total_latency = 0.0
    max_utilization = -1.0
    bottleneck_service = None

    for service in system.services:
        if service.health.lower() in ["down", "unhealthy"]:
            util = 0.0
            queue = 0.0
            lat = 0.0
            err = 1.0
            health = "down"
        elif service.capacity <= 0:
            util = 1.0
            queue = traffic
            lat = round(service.latency * 2.0, 2)
            err = 1.0
            health = "overloaded"
        elif traffic > service.capacity:
            util = round(traffic / service.capacity, 4)
            queue = round(traffic - service.capacity, 2)
            lat = round(service.latency * (traffic / service.capacity), 2)
            err = round((traffic - service.capacity) / traffic, 4)
            health = "overloaded"
        else:
            util = round(traffic / service.capacity, 4)
            queue = 0.0
            lat = round(service.latency, 2)
            err = 0.0
            health = "degraded" if util >= 0.8 else service.health

        total_latency += lat
        if util > max_utilization:
            max_utilization = util
            bottleneck_service = service.name

        service_states.append({
            "id": service.id,
            "name": service.name,
            "health": health,
            "capacity": service.capacity,
            "latency": lat,
            "utilization": util,
            "queue_size": queue,
            "error_rate": err,
        })

    if any(s["health"].lower() in ["down", "unhealthy"] or s["error_rate"] >= 1.0 for s in service_states):
        system_health = "unhealthy"
    elif any(s["health"].lower() == "overloaded" for s in service_states):
        system_health = "overloaded"
    elif any(s["health"].lower() == "degraded" for s in service_states):
        system_health = "degraded"
    else:
        system_health = "healthy"

    recent_events = [
        event.model_dump() if hasattr(event, "model_dump") else dict(event)
        for event in get_all_events(db, limit=10)
    ]

    return {
        "timestamp": time.time(),
        "system_id": system.id,
        "system_name": system.name,
        "system_health": system_health,
        "total_latency": round(total_latency, 2),
        "bottleneck_service": bottleneck_service,
        "traffic": traffic,
        "service_states": service_states,
        "recent_events": recent_events,
    }
