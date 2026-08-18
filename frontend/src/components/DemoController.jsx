import React from 'react';
import { 
  Play, 
  Square, 
  Sparkles, 
  Activity, 
  TrendingUp, 
  Flame, 
  Layers, 
  AlertOctagon, 
  CheckCircle2, 
  RefreshCw 
} from 'lucide-react';
import { useSimulation } from '../context/SimulationContext';

export function DemoController() {
  const { isDemoRunning, demoState, runDemoScenario, stopDemoScenario } = useSimulation();

  if (!isDemoRunning || !demoState) {
    return null;
  }

  const stepsList = [
    { num: 1, label: 'Normal', icon: <CheckCircle2 size={12} /> },
    { num: 2, label: 'Spike', icon: <TrendingUp size={12} /> },
    { num: 3, label: 'Saturation', icon: <Flame size={12} /> },
    { num: 4, label: 'Queue', icon: <Layers size={12} /> },
    { num: 5, label: 'API Degradation', icon: <AlertOctagon size={12} /> },
    { num: 6, label: 'Recovery', icon: <RefreshCw size={12} /> },
  ];

  const pct = Math.round((demoState.step / demoState.totalSteps) * 100);

  return (
    <div className="demo-controller-banner">
      <div className="demo-banner-top">
        <div className="demo-title-group">
          <div className="demo-live-badge">
            <span className="demo-pulse-dot" />
            <Sparkles size={13} />
            <span>DEMO MODE ACTIVE</span>
          </div>
          <h3 className="demo-step-heading">
            Step {demoState.step} of {demoState.totalSteps}: {demoState.title}
          </h3>
        </div>

        <button onClick={stopDemoScenario} className="btn-stop-demo">
          <Square size={12} />
          <span>Stop Demo</span>
        </button>
      </div>

      <p className="demo-step-desc">{demoState.description}</p>

      {/* Progress Line */}
      <div className="demo-progress-track">
        <div className="demo-progress-fill" style={{ width: `${pct}%` }} />
      </div>

      {/* Step Sequence Chips */}
      <div className="demo-steps-chips-row">
        {stepsList.map((st) => {
          const isPassed = st.num < demoState.step;
          const isCurrent = st.num === demoState.step;
          const isFuture = st.num > demoState.step;

          return (
            <div
              key={st.num}
              className={`demo-step-chip ${isCurrent ? 'chip-current' : isPassed ? 'chip-passed' : 'chip-future'}`}
            >
              <span className="chip-step-num">{st.num}</span>
              <span className="chip-step-label">{st.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default DemoController;
