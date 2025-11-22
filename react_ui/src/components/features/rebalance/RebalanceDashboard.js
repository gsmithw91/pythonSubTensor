
import React, { useState, useEffect } from 'react';
import * as orchestratorApi from '../../../services/orchestratorApi';

const RebalanceDashboard = () => {
  const [status, setStatus] = useState(null);
  const [rules, setRules] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchData();
  }, []);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [statusData, rulesData] = await Promise.all([
        orchestratorApi.getRebalanceStatus(),
        orchestratorApi.getRebalanceRules(),
      ]);
      setStatus(statusData);
      setRules(rulesData);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch rebalance data');
    } finally {
      setLoading(false);
    }
  };

  const handleRunNow = async (dryRun) => {
    try {
      await orchestratorApi.runRebalanceNow({ dry_run: dryRun });
      fetchData();
    } catch (err) {
      setError(err.message || 'Failed to run rebalance');
    }
  };

  if (loading) return <div>Loading...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Rebalancing Dashboard</h2>
      <div className="bg-white p-4 rounded-lg shadow-md mb-4">
        <h3 className="text-lg font-semibold">Status</h3>
        <pre>{JSON.stringify(status, null, 2)}</pre>
      </div>
      <div className="bg-white p-4 rounded-lg shadow-md">
        <h3 className="text-lg font-semibold">Rules</h3>
        <pre>{JSON.stringify(rules, null, 2)}</pre>
        <div className="mt-4 flex space-x-2">
          <button onClick={() => handleRunNow(true)} className="bg-blue-500 text-white px-3 py-1 rounded hover:bg-blue-600">Dry Run</button>
          <button onClick={() => handleRunNow(false)} className="bg-green-500 text-white px-3 py-1 rounded hover:bg-green-600">Execute</button>
        </div>
      </div>
    </div>
  );
};

export default RebalanceDashboard;
