
import React, { useState, useEffect } from 'react';
import { getHealth } from '../../services/orchestratorApi';

const HealthWidget = () => {
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchHealth = async () => {
      try {
        setLoading(true);
        const data = await getHealth();
        setHealth(data);
      } catch (error) {
        console.error("Failed to fetch health", error);
        setHealth({ status: 'error' });
      } finally {
        setLoading(false);
      }
    };

    fetchHealth();
    const interval = setInterval(fetchHealth, 60000); // Refresh every minute

    return () => clearInterval(interval);
  }, []);

  const getStatusColor = () => {
    if (!health || health.status === 'error') return 'bg-red-500';
    if (health.status === 'ok') return 'bg-green-500';
    return 'bg-yellow-500';
  };

  return (
    <div className="flex items-center space-x-2">
      <div className={`w-3 h-3 rounded-full ${getStatusColor()}`}></div>
      <span className="text-sm font-medium text-gray-700">
        {loading ? 'Loading...' : `System: ${health?.status || 'Unknown'}`}
      </span>
    </div>
  );
};

export default HealthWidget;
