
import React, { useState, useEffect } from 'react';
import { getAlerts, clearAlerts } from '../../../services/orchestratorApi'; // Assuming these functions exist in your API client

const AlertsDashboard = () => {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchAlerts();
  }, []);

  const fetchAlerts = async () => {
    try {
      setLoading(true);
      // const data = await getAlerts(); // Uncomment when API is ready
      const data = []; // Placeholder
      setAlerts(data);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch alerts');
    } finally {
      setLoading(false);
    }
  };

  const handleClearAlerts = async () => {
    try {
      // await clearAlerts(); // Uncomment when API is ready
      fetchAlerts();
    } catch (err) {
      setError(err.message || 'Failed to clear alerts');
    }
  };

  if (loading) return <div>Loading alerts...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;

  return (
    <div className="p-4">
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-2xl font-bold">Alerts Dashboard</h2>
        <button onClick={handleClearAlerts} className="bg-red-500 text-white px-3 py-1 rounded hover:bg-red-600">Clear All Alerts</button>
      </div>
      <div className="bg-white p-4 rounded-lg shadow-md">
        {alerts.length === 0 ? (
          <p>No active alerts.</p>
        ) : (
          <ul>
            {alerts.map((alert) => (
              <li key={alert.id} className={`p-2 rounded mb-2 ${alert.severity === 'critical' ? 'bg-red-200' : 'bg-yellow-200'}`}>
                <p className="font-semibold">{alert.message}</p>
                <p className="text-sm text-gray-600">{new Date(alert.timestamp).toLocaleString()}</p>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
};

export default AlertsDashboard;
