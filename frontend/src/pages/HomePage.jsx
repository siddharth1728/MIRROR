import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { 
  ArrowRight, 
  Sparkles, 
  Layers, 
  Server, 
  Database, 
  Globe, 
  Check, 
  Cpu, 
  ShieldCheck, 
  CreditCard,
  Zap,
  Activity,
  GitBranch
} from 'lucide-react';
import { api } from '../services/api';

export function HomePage() {
  const navigate = useNavigate();
  const [presets, setPresets] = useState([]);
  const [selectedPresetId, setSelectedPresetId] = useState('system-1');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadPresets() {
      try {
        const systems = await api.getSystems();
        if (systems && Array.isArray(systems) && systems.length > 0) {
          setPresets(systems);
          const saved = localStorage.getItem('mirror_active_preset');
          if (saved && systems.some((s) => s.id === saved)) {
            setSelectedPresetId(saved);
          } else {
            setSelectedPresetId(systems[0].id);
          }
        }
      } catch (err) {
        console.warn('Could not load presets from backend:', err);
      } finally {
        setLoading(false);
      }
    }
    loadPresets();
  }, []);

  const handleSelectPreset = (id) => {
    setSelectedPresetId(id);
    localStorage.setItem('mirror_active_preset', id);
  };

  const handleEnterLab = () => {
    localStorage.setItem('mirror_active_preset', selectedPresetId);
    navigate(`/lab?preset=${selectedPresetId}`);
  };

  const getServiceIcon = (id, name) => {
    const key = (id || name || '').toLowerCase();
    if (key.includes('db') || key.includes('database')) return <Database size={13} />;
    if (key.includes('api') || key.includes('gateway')) return <Globe size={13} />;
    if (key.includes('auth') || key.includes('security')) return <ShieldCheck size={13} />;
    if (key.includes('payment') || key.includes('pay')) return <CreditCard size={13} />;
    return <Server size={13} />;
  };

  const selectedPresetObj = presets.find((p) => p.id === selectedPresetId);

  return (
    <div className="home-container">
      {/* Hero Header */}
      <div className="home-hero">
        <div className="hero-pill">
          <Sparkles size={14} />
          <span>Next-Generation Architecture Simulator</span>
        </div>
        
        <h1 className="hero-title">MIRROR</h1>
        
        <p className="hero-subtitle">
          Interactive Digital Twin for Distributed Software Systems
        </p>

        {/* 30-Second Value Proposition Strip */}
        <div className="home-features-strip">
          <div className="feature-pill-card">
            <Cpu size={16} color="var(--accent-cyan)" />
            <div className="feature-text">
              <strong>Deterministic Twin</strong>
              <p>Simulates real queues, latencies, and service saturation.</p>
            </div>
          </div>
          <div className="feature-pill-card">
            <Zap size={16} color="var(--accent-amber)" />
            <div className="feature-text">
              <strong>Cascading Chaos</strong>
              <p>Observe downstream outages cascade to upstream APIs.</p>
            </div>
          </div>
          <div className="feature-pill-card">
            <Activity size={16} color="var(--accent-emerald)" />
            <div className="feature-text">
              <strong>Live Telemetry & Traces</strong>
              <p>Distributed hop-by-hop latency tracing and root-cause analysis.</p>
            </div>
          </div>
        </div>
      </div>

      {/* Preset Selection Section */}
      <div className="preset-selector-section">
        <div className="preset-section-header">
          <div className="section-title-wrap">
            <Layers size={16} color="var(--accent-cyan)" />
            <h3 className="preset-section-title">Select Architecture Preset</h3>
          </div>
          <p className="preset-section-desc">
            Choose a predefined software topology to simulate load, inject failure, and inspect distributed request propagation.
          </p>
        </div>

        {/* Presets Grid */}
        <div className="presets-grid">
          {presets.map((preset) => {
            const isSelected = selectedPresetId === preset.id;
            const totalCapacity = preset.services.reduce((acc, s) => acc + s.capacity, 0);
            const totalLatency = preset.services.reduce((acc, s) => acc + s.latency, 0);

            return (
              <div
                key={preset.id}
                className={`preset-card ${isSelected ? 'preset-selected' : ''}`}
                onClick={() => handleSelectPreset(preset.id)}
              >
                <div className="preset-card-top">
                  <div className="preset-title-group">
                    <span className="preset-tag">{preset.id}</span>
                    <h4 className="preset-name">{preset.name}</h4>
                  </div>
                  <div className={`preset-radio ${isSelected ? 'radio-active' : ''}`}>
                    {isSelected && <Check size={12} />}
                  </div>
                </div>

                {/* Services Flow Preview */}
                <div className="preset-flow-preview">
                  <span className="preview-label">Topology Pipeline:</span>
                  <div className="flow-nodes-row">
                    {preset.services.map((svc, idx) => (
                      <React.Fragment key={svc.id}>
                        <div className="flow-mini-node">
                          {getServiceIcon(svc.id, svc.name)}
                          <span>{svc.name}</span>
                        </div>
                        {idx < preset.services.length - 1 && (
                          <span className="flow-mini-arrow">→</span>
                        )}
                      </React.Fragment>
                    ))}
                  </div>
                </div>

                {/* Specs Metrics Strip */}
                <div className="preset-specs-strip">
                  <div className="spec-item">
                    <span className="spec-k">Services</span>
                    <span className="spec-v">{preset.services.length} Nodes</span>
                  </div>
                  <div className="spec-item">
                    <span className="spec-k">Dependencies</span>
                    <span className="spec-v">{preset.dependencies.length} Links</span>
                  </div>
                  <div className="spec-item">
                    <span className="spec-k">Default Latency</span>
                    <span className="spec-v">{totalLatency} ms</span>
                  </div>
                  <div className="spec-item">
                    <span className="spec-k">Bottleneck Cap</span>
                    <span className="spec-v">
                      {Math.min(...preset.services.map((s) => s.capacity))} <small>req/s</small>
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        {/* Enter Lab & Run Demo Buttons */}
        <div className="preset-action-area">
          <button onClick={handleEnterLab} className="btn-enter-lab-primary">
            <span>Enter Lab</span>
            {selectedPresetObj && <span className="btn-preset-label">({selectedPresetObj.name})</span>}
            <ArrowRight size={18} />
          </button>

          <button 
            onClick={() => navigate('/lab?preset=system-1&autodemo=1')} 
            className="btn-run-demo-home"
            title="Launch automated 30-second incident & recovery scenario"
          >
            <Sparkles size={16} />
            <span>Run Quick Demo</span>
          </button>
        </div>
      </div>
    </div>
  );
}

export default HomePage;
