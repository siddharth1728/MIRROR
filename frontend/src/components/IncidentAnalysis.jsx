import React from 'react';
import { 
  ShieldAlert, 
  AlertTriangle, 
  CheckCircle2, 
  XCircle, 
  ArrowDown, 
  Flame, 
  Activity, 
  Clock, 
  Cpu, 
  Layers,
  Zap,
  Info,
  Server
} from 'lucide-react';
import { useSimulation } from '../context/SimulationContext';

export function IncidentAnalysis() {
  const { system, systemStatus, lastActionResult, events, simulations } = useSimulation();

  // Baseline system latency (sum of service nominal latencies, usually 15 + 35 + 10 = 60ms)
  const baselineLatency = system?.services?.reduce((acc, s) => acc + (s.latency || 0), 0) || 60.0;
  const currentHealth = systemStatus?.system_health || 'healthy';
  const isHealthy = currentHealth === 'healthy' && (!lastActionResult || lastActionResult.success !== false);

  // Active metrics
  const currentLatency = systemStatus?.average_latency ?? (lastActionResult?.data?.average_latency ?? baselineLatency);
  const currentErrorRate = systemStatus?.error_rate ?? (lastActionResult?.data?.error_rate ?? 0.0);
  const latencyDelta = Math.max(0, currentLatency - baselineLatency);
  const latencyDeltaPct = baselineLatency > 0 ? Math.round((latencyDelta / baselineLatency) * 100) : 0;

  // Identify failed and degraded services
  const failedServices = systemStatus?.failed_services || 
    (system?.services?.filter((s) => ['down', 'failed', 'unhealthy'].includes((s.health || '').toLowerCase())).map((s) => s.name)) || [];
  
  const degradedServices = systemStatus?.degraded_services || 
    (system?.services?.filter((s) => ['degraded', 'overloaded'].includes((s.health || '').toLowerCase())).map((s) => s.name)) || [];

  const affectedServices = Array.from(new Set([...failedServices, ...degradedServices]));

  // Determine Primary Bottleneck
  const primaryBottleneck = lastActionResult?.data?.bottleneck_service ||
    failedServices[0] ||
    degradedServices[0] ||
    (system?.services && system.services.length > 0 ? system.services[system.services.length - 1].name : 'Database');

  // Determine Incident Severity Status
  let incidentStatus = 'SYSTEM NOMINAL';
  let incidentSeverityClass = 'nominal';
  if (failedServices.length > 0 || currentErrorRate >= 0.5) {
    incidentStatus = 'CRITICAL OUTAGE';
    incidentSeverityClass = 'critical';
  } else if (currentErrorRate > 0 || currentHealth === 'unhealthy' || currentHealth === 'failed') {
    incidentStatus = 'MAJOR INCIDENT';
    incidentSeverityClass = 'major';
  } else if (currentHealth === 'degraded' || latencyDelta > 20) {
    incidentStatus = 'PERFORMANCE DEGRADATION';
    incidentSeverityClass = 'degraded';
  }

  // Deterministic Root Cause Derivation
  let rootCause = 'All distributed services are operating within nominal thresholds and dependencies are responsive.';
  let causalChain = [];

  const lastAction = lastActionResult;
  const trafficLoad = lastAction?.data?.traffic || simulations?.[0]?.traffic || 100;

  if (lastAction?.type === 'failure') {
    const target = lastAction.data?.target_service || failedServices[0] || 'Database';
    const failType = lastAction.data?.failure_type || 'service_down';
    
    if (failType === 'service_down') {
      rootCause = `Controlled chaos fault: '${target}' experienced a complete service outage (connection refused). Upstream dependencies failed to establish socket connections.`;
      causalChain = [
        {
          title: `Fault Injection: Outage`,
          detail: `Simulated total outage on '${target}'`,
          type: 'origin',
        },
        {
          title: `${target} Failure`,
          detail: `Node unreachable, 100% request failure at target`,
          type: 'root',
        },
        {
          title: `Upstream Dependency Degradation`,
          detail: `Dependent callers (Orders / API) blocked waiting for downstream socket`,
          type: 'propagation',
        },
        {
          title: `Ingress Request Dropped (500s)`,
          detail: `Edge API gateway returns error responses to clients`,
          type: 'impact',
        },
      ];
    } else if (failType === 'high_latency') {
      rootCause = `Controlled chaos fault: High latency injected into '${target}'. Severe execution delay propagating backpressure upstream.`;
      causalChain = [
        {
          title: `Fault Injection: Latency Spike`,
          detail: `Simulated high latency on '${target}'`,
          type: 'origin',
        },
        {
          title: `${target} Processing Delay`,
          detail: `Hop latency inflated to ${currentLatency.toFixed(1)}ms`,
          type: 'root',
        },
        {
          title: `Connection Pool Exhaustion`,
          detail: `Upstream services saturate thread pools waiting for response`,
          type: 'propagation',
        },
        {
          title: `Client Latency Degradation`,
          detail: `End-to-end response time increased by +${latencyDelta.toFixed(1)}ms (+${latencyDeltaPct}%)`,
          type: 'impact',
        },
      ];
    } else {
      rootCause = `Controlled chaos fault: Capacity degradation on '${target}'. Effective throughput throttled below demand.`;
      causalChain = [
        {
          title: `Fault Injection: Reduced Capacity`,
          detail: `Throttled capacity on '${target}'`,
          type: 'origin',
        },
        {
          title: `${target} Queue Saturation`,
          detail: `Service queue exceeded processing threshold`,
          type: 'root',
        },
        {
          title: `Cascading Backpressure`,
          detail: `Upstream callers forced into backpressure delay`,
          type: 'propagation',
        },
        {
          title: `Throughput Degradation`,
          detail: `End-to-end request latency degraded to ${currentLatency.toFixed(1)}ms`,
          type: 'impact',
        },
      ];
    }
  } else if (trafficLoad > 300 || latencyDelta > 20 || currentErrorRate > 0) {
    rootCause = `Traffic volume (${trafficLoad} req/s) exceeded the processing capacity of '${primaryBottleneck}'. Concurrency buffers saturated, triggering latency inflation and queue build-up.`;
    causalChain = [
      {
        title: `Traffic Surge (${trafficLoad} req/s)`,
        detail: `Ingress volume exceeded nominal operating baseline`,
        type: 'origin',
      },
      {
        title: `${primaryBottleneck} Saturation`,
        detail: `Processing capacity overwhelmed by load demand`,
        type: 'root',
      },
      {
        title: `Inter-Service Queue Backlog`,
        detail: `Buffer depth escalated with ${Math.round(systemStatus?.queue_size || 0)} queued requests`,
        type: 'propagation',
      },
      {
        title: `Cascading Gateway Timeouts`,
        detail: `Average latency escalated by +${latencyDelta.toFixed(1)}ms`,
        type: 'impact',
      },
    ];
  } else {
    // Nominal chain
    causalChain = [
      {
        title: `Traffic Ingress (${trafficLoad} req/s)`,
        detail: `Client traffic within system envelope`,
        type: 'origin',
      },
      {
        title: `API Gateway Ingress`,
        detail: `Fast routing & auth verification`,
        type: 'nominal',
      },
      {
        title: `Orders Processing`,
        detail: `Nominal queue depth and latency`,
        type: 'nominal',
      },
      {
        title: `Database Persistence`,
        detail: `Fast query resolution (nominal latency)`,
        type: 'nominal',
      },
    ];
  }

  return (
    <div className="incident-analysis-container">
      {/* Top Banner Status Bar */}
      <div className={`incident-banner banner-${incidentSeverityClass}`}>
        <div className="incident-status-group">
          {incidentSeverityClass === 'nominal' ? (
            <CheckCircle2 size={18} color="var(--accent-emerald)" />
          ) : incidentSeverityClass === 'critical' ? (
            <XCircle size={18} color="var(--accent-rose)" />
          ) : (
            <AlertTriangle size={18} color="var(--accent-amber)" />
          )}
          <div className="incident-title-text">
            <span className="incident-status-label">INCIDENT STATUS</span>
            <h3 className="incident-status-heading">{incidentStatus}</h3>
          </div>
        </div>

        <div className="incident-badge-group">
          {affectedServices.length > 0 ? (
            <span className="incident-affected-pill">
              {affectedServices.length} Service{affectedServices.length === 1 ? '' : 's'} Impacted
            </span>
          ) : (
            <span className="incident-healthy-pill">All Services Healthy</span>
          )}
        </div>
      </div>

      {/* 2-Column Grid: Left Diagnostics / Right Causal Chain */}
      <div className="incident-analysis-grid">
        {/* Left Column: Deterministic Diagnosis */}
        <div className="incident-diagnostics-card">
          <div className="card-section-title">
            <ShieldAlert size={14} color="var(--accent-cyan)" />
            <span>Root Cause Diagnostics</span>
          </div>

          {/* Root Cause Text */}
          <div className="root-cause-box">
            <span className="box-sublabel">DETERMINISTIC ROOT CAUSE</span>
            <p className="root-cause-text">{rootCause}</p>
          </div>

          {/* Incident Impact Metrics Strip */}
          <div className="incident-impact-grid">
            {/* Primary Bottleneck */}
            <div className="impact-box">
              <span className="impact-label">Primary Bottleneck</span>
              <span className="impact-val highlight-amber">{primaryBottleneck}</span>
            </div>

            {/* Affected Services */}
            <div className="impact-box">
              <span className="impact-label">Affected Services</span>
              <span className="impact-val">
                {affectedServices.length > 0 ? affectedServices.join(', ') : 'None (Nominal)'}
              </span>
            </div>

            {/* Latency Impact */}
            <div className="impact-box">
              <span className="impact-label">Latency Impact</span>
              <span className={`impact-val ${latencyDelta > 10 ? 'highlight-rose' : ''}`}>
                {latencyDelta > 0 ? `+${latencyDelta.toFixed(1)} ms (+${latencyDeltaPct}%)` : 'Nominal (0 ms)'}
              </span>
            </div>

            {/* Error Rate Impact */}
            <div className="impact-box">
              <span className="impact-label">Error Rate Impact</span>
              <span className={`impact-val ${currentErrorRate > 0 ? 'highlight-rose' : ''}`}>
                {(currentErrorRate * 100).toFixed(1)}%
              </span>
            </div>
          </div>
        </div>

        {/* Right Column: Visual Causal Propagation Chain */}
        <div className="incident-causal-card">
          <div className="card-section-title">
            <Flame size={14} color="var(--accent-rose)" />
            <span>Causal Propagation Chain</span>
          </div>

          <div className="causal-chain-timeline">
            {causalChain.map((step, idx) => {
              const isLast = idx === causalChain.length - 1;
              const typeClass = `chain-step-${step.type}`;

              return (
                <React.Fragment key={step.title + idx}>
                  <div className={`causal-step ${typeClass}`}>
                    <div className="causal-marker-col">
                      <div className="causal-dot" />
                    </div>
                    <div className="causal-step-content">
                      <div className="causal-step-header">
                        <span className="causal-step-num">0{idx + 1}</span>
                        <strong className="causal-step-title">{step.title}</strong>
                      </div>
                      <p className="causal-step-detail">{step.detail}</p>
                    </div>
                  </div>

                  {!isLast && (
                    <div className="causal-hop-arrow">
                      <ArrowDown size={13} />
                    </div>
                  )}
                </React.Fragment>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}

export default IncidentAnalysis;
