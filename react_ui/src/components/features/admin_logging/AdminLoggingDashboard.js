
import React, { useState, useEffect } from 'react';
import * as orchestratorApi from '../../../services/orchestratorApi';

const AdminLoggingDashboard = () => {
  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchConfig();
  }, []);

  const fetchConfig = async () => {
    try {
      setLoading(true);
      const data = await orchestratorApi.getLoggingConfig();
      setConfig(data);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch logging config');
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <div>Loading...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Admin Logging</h2>
      <div className="bg-white p-4 rounded-lg shadow-md">
        <h3 className="text-lg font-semibold">Logging Configuration</h3>
        <pre>{JSON.stringify(config, null, 2)}</pre>
      </div>
    </div>
  );
};

export default AdminLoggingDashboard;
