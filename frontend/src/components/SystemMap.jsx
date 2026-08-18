import React from 'react';
import { 
  Globe, 
  Server, 
  Database, 
  Cpu, 
  CheckCircle2, 
  AlertTriangle, 
  XCircle, 
  RefreshCw, 
  ArrowRight,
  Zap,
  Radio,
  Layers
} from 'lucide-react';
import { useSimulation } from '../context/SimulationContext';

export function SystemMap() {
  const { 
    system, 
    allSystems, 
    selectSystemPreset, 
    systemStatus, 
    loading, 
    isExecuting, 
    refreshAll, 
    lastActionResult 
  } = useSimulation();


  const getServiceIcon = (id, name) => {
    const key = (id || name || '').toLowerCase();
    if (key.includes('db') || key.includes('database')) {
      return <Database size={18} />;
    }
    if (key.includes('api') || key.includes('gateway')) {
      return <Globe size={18} />;
    }
    if (key.includes('order') || key.includes('service') || key.includes('server')) {
      return <Server size={18} />;
    }
    return <Cpu size={18} />;
  };

  const getNormalizedState = (health) => {
    const h = (health || 'healthy').toLowerCase();
    if (['down', 'failed', 'unhealthy'].includes(h)) return 'failed';
    if (['degraded', 'overloaded'].includes(h)) return 'degraded';
    return 'healthy';
  };

  const calculateUtilization = (service) => {
    const state = getNormalizedState(service.health);
    if (state === 'failed') return 0;
    if (service.capacity <= 0) return 100;
    
    // Check if we have recent simulation result
    if (lastActionResult?.data?.service_metrics && lastActionResult.data.service_metrics[service.id]) {
      const u = lastActionResult.data.service_metrics[service.id].utilization;
      return Math.min(100, Math.round(u * 100));
    }
    
    const nominalTraffic = 100.0;
    const util = Math.min(100, Math.round((nominalTraffic / service.capacity) * 100));
    return util;
  };

  if (loading && !system) {
    return (
      <div className="system-map-loading">
        <RefreshCw size={24} className="spin-icon" color="var(--accent-cyan)" />
        <span>Synchronizing system topology from backend...</span>
      </div>
    );
  }

  if (!system || !system.services || system.services.length === 0) {
    return (
      <div className="system-map-empty">
        <p>No active services in current system.</p>
        <button onClick={refreshAll} className="btn-retry">
          <RefreshCw size={14} />
          <span>Reload Architecture</span>
        </button>
      </div>
    );
  }

  // Organize services based on dependency topology (API -> Orders -> Database)
  const serviceMap = new Map(system.services.map((s) => [s.id.toLowerCase(), s]));
  const dependencies = system.dependencies || [];

  // Determine top-level ordering
  const orderedServices = [];
  const visited = new Set();

  const targetIds = new Set(dependencies.map((d) => d.target.toLowerCase()));
  const root = system.services.find((s) => !targetIds.has(s.id.toLowerCase())) || system.services[0];

  if (root) {
    let curr = root;
    while (curr && !visited.has(curr.id.toLowerCase())) {
      orderedServices.push(curr);
      visited.add(curr.id.toLowerCase());
      const nextDep = dependencies.find((d) => d.source.toLowerCase() === curr.id.toLowerCase());
      curr = nextDep ? serviceMap.get(nextDep.target.toLowerCase()) : null;
    }
  }

  // Include any remaining services not in linear chain
  system.services.forEach((s) => {
    if (!visited.has(s.id.toLowerCase())) {
      orderedServices.push(s);
    }
  });

  // Identify any downstream failed services to show dependency cascade impact
  const failedServiceIds = new Set(
    system.services.filter((s) => getNormalizedState(s.health) === 'failed').map((s) => s.id.toLowerCase())
  );

  return (
    <div className="system-map-container">
      <div className="system-map-toolbar">
        <div className="system-info">
          <div className="preset-dropdown-wrap">
            <Layers size={13} color="var(--accent-cyan)" />
            <select
              value={system.id}
              onChange={(e) => selectSystemPreset(e.target.value)}
              className="preset-switch-select"
              disabled={isExecuting}
            >
              {(allSystems && allSystems.length > 0 ? allSystems : [system]).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.id})
                </option>
              ))}
            </select>
          </div>
          {systemStatus && (
            <span className={`node-status-pill state-${getNormalizedState(systemStatus.system_health)}`}>
              Health: {systemStatus.system_health.toUpperCase()}
            </span>
          )}
        </div>

        <button 
          className={`btn-sync ${isExecuting ? 'syncing' : ''}`}
          onClick={refreshAll}
          title="Synchronize state from backend"
          disabled={isExecuting}
        >
          <RefreshCw size={13} className={isExecuting ? 'spin-icon' : ''} />
          <span>{isExecuting ? 'Simulating...' : 'Sync Topology'}</span>
        </button>
      </div>

      <div className="topology-viewport">
        <div className="nodes-flow-wrapper">
          {orderedServices.map((service, index) => {
            const state = getNormalizedState(service.health);
            const util = calculateUtilization(service);
            const isLast = index === orderedServices.length - 1;
            const nextService = !isLast ? orderedServices[index + 1] : null;
            const nextState = nextService ? getNormalizedState(nextService.health) : 'healthy';
            const isLinkBroken = state === 'failed' || nextState === 'failed';

            // Check if this service depends on a failed downstream service
            const downstreamDep = dependencies.find((d) => d.source.toLowerCase() === service.id.toLowerCase());
            const hasFailedDownstream = downstreamDep && failedServiceIds.has(downstreamDep.target.toLowerCase());

            return (
              <React.Fragment key={service.id}>
                {/* Service Node Card */}
                <div className={`service-node-card state-${state} ${hasFailedDownstream && state !== 'failed' ? 'state-impacted' : ''}`}>
                  <div className="node-card-header">
                    <div className="node-icon-title">
                      <div className={`node-icon-box state-${state}`}>
                        {getServiceIcon(service.id, service.name)}
                      </div>
                      <div className="node-title-group">
                        <span className="node-service-id">{service.id}</span>
                        <h4 className="node-service-name">{service.name}</h4>
                      </div>
                    </div>

                    <div className={`node-status-pill state-${state}`}>
                      {state === 'healthy' && <CheckCircle2 size={12} />}
                      {state === 'degraded' && <AlertTriangle size={12} />}
                      {state === 'failed' && <XCircle size={12} />}
                      <span>{service.health}</span>
                    </div>
                  </div>

                  {/* Impact notice if downstream failed */}
                  {hasFailedDownstream && state !== 'failed' && (
                    <div className="dependency-impact-alert">
                      <AlertTriangle size={11} color="var(--accent-amber)" />
                      <span>Impacted by downstream failure ({downstreamDep.target})</span>
                    </div>
                  )}

                  {/* Metrics Grid */}
                  <div className="node-metrics-grid">
                    <div className="metric-box">
                      <span className="metric-label">Utilization</span>
                      <span className="metric-value">
                        {state === 'failed' ? '--' : `${util}%`}
                      </span>
                      <div className="metric-bar-bg">
                        <div 
                          className={`metric-bar-fill state-${state}`} 
                          style={{ width: `${state === 'failed' ? 0 : util}%` }} 
                        />
                      </div>
                    </div>

                    <div className="metric-box">
                      <span className="metric-label">Latency</span>
                      <span className="metric-value">
                        {state === 'failed' ? '--' : `${service.latency}ms`}
                      </span>
                    </div>

                    <div className="metric-box">
                      <span className="metric-label">Capacity</span>
                      <span className="metric-value">
                        {service.capacity} <small>req/s</small>
                      </span>
                    </div>
                  </div>
                </div>

                {/* Connecting Dependency Line between nodes */}
                {!isLast && (
                  <div className={`flow-connector ${isLinkBroken ? 'connector-broken' : `connector-${state}`}`}>
                    <div className="connector-line">
                      <div className={`flow-pulse ${state === 'healthy' && !isLinkBroken ? 'pulse-active' : ''}`} />
                    </div>
                    <div className="connector-arrow">
                      <ArrowRight size={16} />
                    </div>
                  </div>
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export default SystemMap;
