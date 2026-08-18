import React, { useState } from 'react';
import { 
  Terminal, 
  AlertTriangle, 
  XCircle, 
  Info, 
  AlertCircle, 
  RefreshCw, 
  Search, 
  Clock
} from 'lucide-react';
import { useSimulation } from '../context/SimulationContext';

export function EventStream() {
  const { events, loading, isExecuting, refreshAll } = useSimulation();
  const [filterSeverity, setFilterSeverity] = useState('ALL');
  const [searchTerm, setSearchTerm] = useState('');

  // Helper to determine normalized severity from event properties
  const getEventSeverity = (event) => {
    const type = (event.type || '').toLowerCase();
    const msg = (event.message || '').toLowerCase();

    if (type.includes('failed') || type.includes('down') || type === 'service_failed' || type === 'request_failed') {
      return 'CRITICAL';
    }
    if (type.includes('error') || msg.includes('error') || msg.includes('dropped') || msg.includes('500')) {
      return 'ERROR';
    }
    if (
      type.includes('overloaded') || 
      type.includes('bottleneck') || 
      type.includes('degraded') || 
      type.includes('reduced_capacity') || 
      type.includes('high_latency')
    ) {
      return 'WARNING';
    }
    return 'INFO';
  };

  // Filter events based on selected severity and search query
  const filteredEvents = (events || []).filter((evt) => {
    const sev = getEventSeverity(evt);
    if (filterSeverity !== 'ALL' && sev !== filterSeverity) {
      return false;
    }
    if (searchTerm.trim() !== '') {
      const query = searchTerm.toLowerCase();
      const matchType = (evt.type || '').toLowerCase().includes(query);
      const matchMsg = (evt.message || '').toLowerCase().includes(query);
      const matchSvc = (evt.service || '').toLowerCase().includes(query);
      const matchSev = sev.toLowerCase().includes(query);
      return matchType || matchMsg || matchSvc || matchSev;
    }
    return true;
  });

  const getSeverityBadge = (sev) => {
    switch (sev) {
      case 'CRITICAL':
        return (
          <span className="event-sev-badge sev-critical">
            <XCircle size={11} />
            <span>CRITICAL</span>
          </span>
        );
      case 'ERROR':
        return (
          <span className="event-sev-badge sev-error">
            <AlertCircle size={11} />
            <span>ERROR</span>
          </span>
        );
      case 'WARNING':
        return (
          <span className="event-sev-badge sev-warning">
            <AlertTriangle size={11} />
            <span>WARNING</span>
          </span>
        );
      case 'INFO':
      default:
        return (
          <span className="event-sev-badge sev-info">
            <Info size={11} />
            <span>INFO</span>
          </span>
        );
    }
  };

  const formatTimestamp = (ts) => {
    if (!ts) return '--:--:--';
    const d = new Date(ts * 1000);
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit', fractionalSecondDigits: 3 });
  };

  return (
    <div className="event-stream-container">
      {/* Event Stream Toolbar */}
      <div className="event-stream-toolbar">
        <div className="event-filter-tabs">
          {['ALL', 'CRITICAL', 'ERROR', 'WARNING', 'INFO'].map((sev) => (
            <button
              key={sev}
              className={`filter-tab ${filterSeverity === sev ? 'active' : ''} tab-${sev.toLowerCase()}`}
              onClick={() => setFilterSeverity(sev)}
            >
              <span>{sev}</span>
              {sev !== 'ALL' && (
                <span className="tab-count">
                  {(events || []).filter((e) => getEventSeverity(e) === sev).length}
                </span>
              )}
            </button>
          ))}
        </div>

        <div className="event-toolbar-controls">
          <div className="search-box">
            <Search size={13} color="var(--text-muted)" />
            <input
              type="text"
              placeholder="Filter events..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="search-input"
            />
          </div>

          <button onClick={refreshAll} className="btn-event-refresh" title="Reload events from database" disabled={isExecuting}>
            <RefreshCw size={12} className={isExecuting ? 'spin-icon' : ''} />
          </button>
        </div>
      </div>

      {/* Events Table / Log Viewport */}
      <div className="event-stream-viewport">
        {loading && events.length === 0 ? (
          <div className="events-empty-state">
            <RefreshCw size={20} className="spin-icon" color="var(--accent-cyan)" />
            <span>Streaming simulation events...</span>
          </div>
        ) : filteredEvents.length === 0 ? (
          <div className="events-empty-state">
            <Terminal size={32} className="panel-empty-icon" />
            <p>No events found matching filter criteria.</p>
          </div>
        ) : (
          <table className="event-stream-table">
            <thead>
              <tr>
                <th style={{ width: '130px' }}>TIMESTAMP</th>
                <th style={{ width: '105px' }}>SEVERITY</th>
                <th style={{ width: '170px' }}>EVENT TYPE</th>
                <th style={{ width: '130px' }}>SERVICE</th>
                <th>MESSAGE</th>
              </tr>
            </thead>
            <tbody>
              {filteredEvents.map((event) => {
                const sev = getEventSeverity(event);
                return (
                  <tr key={event.id || `evt-${event.timestamp}-${Math.random()}`} className={`event-row sev-row-${sev.toLowerCase()}`}>
                    <td className="cell-timestamp">
                      <Clock size={11} color="var(--text-muted)" />
                      <span>{formatTimestamp(event.timestamp)}</span>
                    </td>
                    <td className="cell-severity">
                      {getSeverityBadge(sev)}
                    </td>
                    <td className="cell-type">
                      <span className="event-type-tag">{event.type}</span>
                    </td>
                    <td className="cell-service">
                      {event.service ? (
                        <span className="event-service-tag">{event.service}</span>
                      ) : (
                        <span className="event-service-global">system</span>
                      )}
                    </td>
                    <td className="cell-message">
                      <span className="event-message-text">{event.message}</span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Stream Footer Info */}
      <div className="event-stream-footer">
        <span>Displaying {filteredEvents.length} of {events.length} recorded events</span>
        <span className="stream-badge">Live Event Telemetry</span>
      </div>
    </div>
  );
}

export default EventStream;
