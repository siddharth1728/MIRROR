import React, { useState } from 'react';
import { 
  Play, 
  Flame, 
  RotateCcw, 
  Sliders, 
  Activity, 
  CheckCircle2, 
  XCircle, 
  Cpu,
  Sparkles
} from 'lucide-react';
import { useSimulation } from '../context/SimulationContext';

export function SimulationControls() {
  const { 
    system, 
    isExecuting, 
    executeSimulation, 
    executeInjectFailure, 
    executeRecoverService, 
    runDemoScenario,
    isDemoRunning,
    lastActionResult 
  } = useSimulation();


  const [traffic, setTraffic] = useState(100);
  const [targetService, setTargetService] = useState('orders');
  const [failureType, setFailureType] = useState('reduced_capacity');
  const [severity, setSeverity] = useState(0.5);
  const [activeAction, setActiveAction] = useState(null);
  const [feedback, setFeedback] = useState(null);

  const availableServices = system?.services && system.services.length > 0
    ? system.services
    : [
        { id: 'api', name: 'API Gateway' },
        { id: 'orders', name: 'Orders Service' },
        { id: 'database', name: 'Database' },
      ];

  const handleRunSimulation = async () => {
    setActiveAction('simulate');
    setFeedback(null);
    try {
      const res = await executeSimulation(traffic);
      setFeedback({
        type: 'success',
        title: 'Simulation Completed',
        message: `Traffic load of ${traffic} req/s executed. Overall health is ${res.overall_system_health?.toUpperCase() || res.system_health?.toUpperCase()}.`,
        meta: {
          'System Health': res.overall_system_health || res.system_health,
          'Total Latency': `${(res.total_latency || res.average_latency || 0).toFixed(1)} ms`,
          'Bottleneck': res.bottleneck_service || 'None',
        },
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        title: 'Simulation Failed',
        message: err.message || 'Failed to execute traffic simulation.',
      });
    } finally {
      setActiveAction(null);
    }
  };

  const handleInjectFailure = async () => {
    setActiveAction('failure');
    setFeedback(null);
    try {
      const res = await executeInjectFailure({
        service: targetService,
        failure_type: failureType,
        severity: Number(severity),
        traffic: Number(traffic),
      });
      const affected = res.affected_services?.length ? res.affected_services.join(', ') : targetService;
      setFeedback({
        type: 'success',
        title: 'Fault Injected',
        message: `Injected '${failureType}' on '${targetService}'. Cascading impact to: [${affected}].`,
        meta: {
          'System Health': res.system_health,
          'Changed Latency': `${res.changed_latency?.toFixed(1)} ms`,
          'Changed Error Rate': `${((res.changed_error_rate || 0) * 100).toFixed(1)}%`,
          'Events Generated': res.generated_events?.length || 0,
        },
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        title: 'Fault Injection Error',
        message: err.message || 'Failed to inject fault.',
      });
    } finally {
      setActiveAction(null);
    }
  };

  const handleRecoverService = async () => {
    setActiveAction('recover');
    setFeedback(null);
    try {
      const res = await executeRecoverService({ service: targetService });
      setFeedback({
        type: 'success',
        title: 'Service Recovered',
        message: `Service '${res.recovered_service}' restored to nominal state. System health returning to ${res.current_system_health.toUpperCase()}.`,
        meta: {
          'Current Health': res.current_system_health,
          'Events Generated': res.generated_events?.length || 0,
        },
      });
    } catch (err) {
      setFeedback({
        type: 'error',
        title: 'Recovery Error',
        message: err.message || 'Failed to recover service.',
      });
    } finally {
      setActiveAction(null);
    }
  };

  return (
    <div className="sim-controls-container">
      {/* Controls Form Grid */}
      <div className="sim-controls-grid">
        {/* Section 1: Traffic Load Control */}
        <div className="control-group">
          <div className="control-label-row">
            <label htmlFor="traffic-input" className="control-label">
              <Activity size={13} color="var(--accent-cyan)" />
              <span>Simulation Traffic</span>
            </label>
            <span className="control-value-badge">{traffic} req/s</span>
          </div>
          <div className="traffic-slider-wrapper">
            <input
              id="traffic-input"
              type="range"
              min="10"
              max="1200"
              step="10"
              value={traffic}
              onChange={(e) => setTraffic(Number(e.target.value))}
              className="range-slider"
              disabled={isExecuting}
            />
            <div className="slider-ticks">
              <span>10</span>
              <span>250</span>
              <span>500</span>
              <span>750</span>
              <span>1200</span>
            </div>
          </div>
        </div>

        {/* Section 2: Fault Target Service */}
        <div className="control-group">
          <label htmlFor="target-service-select" className="control-label">
            <Cpu size={13} color="var(--accent-purple)" />
            <span>Target Service</span>
          </label>
          <select
            id="target-service-select"
            value={targetService}
            onChange={(e) => setTargetService(e.target.value)}
            className="control-select"
            disabled={isExecuting}
          >
            {availableServices.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.id})
              </option>
            ))}
          </select>
        </div>

        {/* Section 3: Failure Type */}
        <div className="control-group">
          <label htmlFor="failure-type-select" className="control-label">
            <Flame size={13} color="var(--accent-rose)" />
            <span>Failure Type</span>
          </label>
          <select
            id="failure-type-select"
            value={failureType}
            onChange={(e) => setFailureType(e.target.value)}
            className="control-select"
            disabled={isExecuting}
          >
            <option value="reduced_capacity">Reduced Capacity (Degraded)</option>
            <option value="high_latency">High Latency (Spike)</option>
            <option value="service_down">Service Down (Complete Outage)</option>
          </select>
        </div>

        {/* Section 4: Failure Severity */}
        <div className="control-group">
          <div className="control-label-row">
            <label htmlFor="severity-input" className="control-label">
              <Sliders size={13} color="var(--accent-amber)" />
              <span>Fault Severity</span>
            </label>
            <span className="control-value-badge">{Math.round(severity * 100)}%</span>
          </div>
          <input
            id="severity-input"
            type="range"
            min="0.1"
            max="1.0"
            step="0.1"
            value={severity}
            onChange={(e) => setSeverity(Number(e.target.value))}
            className="range-slider severity-slider"
            disabled={isExecuting}
          />
        </div>
      </div>

      {/* Action Buttons Bar */}
      <div className="sim-actions-bar">
        <button
          className="btn-action btn-simulate"
          onClick={handleRunSimulation}
          disabled={isExecuting}
        >
          {activeAction === 'simulate' ? (
            <div className="action-spinner" />
          ) : (
            <Play size={15} />
          )}
          <span>{activeAction === 'simulate' ? 'Simulating...' : 'Run Simulation'}</span>
        </button>

        <button
          className="btn-action btn-fault"
          onClick={handleInjectFailure}
          disabled={isExecuting}
        >
          {activeAction === 'failure' ? (
            <div className="action-spinner" />
          ) : (
            <Flame size={15} />
          )}
          <span>{activeAction === 'failure' ? 'Injecting Fault...' : 'Inject Failure'}</span>
        </button>

        <button
          className="btn-action btn-recover"
          onClick={handleRecoverService}
          disabled={isExecuting}
        >
          {activeAction === 'recover' ? (
            <div className="action-spinner" />
          ) : (
            <RotateCcw size={15} />
          )}
          <span>{activeAction === 'recover' ? 'Recovering...' : 'Recover Service'}</span>
        </button>

        <button
          className="btn-action btn-demo"
          onClick={runDemoScenario}
          disabled={isExecuting || isDemoRunning}
          title="Run repeatable end-to-end incident & recovery scenario"
        >
          <Sparkles size={15} />
          <span>{isDemoRunning ? 'Demo Active...' : 'Run Demo Scenario'}</span>
        </button>
      </div>


      {/* Live Feedback & Status Output */}
      {feedback && (
        <div className={`sim-feedback-card feedback-${feedback.type}`}>
          <div className="feedback-header">
            <div className="feedback-title-group">
              {feedback.type === 'success' ? (
                <CheckCircle2 size={16} color="var(--accent-emerald)" />
              ) : (
                <XCircle size={16} color="var(--accent-rose)" />
              )}
              <strong>{feedback.title}</strong>
            </div>
            <span className="feedback-time">{new Date().toLocaleTimeString()}</span>
          </div>

          <p className="feedback-message">{feedback.message}</p>

          {feedback.meta && (
            <div className="feedback-meta-grid">
              {Object.entries(feedback.meta).map(([key, val]) => (
                <div key={key} className="feedback-meta-item">
                  <span className="meta-k">{key}:</span>
                  <span className="meta-v">{String(val)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default SimulationControls;
