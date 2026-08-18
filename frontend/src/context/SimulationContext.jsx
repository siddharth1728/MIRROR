import React, { createContext, useContext, useState, useEffect, useCallback, useRef } from 'react';
import { api, getWebSocketUrl } from '../services/api';

const SimulationContext = createContext(null);

export function SimulationProvider({ children }) {
  const [allSystems, setAllSystems] = useState([]);
  const [activeSystemId, setActiveSystemId] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get('preset') || localStorage.getItem('mirror_active_preset') || 'system-1';
  });
  const [system, setSystem] = useState(null);
  const [systemStatus, setSystemStatus] = useState(null);
  const [simulations, setSimulations] = useState([]);
  const [events, setEvents] = useState([]);
  const [requests, setRequests] = useState([]);
  const [activeRequest, setActiveRequest] = useState(null);
  const [lastActionResult, setLastActionResult] = useState(null);
  const [loading, setLoading] = useState(true);
  const [isExecuting, setIsExecuting] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [error, setError] = useState(null);

  // Demo Mode State
  const [isDemoRunning, setIsDemoRunning] = useState(false);
  const [demoState, setDemoState] = useState(null);
  const demoAbortRef = useRef(false);

  const wsRef = useRef(null);

  // Synchronize all backend state layers for the selected system
  const refreshAll = useCallback(async (overrideSystemId) => {
    const targetSysId = overrideSystemId || activeSystemId || 'system-1';
    try {
      const [systemsData, statusData, simulationsData, eventsData] = await Promise.all([
        api.getSystems().catch(() => []),
        api.getSystemStatus(targetSysId).catch(() => null),
        api.getSimulations(30).catch(() => []),
        api.getEvents(100).catch(() => []),
      ]);

      if (systemsData && Array.isArray(systemsData) && systemsData.length > 0) {
        setAllSystems(systemsData);
        const selected = systemsData.find((s) => s.id === targetSysId) || systemsData[0];
        setSystem(selected);
      }
      if (statusData) {
        setSystemStatus(statusData);
      }
      if (simulationsData && Array.isArray(simulationsData)) {
        setSimulations(simulationsData);
      }
      if (eventsData && Array.isArray(eventsData)) {
        const sorted = [...eventsData].sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0));
        setEvents(sorted);
      }
      setError(null);
    } catch (err) {
      console.warn('Error refreshing simulation state:', err);
      setError(err.message || 'Failed to synchronize with backend.');
    } finally {
      setLoading(false);
    }
  }, [activeSystemId]);

  // Switch active preset
  const selectSystemPreset = useCallback((presetId) => {
    setActiveSystemId(presetId);
    localStorage.setItem('mirror_active_preset', presetId);
    setActiveRequest(null);
    refreshAll(presetId);
  }, [refreshAll]);

  // Trace a single request through backend simulation API
  const executeSingleRequest = useCallback(async (params = {}) => {
    try {
      const reqId = params.id || `req-${Math.random().toString(36).substring(2, 8)}`;
      const payload = {
        id: reqId,
        endpoint: params.endpoint || '/api/v1/orders',
        source: params.source || 'client',
        target: params.target || (system?.services?.[system.services.length - 1]?.id || 'database'),
        system: system || undefined,
      };
      const traceResult = await api.simulateRequestTrace(payload);
      setRequests((prev) => {
        const updated = [traceResult, ...prev.filter((r) => r.request.id !== traceResult.request.id)];
        return updated.slice(0, 50);
      });
      setActiveRequest(traceResult);
      return traceResult;
    } catch (err) {
      console.warn('Error executing request trace:', err);
      throw err;
    }
  }, [system]);

  // Initial load
  useEffect(() => {
    refreshAll().then(() => {
      executeSingleRequest({ id: 'req-init', endpoint: '/api/v1/orders' }).catch(() => {});
    });
  }, [refreshAll, executeSingleRequest]);

  // WebSocket real-time subscription with exponential backoff & cleanup
  useEffect(() => {
    let ws = null;
    let reconnectTimer = null;
    let backoffDelay = 2000;
    let isUnmounted = false;

    function connectWs() {
      if (isUnmounted) return;
      const wsUrl = getWebSocketUrl();
      try {
        ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => {
          if (!isUnmounted) {
            setWsConnected(true);
            backoffDelay = 2000; // Reset backoff on successful connection
          }
        };

        ws.onmessage = (event) => {
          if (isUnmounted) return;
          try {
            const data = JSON.parse(event.data);
            
            // Update live metrics snapshot
            if (data.system_health) {
              setSystemStatus((prev) => ({
                ...(prev || {}),
                system_health: data.system_health,
                overall_utilization: data.utilization ?? prev?.overall_utilization ?? 0,
                average_latency: data.latency ?? prev?.average_latency ?? 20,
                error_rate: data.error_rate ?? prev?.error_rate ?? 0,
                queue_size: data.queue_size ?? prev?.queue_size ?? 0,
              }));
            }

            // Ingest new events from WS
            if (data.recent_events && Array.isArray(data.recent_events) && data.recent_events.length > 0) {
              setEvents((prev) => {
                const existingIds = new Set(prev.map((e) => e.id));
                const newItems = data.recent_events.filter((e) => !existingIds.has(e.id));
                if (newItems.length === 0) return prev;
                const merged = [...newItems, ...prev];
                return merged.sort((a, b) => (b.timestamp || 0) - (a.timestamp || 0)).slice(0, 150);
              });
            }
          } catch (e) {
            console.error('Error parsing WS message:', e);
          }
        };

        ws.onclose = () => {
          if (!isUnmounted) {
            setWsConnected(false);
            reconnectTimer = setTimeout(connectWs, backoffDelay);
            backoffDelay = Math.min(10000, Math.round(backoffDelay * 1.5));
          }
        };

        ws.onerror = () => {
          if (!isUnmounted) {
            setWsConnected(false);
            if (ws && ws.readyState === WebSocket.OPEN) {
              ws.close();
            }
          }
        };
      } catch {
        if (!isUnmounted) {
          setWsConnected(false);
          reconnectTimer = setTimeout(connectWs, backoffDelay);
          backoffDelay = Math.min(10000, Math.round(backoffDelay * 1.5));
        }
      }
    }

    connectWs();

    return () => {
      isUnmounted = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) {
        ws.onclose = null;
        ws.onerror = null;
        ws.close();
      }
    };
  }, []);


  // Simulation Actions
  const executeSimulation = useCallback(async (traffic) => {
    setIsExecuting(true);
    try {
      const res = await api.runSimulation({
        traffic: Number(traffic),
        system_id: system?.id || 'system-1',
      });
      setLastActionResult({
        type: 'simulate',
        success: true,
        data: res,
        timestamp: Date.now(),
      });
      await refreshAll();
      await executeSingleRequest({
        id: `req-sim-${Math.random().toString(36).substring(2, 6)}`,
        endpoint: '/api/v1/orders/checkout',
      }).catch(() => {});
      return res;
    } catch (err) {
      setLastActionResult({
        type: 'simulate',
        success: false,
        error: err.message,
        timestamp: Date.now(),
      });
      throw err;
    } finally {
      setIsExecuting(false);
    }
  }, [refreshAll, executeSingleRequest, system]);

  const executeInjectFailure = useCallback(async ({ service, failure_type, severity, traffic }) => {
    setIsExecuting(true);
    try {
      const res = await api.injectFailure({
        service,
        failure_type,
        severity: Number(severity),
        traffic: Number(traffic || 100),
      });
      setLastActionResult({
        type: 'failure',
        success: true,
        data: res,
        timestamp: Date.now(),
      });
      await refreshAll();
      await executeSingleRequest({
        id: `req-fault-${Math.random().toString(36).substring(2, 6)}`,
        endpoint: '/api/v1/orders',
      }).catch(() => {});
      return res;
    } catch (err) {
      setLastActionResult({
        type: 'failure',
        success: false,
        error: err.message,
        timestamp: Date.now(),
      });
      throw err;
    } finally {
      setIsExecuting(false);
    }
  }, [refreshAll, executeSingleRequest]);

  const executeRecoverService = useCallback(async ({ service }) => {
    setIsExecuting(true);
    try {
      const res = await api.recoverService({ service });
      setLastActionResult({
        type: 'recover',
        success: true,
        data: res,
        timestamp: Date.now(),
      });
      await refreshAll();
      await executeSingleRequest({
        id: `req-rec-${Math.random().toString(36).substring(2, 6)}`,
        endpoint: '/api/v1/orders',
      }).catch(() => {});
      return res;
    } catch (err) {
      setLastActionResult({
        type: 'recover',
        success: false,
        error: err.message,
        timestamp: Date.now(),
      });
      throw err;
    } finally {
      setIsExecuting(false);
    }
  }, [refreshAll, executeSingleRequest]);

  // Demo Scenario Orchestration (Normal -> Traffic Spike -> Saturation -> Queue Growth -> Degradation -> Recovery)
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  const runDemoScenario = useCallback(async () => {
    if (isDemoRunning) return;
    setIsDemoRunning(true);
    demoAbortRef.current = false;

    try {
      // Step 1: Normal System Baseline (100 req/s)
      if (demoAbortRef.current) return;
      setDemoState({
        step: 1,
        totalSteps: 6,
        title: 'Normal System Baseline',
        description: 'Simulating nominal traffic load (100 req/s) across healthy distributed architecture.',
        phase: 'normal',
      });
      selectSystemPreset('system-1');
      await executeSimulation(100);
      await sleep(4000);

      // Step 2: Traffic Spike (420 req/s)
      if (demoAbortRef.current) return;
      setDemoState({
        step: 2,
        totalSteps: 6,
        title: 'Traffic Spike Ingress',
        description: 'Surging client volume to 420 req/s approaching backend capacity thresholds.',
        phase: 'spike',
      });
      await executeSimulation(420);
      await sleep(4000);

      // Step 3: Database Saturation & Throttling
      if (demoAbortRef.current) return;
      setDemoState({
        step: 3,
        totalSteps: 6,
        title: 'Database Saturation',
        description: 'Database capacity saturated under load. Injecting reduced capacity throttling.',
        phase: 'saturation',
      });
      await executeInjectFailure({
        service: 'database',
        failure_type: 'reduced_capacity',
        severity: 0.7,
        traffic: 420,
      });
      await sleep(4500);

      // Step 4: Queue Growth & Backlog Escalation
      if (demoAbortRef.current) return;
      setDemoState({
        step: 4,
        totalSteps: 6,
        title: 'Queue Backlog Escalation',
        description: 'Database processing delays trigger buffer backlog depth and latency inflation.',
        phase: 'queue',
      });
      await executeSimulation(500);
      await sleep(4500);

      // Step 5: Cascading API Degradation & Outage
      if (demoAbortRef.current) return;
      setDemoState({
        step: 5,
        totalSteps: 6,
        title: 'Cascading API Degradation',
        description: 'Unresponsive database triggers socket refusals and cascading 500 timeouts at API Gateway.',
        phase: 'outage',
      });
      await executeInjectFailure({
        service: 'database',
        failure_type: 'service_down',
        severity: 1.0,
        traffic: 500,
      });
      await sleep(5000);

      // Step 6: Automated Service Recovery & Stabilization
      if (demoAbortRef.current) return;
      setDemoState({
        step: 6,
        totalSteps: 6,
        title: 'Service Recovery & Stabilization',
        description: 'Recovering Database node and stabilizing throughput back to nominal healthy state.',
        phase: 'recovery',
      });
      await executeRecoverService({ service: 'database' });
      await executeSimulation(100);
      await sleep(3500);
    } catch (err) {
      console.warn('Demo scenario error:', err);
    } finally {
      setIsDemoRunning(false);
      setDemoState(null);
    }
  }, [isDemoRunning, selectSystemPreset, executeSimulation, executeInjectFailure, executeRecoverService]);

  const stopDemoScenario = useCallback(() => {
    demoAbortRef.current = true;
    setIsDemoRunning(false);
    setDemoState(null);
  }, []);

  const value = {
    allSystems,
    activeSystemId,
    selectSystemPreset,
    system,
    systemStatus,
    simulations,
    events,
    requests,
    activeRequest,
    setActiveRequest,
    lastActionResult,
    loading,
    isExecuting,
    wsConnected,
    error,
    isDemoRunning,
    demoState,
    runDemoScenario,
    stopDemoScenario,
    refreshAll,
    executeSimulation,
    executeInjectFailure,
    executeRecoverService,
    executeSingleRequest,
  };

  return (
    <SimulationContext.Provider value={value}>
      {children}
    </SimulationContext.Provider>
  );
}

export function useSimulation() {
  const context = useContext(SimulationContext);
  if (!context) {
    throw new Error('useSimulation must be used within a SimulationProvider');
  }
  return context;
}

export default SimulationContext;
