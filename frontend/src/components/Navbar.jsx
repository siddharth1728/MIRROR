import React, { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Cpu, Activity, Radio } from 'lucide-react';
import { api } from '../services/api';

export function Navbar() {
  const location = useLocation();
  const [backendHealth, setBackendHealth] = useState({ status: 'checking', message: 'Checking...' });

  useEffect(() => {
    let isMounted = true;

    async function verifyHealth() {
      try {
        const res = await api.checkHealth();
        if (isMounted) {
          if (res.status === 'ok') {
            setBackendHealth({ status: 'online', message: 'Engine Online' });
          } else {
            setBackendHealth({ status: 'offline', message: 'Engine Unhealthy' });
          }
        }
      } catch {
        if (isMounted) {
          setBackendHealth({ status: 'offline', message: 'Engine Offline' });
        }
      }
    }

    verifyHealth();
    const interval = setInterval(verifyHealth, 5000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  return (
    <header className="navbar">
      <div className="nav-brand">
        <Link to="/" style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <Cpu size={22} color="var(--accent-cyan)" />
          <span>MIRROR</span>
        </Link>
        <span className="brand-badge">Digital Twin</span>
      </div>

      <nav className="nav-links">
        <Link 
          to="/" 
          className={`nav-link ${location.pathname === '/' ? 'active' : ''}`}
        >
          Home
        </Link>
        <Link 
          to="/lab" 
          className={`nav-link ${location.pathname === '/lab' ? 'active' : ''}`}
        >
          Lab
        </Link>

        {/* Live Backend Connection Indicator */}
        <div className="health-status-badge" title="Live connection status with MIRROR backend API">
          <span className={`status-dot ${backendHealth.status}`} />
          <span style={{ color: backendHealth.status === 'online' ? 'var(--text-primary)' : 'var(--text-muted)' }}>
            {backendHealth.message}
          </span>
        </div>
      </nav>
    </header>
  );
}

export default Navbar;
