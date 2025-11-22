
import React, { useState, useEffect } from 'react';
import * as orchestratorApi from '../../../services/orchestratorApi';

const AlertsAdminDashboard = () => {
  const [rules, setRules] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchRules();
  }, []);

  const fetchRules = async () => {
    try {
      setLoading(true);
      const data = await orchestratorApi.listAlertRules();
      setRules(data);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch alert rules');
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <div>Loading...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Alerts Admin</h2>
      <div className="bg-white p-4 rounded-lg shadow-md">
        <h3 className="text-lg font-semibold">Alert Rules</h3>
        <ul>
          {rules.map((rule) => (
            <li key={rule.id}>{rule.name}</li>
          ))}
        </ul>
      </div>
    </div>
  );
};

export default AlertsAdminDashboard;
