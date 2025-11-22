
import React, { useState, useEffect } from 'react';
import { getHealth } from '../../services/orchestratorApi';

const SystemHealth = () => {
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchHealth = async () => {
      try {
        setLoading(true);
        const data = await getHealth();
        setHealth(data);
        setError(null);
      } catch (err) {
        setError(err.message || 'Failed to fetch system health');
      } finally {
        setLoading(false);
      }
    };

    fetchHealth();
    const interval = setInterval(fetchHealth, 30000); // Refresh every 30 seconds

    return () => clearInterval(interval);
  }, []);

  if (loading) return <div>Loading system health...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;
  if (!health) return <div>No system health data available.</div>;

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">System Health</h2>
      <div className="bg-white p-4 rounded-lg shadow-md">
        <p>Status: <span className={health.status === 'ok' ? 'text-green-500' : 'text-red-500'}>{health.status}</span></p>
        <p>Timestamp: {new Date(health.timestamp).toLocaleString()}</p>
      </div>
    </div>
  );
};

export default SystemHealth;
