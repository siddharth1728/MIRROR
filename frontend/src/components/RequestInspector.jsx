import React, { useState } from 'react';
import { 
  Send, 
  CheckCircle2, 
  XCircle, 
  Clock, 
  ArrowDown, 
  Layers, 
  AlertTriangle, 
  ChevronRight, 
  X, 
  Radio, 
  FileCode, 
  Activity,
  Cpu,
  Globe,
  Database,
  Server
} from 'lucide-react';
import { useSimulation } from '../context/SimulationContext';

export function RequestInspector() {
  const { requests, activeRequest, setActiveRequest, executeSingleRequest, isExecuting } = useSimulation();
  const [tracing, setTracing] = useState(false);
  const [selectedEndpoint, setSelectedEndpoint] = useState('/api/v1/orders');
  const [showModal, setShowModal] = useState(false);

  const handleTraceRequest = async () => {
    setTracing(true);
    try {
      const res = await executeSingleRequest({
        id: `req-${Math.random().toString(36).substring(2, 8)}`,
        endpoint: selectedEndpoint,
      });
      setShowModal(true);
    } catch (err) {
      console.error('Failed to trace request:', err);
    } finally {
      setTracing(false);
    }
  };

  const handleSelectRequest = (req) => {
    setActiveRequest(req);
    setShowModal(true);
  };

  const getServiceIcon = (id, name) => {
    const key = (id || name || '').toLowerCase();
    if (key.includes('db') || key.includes('database')) return <Database size={14} />;
    if (key.includes('api') || key.includes('gateway')) return <Globe size={14} />;
    return <Server size={14} />;
  };

  return (
    <div className="request-inspector-container">
      {/* Top Controls Bar */}
      <div className="request-inspector-toolbar">
        <div className="request-toolbar-left">
          <div className="endpoint-selector-wrapper">
            <span className="method-tag">GET</span>
            <select
              value={selectedEndpoint}
              onChange={(e) => setSelectedEndpoint(e.target.value)}
              className="endpoint-select"
              disabled={isExecuting || tracing}
            >
              <option value="/api/v1/orders">/api/v1/orders</option>
              <option value="/api/v1/orders/checkout">/api/v1/orders/checkout</option>
              <option value="/api/v1/system/status">/api/v1/system/status</option>
            </select>
          </div>

          <button
            className="btn-send-request"
            onClick={handleTraceRequest}
            disabled={isExecuting || tracing}
          >
            <Send size={13} className={tracing ? 'spin-icon' : ''} />
            <span>{tracing ? 'Tracing...' : 'Trace Request'}</span>
          </button>
        </div>

        <span className="request-count-badge">
          {requests.length} Traced Request{requests.length === 1 ? '' : 's'}
        </span>
      </div>

      {/* Request Log List */}
      <div className="requests-log-table-wrapper">
        {requests.length === 0 ? (
          <div className="requests-empty-state">
            <Radio size={28} className="panel-empty-icon" />
            <p>No simulated requests recorded yet. Click "Trace Request" to simulate end-to-end request journey.</p>
          </div>
        ) : (
          <table className="requests-table">
            <thead>
              <tr>
                <th style={{ width: '130px' }}>REQUEST ID</th>
                <th style={{ width: '180px' }}>ENDPOINT</th>
                <th style={{ width: '110px' }}>STATUS</th>
                <th style={{ width: '110px' }}>TOTAL LATENCY</th>
                <th style={{ width: '150px' }}>BOTTLENECK</th>
                <th style={{ width: '120px' }}>OUTCOME</th>
                <th style={{ width: '60px' }}></th>
              </tr>
            </thead>
            <tbody>
              {requests.map((item) => {
                const req = item.request;
                const isSuccess = item.success;
                const isSelected = activeRequest?.request?.id === req.id;

                return (
                  <tr
                    key={req.id}
                    className={`request-row ${isSelected ? 'row-selected' : ''} ${isSuccess ? 'row-success' : 'row-failed'}`}
                    onClick={() => handleSelectRequest(item)}
                  >
                    <td className="cell-req-id">
                      <span className="req-id-code">{req.id}</span>
                    </td>
                    <td className="cell-req-endpoint">
                      <span className="endpoint-code">{req.endpoint || '/api/v1/orders'}</span>
                    </td>
                    <td className="cell-req-status">
                      <span className={`status-code-badge ${isSuccess ? 'status-200' : 'status-500'}`}>
                        {isSuccess ? '200 OK' : '500 ERROR'}
                      </span>
                    </td>
                    <td className="cell-req-latency">
                      <Clock size={11} color="var(--text-muted)" />
                      <span>{item.total_latency.toFixed(1)} ms</span>
                    </td>
                    <td className="cell-req-bottleneck">
                      {item.bottleneck_service ? (
                        <span className="bottleneck-tag">{item.bottleneck_service}</span>
                      ) : (
                        <span className="text-muted">--</span>
                      )}
                    </td>
                    <td className="cell-req-outcome">
                      <span className={`outcome-pill ${isSuccess ? 'outcome-success' : 'outcome-failed'}`}>
                        {isSuccess ? <CheckCircle2 size={11} /> : <XCircle size={11} />}
                        <span>{isSuccess ? 'SUCCESS' : 'FAILED'}</span>
                      </span>
                    </td>
                    <td className="cell-req-action">
                      <ChevronRight size={14} color="var(--text-muted)" />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Compact Detail Panel / Modal */}
      {showModal && activeRequest && (
        <div className="inspector-modal-backdrop" onClick={() => setShowModal(false)}>
          <div className="inspector-modal-content" onClick={(e) => e.stopPropagation()}>
            {/* Modal Header */}
            <div className="inspector-modal-header">
              <div className="modal-title-group">
                <div className="modal-icon-badge">
                  <Activity size={18} color="var(--accent-cyan)" />
                </div>
                <div>
                  <div className="modal-id-row">
                    <span className="modal-req-id">{activeRequest.request.id}</span>
                    <span className={`status-code-badge ${activeRequest.success ? 'status-200' : 'status-500'}`}>
                      {activeRequest.success ? '200 OK' : '500 ERROR'}
                    </span>
                  </div>
                  <span className="modal-endpoint">{activeRequest.request.endpoint || '/api/v1/orders'}</span>
                </div>
              </div>

              <button className="btn-close-modal" onClick={() => setShowModal(false)}>
                <X size={16} />
              </button>
            </div>

            {/* Summary Metrics Strip */}
            <div className="modal-summary-strip">
              <div className="summary-chip">
                <span className="chip-label">Final Outcome</span>
                <span className={`chip-value ${activeRequest.success ? 'text-success' : 'text-danger'}`}>
                  {activeRequest.success ? 'COMPLETED (200)' : 'DROPPED / FAILED (500)'}
                </span>
              </div>
              <div className="summary-chip">
                <span className="chip-label">Total Latency</span>
                <span className="chip-value">{activeRequest.total_latency.toFixed(1)} ms</span>
              </div>
              <div className="summary-chip">
                <span className="chip-label">Bottleneck</span>
                <span className="chip-value">{activeRequest.bottleneck_service || 'None (Uniform)'}</span>
              </div>
            </div>

            {/* End-to-End Hop Flow Visualization */}
            <div className="request-flow-section">
              <h4 className="section-title">
                <span>Distributed Service Hop Flow</span>
                <span className="flow-route-hint">API Gateway ↓ Orders ↓ Database</span>
              </h4>

              <div className="flow-steps-timeline">
                {/* Client Ingress Step */}
                <div className="flow-step step-ingress">
                  <div className="step-marker">
                    <div className="marker-dot client-dot" />
                  </div>
                  <div className="step-card">
                    <div className="step-card-header">
                      <span className="step-service-name">Client Ingress</span>
                      <span className="step-time-badge">0.0 ms</span>
                    </div>
                    <span className="step-sub">Initiated from {activeRequest.request.source || 'client'}</span>
                  </div>
                </div>

                <div className="flow-hop-connector">
                  <ArrowDown size={14} />
                </div>

                {/* Service Hops */}
                {activeRequest.path.map((hop, idx) => {
                  const isBottleneck = activeRequest.bottleneck_service === hop.service_name;
                  const isFailed = hop.status === 'failed';
                  const percentage = activeRequest.total_latency > 0 
                    ? Math.round((hop.processing_time / activeRequest.total_latency) * 100)
                    : 0;

                  return (
                    <React.Fragment key={hop.service_id || idx}>
                      <div className={`flow-step ${isFailed ? 'step-failed' : isBottleneck ? 'step-bottleneck' : 'step-success'}`}>
                        <div className="step-marker">
                          <div className={`marker-dot ${isFailed ? 'marker-failed' : 'marker-success'}`} />
                        </div>

                        <div className="step-card">
                          <div className="step-card-header">
                            <div className="step-service-title">
                              {getServiceIcon(hop.service_id, hop.service_name)}
                              <strong>{hop.service_name}</strong>
                              {isBottleneck && <span className="bottleneck-pill">Bottleneck</span>}
                            </div>
                            <div className="step-time-group">
                              <span className="step-time-badge">{hop.processing_time.toFixed(1)} ms</span>
                              <span className="step-pct-badge">{percentage}%</span>
                            </div>
                          </div>

                          <div className="step-timing-bar-bg">
                            <div 
                              className={`step-timing-bar-fill ${isFailed ? 'fill-failed' : isBottleneck ? 'fill-bottleneck' : 'fill-success'}`}
                              style={{ width: `${percentage}%` }}
                            />
                          </div>

                          <div className="step-card-footer">
                            <span className="step-id-tag">{hop.service_id}</span>
                            <span className={`step-status-tag ${isFailed ? 'tag-failed' : 'tag-success'}`}>
                              Status: {hop.status.toUpperCase()}
                            </span>
                          </div>
                        </div>
                      </div>

                      {idx < activeRequest.path.length - 1 && (
                        <div className={`flow-hop-connector ${isFailed ? 'connector-failed' : ''}`}>
                          <ArrowDown size={14} />
                        </div>
                      )}
                    </React.Fragment>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default RequestInspector;
