import time
from typing import List, Optional

try:
    from backend.models import (
        Service,
        System,
        ServiceSimulationResult,
        SystemSimulationResponse,
        Request,
        ServiceProcessingRecord,
        SingleRequestSimulation,
        FailureSimulationResponse,
        AffectedServiceDetail,
        RecoveryResponse,
        Event,
        get_sample_system,
    )
    from backend.events import record_event, get_all_events
except ImportError:
    from models import (
        Service,
        System,
        ServiceSimulationResult,
        SystemSimulationResponse,
        Request,
        ServiceProcessingRecord,
        SingleRequestSimulation,
        FailureSimulationResponse,
        AffectedServiceDetail,
        RecoveryResponse,
        Event,
        get_sample_system,
    )
    from events import record_event, get_all_events



# Default baseline specifications for services
DEFAULT_SPECS = {
    "api": {"name": "API Gateway", "capacity": 1000.0, "latency": 15.0},
    "orders": {"name": "Orders Service", "capacity": 500.0, "latency": 35.0},
    "database": {"name": "Database", "capacity": 200.0, "latency": 10.0},
}

# Live in-memory active system state
_active_system: System = get_sample_system()


def get_active_system() -> System:
    """Returns the current active in-memory system."""
    return _active_system


def reset_active_system() -> System:
    """Resets the active system to the clean default sample system."""
    global _active_system
    _active_system = get_sample_system()
    return _active_system


def simulate_service(traffic: float, capacity: float, latency: float, service_id: str = "", service_name: str = "") -> ServiceSimulationResult:
    """
    Simulates an individual service under a given traffic load.

    Rules:
    - When traffic <= capacity:
      The service remains healthy. Utilization is proportional,
      queue size is 0, latency is unaffected, and error rate is 0%.
    - When traffic > capacity:
      The service is overloaded. Queue size increases based on excess traffic,
      estimated latency scales up with overload ratio, and unserved traffic causes error rate to rise.
    """
    # Guard against invalid or zero capacity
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

    # Handle zero or negative traffic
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

    # Calculate utilization
    utilization = round(traffic / capacity, 4)

    if traffic <= capacity:
        # Healthy state: capacity can handle all incoming traffic
        queue_size = 0.0
        estimated_latency = round(latency, 2)
        error_rate = 0.0
        health_status = "degraded" if utilization >= 0.8 else "healthy"
    else:
        # Overloaded state: traffic exceeds capacity
        excess_traffic = traffic - capacity
        queue_size = round(excess_traffic, 2)
        
        # Latency increases proportionally with traffic overload
        load_ratio = traffic / capacity
        estimated_latency = round(latency * load_ratio, 2)
        
        # Error rate is the proportion of unhandled excess traffic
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


def simulate_system(system: System, traffic: float) -> SystemSimulationResponse:
    """
    Simulates every service in the specified system under the given traffic level.
    Generates events when a service is overloaded or when a bottleneck is detected.
    """
    service_results: List[ServiceSimulationResult] = []
    total_latency = 0.0
    bottleneck_service: Optional[str] = None
    max_utilization = -1.0

    # Run simulation for every service in the system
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

        # Generate event if service is overloaded
        if result.health_status == "overloaded":
            record_event(
                type="service_overloaded",
                message=f"Service '{service.name}' is overloaded (utilization: {result.utilization * 100:.1f}%, queue: {result.queue_size})",
                service=service.name,
            )

        # Track the bottleneck service (highest utilization)
        if result.utilization > max_utilization:
            max_utilization = result.utilization
            bottleneck_service = service.name

    # Determine overall system health
    if any(s.health_status == "overloaded" for s in service_results):
        overall_health = "overloaded"
    elif any(s.health_status == "degraded" for s in service_results):
        overall_health = "degraded"
    else:
        overall_health = "healthy"

    # Generate bottleneck event if a bottleneck service exists
    if bottleneck_service:
        record_event(
            type="bottleneck_detected",
            message=f"Bottleneck detected at '{bottleneck_service}' with highest utilization ({max_utilization * 100:.1f}%)",
            service=bottleneck_service,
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


def simulate_request_flow(
    request: Request,
    system: System,
    traffic_load: Optional[float] = None
) -> SingleRequestSimulation:
    """
    Simulates a single request traveling through the services in the system (API -> Orders -> Database).
    Generates events when a request starts, succeeds, fails, or identifies a bottleneck.
    """
    # Event: Request starts
    entry_service = system.services[0].name if system.services else None
    record_event(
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
        # If service is marked down or unhealthy, request fails at this step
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
            
            # Event: Request failed
            record_event(
                type="request_failed",
                message=f"Request '{request.id}' failed at service '{service.name}' (service is {service.health})",
                service=service.name,
            )
            break

        # Calculate processing time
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

    # Event: Request succeeded
    if success:
        record_event(
            type="request_success",
            message=f"Request '{request.id}' completed successfully in {round(total_latency, 2)}ms",
            service=request.target,
        )

    # Event: Bottleneck detected along the path
    if bottleneck_service:
        record_event(
            type="bottleneck_detected",
            message=f"Bottleneck detected at '{bottleneck_service}' with {max_processing_time}ms latency",
            service=bottleneck_service,
        )

    return SingleRequestSimulation(
        request=request,
        path=path,
        total_latency=round(total_latency, 2),
        success=success,
        bottleneck_service=bottleneck_service,
    )


def simulate_failure(
    target_service_identifier: str,
    failure_type: str,
    severity: float = 1.0,
    system: Optional[System] = None,
    traffic: float = 100.0,
) -> FailureSimulationResponse:
    """
    Simulates controlled failure injection on a service and propagates impact to dependent services.
    Supports failure types: 'service_down', 'high_latency', 'reduced_capacity'.
    """
    current_system = system if system is not None else get_active_system()
    generated_events: List[Event] = []

    # 1. Identify the target service
    target_service = None
    for s in current_system.services:
        if s.id.lower() == target_service_identifier.lower() or s.name.lower() == target_service_identifier.lower():
            target_service = s
            break

    if not target_service:
        target_service = current_system.services[-1]  # Default to last service if not matched

    # 2. Identify upstream dependent services that call the target service (direct and transitive)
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

    # 3. Apply failure rules
    if failure_type == "service_down":
        # Target service is completely down
        target_service.health = "down"
        system_health = "unhealthy"
        error_rate = 1.0
        
        evt1 = record_event(
            type="service_down",
            message=f"Service '{target_service.name}' marked down (severity: {severity})",
            service=target_service.name,
        )
        generated_events.append(evt1)

        details.append(
            AffectedServiceDetail(
                service_id=target_service.id,
                service_name=target_service.name,
                impact="Direct failure: Service is completely down and unserviceable",
                latency=0.0,
                error_rate=1.0,
                health_status="down",
            )
        )

        # Dependent upstream callers fail because downstream is unreachable
        for s in current_system.services:
            if s.id.lower() in upstream_ids:
                s.health = "degraded"
                affected_services.append(s.name)
                evt_dep = record_event(
                    type="service_down",
                    message=f"Cascading failure: '{s.name}' cannot communicate with down dependency '{target_service.name}'",
                    service=s.name,
                )
                generated_events.append(evt_dep)
                details.append(
                    AffectedServiceDetail(
                        service_id=s.id,
                        service_name=s.name,
                        impact=f"Cascading failure: Downstream dependency '{target_service.name}' is unreachable",
                        latency=s.latency,
                        error_rate=1.0,
                        health_status="degraded",
                    )
                )

        # Total latency before failing at target
        total_latency = sum(s.latency for s in current_system.services if s.id.lower() in upstream_ids)

    elif failure_type == "high_latency":
        # Increase latency by severity multiplier
        latency_mult = (1.0 + severity * 2.0) if severity < 2.0 else severity
        new_latency = round(target_service.latency * latency_mult, 2)
        target_service.latency = new_latency
        target_service.health = "degraded"
        system_health = "degraded"
        error_rate = 0.0

        evt1 = record_event(
            type="high_latency",
            message=f"High latency injected on '{target_service.name}': latency increased to {new_latency}ms",
            service=target_service.name,
        )
        generated_events.append(evt1)

        evt_btl = record_event(
            type="bottleneck_detected",
            message=f"Bottleneck detected at '{target_service.name}' with elevated latency {new_latency}ms",
            service=target_service.name,
        )
        generated_events.append(evt_btl)

        details.append(
            AffectedServiceDetail(
                service_id=target_service.id,
                service_name=target_service.name,
                impact=f"Direct latency spike: increased to {new_latency}ms",
                latency=new_latency,
                error_rate=0.0,
                health_status="degraded",
            )
        )

        for s in current_system.services:
            if s.id.lower() in upstream_ids:
                s.health = "degraded"
                affected_services.append(s.name)
                details.append(
                    AffectedServiceDetail(
                        service_id=s.id,
                        service_name=s.name,
                        impact=f"Elevated round-trip time: Downstream '{target_service.name}' is slow",
                        latency=s.latency,
                        error_rate=0.0,
                        health_status="degraded",
                    )
                )

        total_latency = sum(s.latency for s in current_system.services)

    elif failure_type == "reduced_capacity":
        # Reduce capacity by severity percentage
        reduction_ratio = min(0.9, severity if severity < 1.0 else 0.8)
        new_capacity = max(1.0, round(target_service.capacity * (1.0 - reduction_ratio), 2))
        target_service.capacity = new_capacity
        
        evt1 = record_event(
            type="reduced_capacity",
            message=f"Capacity reduced on '{target_service.name}' from {target_service.capacity} to {new_capacity} req/s (severity: {severity})",
            service=target_service.name,
        )
        generated_events.append(evt1)

        if traffic > new_capacity:
            utilization = round(traffic / new_capacity, 4)
            error_rate = round((traffic - new_capacity) / traffic, 4)
            target_latency = round(target_service.latency * utilization, 2)
            target_service.health = "overloaded"
            system_health = "overloaded"

            evt_ovr = record_event(
                type="service_overloaded",
                message=f"Service '{target_service.name}' overloaded due to reduced capacity ({new_capacity} req/s vs {traffic} req/s traffic)",
                service=target_service.name,
            )
            generated_events.append(evt_ovr)

            details.append(
                AffectedServiceDetail(
                    service_id=target_service.id,
                    service_name=target_service.name,
                    impact=f"Overload: Capacity reduced to {new_capacity} req/s, error rate {error_rate * 100:.1f}%",
                    latency=target_latency,
                    error_rate=error_rate,
                    health_status="overloaded",
                )
            )

            for s in current_system.services:
                if s.id.lower() in upstream_ids:
                    s.health = "overloaded"
                    affected_services.append(s.name)
                    details.append(
                        AffectedServiceDetail(
                            service_id=s.id,
                            service_name=s.name,
                            impact=f"Backpressure & degraded success rate from downstream '{target_service.name}'",
                            latency=s.latency,
                            error_rate=error_rate,
                            health_status="overloaded",
                        )
                    )
            
            total_latency = sum(
                (target_latency if s.id.lower() == target_service.id.lower() else s.latency)
                for s in current_system.services
            )
        else:
            target_service.health = "degraded"
            system_health = "degraded"
            error_rate = 0.0
            total_latency = sum(s.latency for s in current_system.services)
            details.append(
                AffectedServiceDetail(
                    service_id=target_service.id,
                    service_name=target_service.name,
                    impact=f"Capacity reduced to {new_capacity} req/s (currently within traffic load {traffic} req/s)",
                    latency=target_service.latency,
                    error_rate=0.0,
                    health_status="degraded",
                )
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
    service_identifier: str,
    system: Optional[System] = None,
) -> RecoveryResponse:
    """
    Restores a failed/degraded service back to its healthy baseline specifications,
    clears failure states, recalculates affected dependent services, and records recovery events.
    """
    current_system = system if system is not None else get_active_system()
    generated_events: List[Event] = []

    # Handle full system recovery
    if service_identifier.lower() in ["all", "system", "everything", "*"]:
        for s in current_system.services:
            spec = DEFAULT_SPECS.get(s.id.lower(), {})
            s.capacity = spec.get("capacity", s.capacity)
            s.latency = spec.get("latency", s.latency)
            s.health = "healthy"

        evt = record_event(
            type="service_recovered",
            message="Entire system recovered to healthy baseline state",
            service="System",
        )
        generated_events.append(evt)

        return RecoveryResponse(
            recovered_service="All Services",
            current_system_health="healthy",
            updated_service_states=current_system.services,
            generated_events=generated_events,
        )

    # 1. Identify target service to recover
    target_service = None
    for s in current_system.services:
        if s.id.lower() == service_identifier.lower() or s.name.lower() == service_identifier.lower():
            target_service = s
            break

    if not target_service:
        target_service = current_system.services[-1]

    # 2. Restore normal baseline capacity and latency
    default_spec = DEFAULT_SPECS.get(target_service.id.lower(), {"capacity": 500.0, "latency": 20.0})
    target_service.capacity = default_spec.get("capacity", target_service.capacity)
    target_service.latency = default_spec.get("latency", target_service.latency)
    target_service.health = "healthy"

    evt_target = record_event(
        type="service_recovered",
        message=f"Service '{target_service.name}' recovered: restored capacity ({target_service.capacity} req/s) and latency ({target_service.latency}ms)",
        service=target_service.name,
    )
    generated_events.append(evt_target)

    # 3. Recalculate dependent upstream services
    # If upstream services were degraded because target_service was down, check if all their dependencies are now healthy
    down_service_ids = {s.id.lower() for s in current_system.services if s.health.lower() in ["down", "failed", "unhealthy"]}

    for s in current_system.services:
        if s.id.lower() == target_service.id.lower():
            continue

        # Check downstream dependencies of service s
        downstream_targets = [dep.target.lower() for dep in current_system.dependencies if dep.source.lower() == s.id.lower()]
        
        # If none of its downstream dependencies are down/unhealthy, restore service to healthy
        has_broken_dependency = any(target_id in down_service_ids for target_id in downstream_targets)
        
        if not has_broken_dependency and s.health != "healthy":
            spec = DEFAULT_SPECS.get(s.id.lower(), {})
            s.capacity = spec.get("capacity", s.capacity)
            s.latency = spec.get("latency", s.latency)
            s.health = "healthy"

            evt_dep = record_event(
                type="service_recovered",
                message=f"Service '{s.name}' recovered following downstream recovery of '{target_service.name}'",
                service=s.name,
            )
            generated_events.append(evt_dep)

    # 4. Calculate current system health
    if any(s.health.lower() in ["down", "unhealthy", "failed"] for s in current_system.services):
        system_health = "unhealthy"
    elif any(s.health.lower() == "overloaded" for s in current_system.services):
        system_health = "overloaded"
    elif any(s.health.lower() == "degraded" for s in current_system.services):
        system_health = "degraded"
    else:
        system_health = "healthy"

    return RecoveryResponse(
        recovered_service=target_service.name,
        current_system_health=system_health,
        updated_service_states=current_system.services,
        generated_events=generated_events,
    )


def get_current_simulation_snapshot(traffic: float = 100.0) -> dict:
    """
    Generates a full real-time snapshot of the simulation state for WebSocket streaming.
    Includes system health, service states, utilization, latency, queue sizes, error rates, and recent events.
    """
    system = get_active_system()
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

    # Overall system health
    if any(s["health"].lower() in ["down", "unhealthy"] or s["error_rate"] >= 1.0 for s in service_states):
        system_health = "unhealthy"
    elif any(s["health"].lower() == "overloaded" for s in service_states):
        system_health = "overloaded"
    elif any(s["health"].lower() == "degraded" for s in service_states):
        system_health = "degraded"
    else:
        system_health = "healthy"

    # Fetch recent events
    recent_events = [
        event.model_dump() if hasattr(event, "model_dump") else dict(event)
        for event in get_all_events(limit=10)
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

