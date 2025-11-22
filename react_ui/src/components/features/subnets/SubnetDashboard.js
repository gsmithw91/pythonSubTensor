
import React, { useState, useEffect } from 'react';
import * as orchestratorApi from '../../../services/orchestratorApi';

const SubnetDashboard = () => {
  const [registry, setRegistry] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchRegistry();
  }, []);

  const fetchRegistry = async () => {
    try {
      setLoading(true);
      const data = await orchestratorApi.getSubnetRegistry();
      setRegistry(data);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch subnet registry');
    } finally {
      setLoading(false);
    }
  };

  if (loading) return <div>Loading...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Subnet Dashboard</h2>
      <div className="bg-white p-4 rounded-lg shadow-md">
        <h3 className="text-lg font-semibold">Subnet Registry</h3>
        <ul>
          {registry.map((subnet) => (
            <li key={subnet.netuid}>{subnet.netuid}: {subnet.name}</li>
          ))}
        </ul>
      </div>
    </div>
  );
};

export default SubnetDashboard;
