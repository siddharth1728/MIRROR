import React, { useEffect } from 'react';
import { Network, Sliders, LineChart, Terminal, Route, ShieldAlert, Play, Sparkles } from 'lucide-react';
import { SimulationProvider, useSimulation } from '../context/SimulationContext';
import SystemMap from '../components/SystemMap';
import SimulationControls from '../components/SimulationControls';
import LiveMetrics from '../components/LiveMetrics';
import IncidentAnalysis from '../components/IncidentAnalysis';
import RequestInspector from '../components/RequestInspector';
import EventStream from '../components/EventStream';
import DemoController from '../components/DemoController';

function LabContent() {
  const { runDemoScenario, isDemoRunning } = useSimulation();

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get('autodemo') === '1' || params.get('demo') === 'true') {
      const timer = setTimeout(() => {
        runDemoScenario();
      }, 600);
      return () => clearTimeout(timer);
    }
  }, [runDemoScenario]);


  return (
    <div className="lab-container">
      <div className="lab-header">
        <div className="lab-title-area">
          <h1>Simulation Lab</h1>
          <p>Real-time topology canvas, execution controls, telemetry, and automated root-cause diagnostics.</p>
        </div>

        <button 
          className="btn-run-demo-main"
          onClick={runDemoScenario}
          disabled={isDemoRunning}
        >
          <Sparkles size={15} />
          <span>{isDemoRunning ? 'Demo Running...' : 'Run Demo'}</span>
        </button>
      </div>

      {/* Demo Mode Controller Banner */}
      <DemoController />

      <div className="lab-grid">
        {/* 1. System Map Panel */}
        <section className="lab-panel system-map-panel" style={{ minHeight: '380px', gridColumn: '1 / -1' }}>
          <div className="panel-header">
            <div className="panel-title">
              <Network size={16} color="var(--accent-cyan)" />
              <span>System Map</span>
            </div>
            <span className="panel-tag">Live Architecture Topology</span>
          </div>
          <SystemMap />
        </section>

        {/* 2. Simulation Controls Panel */}
        <section className="lab-panel simulation-controls-panel" style={{ minHeight: '380px', gridColumn: '1 / -1' }}>
          <div className="panel-header">
            <div className="panel-title">
              <Sliders size={16} color="var(--accent-purple)" />
              <span>Simulation Controls</span>
            </div>
            <span className="panel-tag">Live Engine Controls</span>
          </div>
          <SimulationControls />
        </section>

        {/* 3. Metrics Panel */}
        <section className="lab-panel metrics-panel" style={{ minHeight: '320px', gridColumn: '1 / -1' }}>
          <div className="panel-header">
            <div className="panel-title">
              <LineChart size={16} color="var(--accent-emerald)" />
              <span>Live Telemetry & Metrics</span>
            </div>
            <span className="panel-tag">Real-Time Performance Engine</span>
          </div>
          <LiveMetrics />
        </section>

        {/* 4. Incident Analysis Panel */}
        <section className="lab-panel incident-analysis-panel" style={{ minHeight: '340px', gridColumn: '1 / -1' }}>
          <div className="panel-header">
            <div className="panel-title">
              <ShieldAlert size={16} color="var(--accent-rose)" />
              <span>Incident Diagnostics & Causal Analysis</span>
            </div>
            <span className="panel-tag">Deterministic Root-Cause Engine</span>
          </div>
          <IncidentAnalysis />
        </section>

        {/* 5. Request Inspector Panel */}
        <section className="lab-panel request-inspector-panel" style={{ minHeight: '320px', gridColumn: '1 / -1' }}>
          <div className="panel-header">
            <div className="panel-title">
              <Route size={16} color="var(--accent-cyan)" />
              <span>Request Flow Inspector</span>
            </div>
            <span className="panel-tag">Distributed Trace Engine</span>
          </div>
          <RequestInspector />
        </section>

        {/* 6. Event Stream Panel */}
        <section className="lab-panel event-stream-panel" style={{ minHeight: '340px', gridColumn: '1 / -1' }}>
          <div className="panel-header">
            <div className="panel-title">
              <Terminal size={16} color="var(--accent-amber)" />
              <span>Live Event Stream</span>
            </div>
            <span className="panel-tag">Real-Time Observability Log</span>
          </div>
          <EventStream />
        </section>
      </div>
    </div>
  );
}

export function LabPage() {
  return (
    <SimulationProvider>
      <LabContent />
    </SimulationProvider>
  );
}

export default LabPage;
