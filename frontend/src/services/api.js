/**
 * MIRROR Backend API Client Service
 * Centralized communication layer connecting the frontend to MIRROR's simulation engine.
 */

export const getApiBaseUrl = () => {
  if (import.meta.env.VITE_API_URL) {
    return import.meta.env.VITE_API_URL;
  }
  const protocol = typeof window !== 'undefined' && window.location.protocol === 'https:' ? 'https:' : 'http:';
  const hostname = typeof window !== 'undefined' ? (window.location.hostname || 'localhost') : 'localhost';
  return `${protocol}//${hostname}:8000`;
};

export const getWebSocketUrl = () => {
  if (import.meta.env.VITE_WS_URL) {
    return import.meta.env.VITE_WS_URL;
  }
  const wsProtocol = typeof window !== 'undefined' && window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const hostname = typeof window !== 'undefined' ? (window.location.hostname || 'localhost') : 'localhost';
  return `${wsProtocol}//${hostname}:8000/ws/simulation`;
};

/**
 * Helper to handle fetch requests with standard error handling.
 */
async function request(endpoint, options = {}) {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${endpoint}`;
  const defaultHeaders = {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  };

  try {
    const response = await fetch(url, {
      ...options,
      headers: {
        ...defaultHeaders,
        ...options.headers,
      },
    });

    if (!response.ok) {
      let errorDetail = `HTTP ${response.status} ${response.statusText}`;
      try {
        const errorData = await response.json();
        if (errorData.detail) {
          errorDetail = typeof errorData.detail === 'string' 
            ? errorData.detail 
            : JSON.stringify(errorData.detail);
        }
      } catch {
        // Use fallback errorDetail
      }
      throw new Error(errorDetail);
    }

    return await response.json();
  } catch (err) {
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error('Backend service unavailable. Ensure FastAPI server is running on port 8000.');
    }
    throw err;
  }
}

export const api = {
  /**
   * Verifies backend connectivity and health status.
   */
  checkHealth: () => request('/health'),

  /**
   * General Root Welcome
   */
  getRoot: () => request('/'),

  /**
   * System Architecture Endpoints
   */
  getSystems: () => request('/systems'),
  getSystemById: (id) => request(`/systems/${id}`),
  getSystemStatus: (id = 'system-1') => request(`/systems/${id}/status`),

  /**
   * Simulation Execution Endpoints
   */
  runSimulation: (data) =>
    request('/simulate', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  simulateRequestTrace: (data = {}) =>
    request('/simulate/request', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  /**
   * Simulation Runs History
   */
  getSimulations: (limit = 50) => request(`/simulations?limit=${limit}`),
  getSimulationById: (id) => request(`/simulations/${id}`),

  /**
   * Events Stream
   */
  getEvents: (limit = 50) => request(`/events?limit=${limit}`),

  /**
   * Chaos & Recovery
   */
  injectFailure: (data) =>
    request('/simulate/failure', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  recoverService: (data) =>
    request('/simulate/recover', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
};

export default api;
