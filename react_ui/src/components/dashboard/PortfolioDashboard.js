
import React, { useState, useEffect } from 'react';
import { getLatestPortfolioSnapshot, getPortfolioSnapshots } from '../../services/orchestratorApi';
import { PieChart, Pie, Cell, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from 'recharts';

const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042'];

const PortfolioDashboard = () => {
  const [portfolio, setPortfolio] = useState(null);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const [latestSnap, snapshotsResp] = await Promise.all([
          getLatestPortfolioSnapshot(),
          getPortfolioSnapshots(),
        ]);

        const p = latestSnap?.snapshot || latestSnap?.data || latestSnap || null;
        const h = (snapshotsResp?.snapshots || snapshotsResp?.data?.snapshots || snapshotsResp || [])
          .map((s) => ({
            timestamp: s?.timestamp || s?.time || s?.created_at || '',
            total_value: s?.total_value || s?.value || s?.portfolio_value || 0,
          }));

        setPortfolio(p);
        setHistory(h);
        setError(null);
      } catch (err) {
        setError(err.message || 'Failed to fetch portfolio data');
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, []);

  if (loading) return <div>Loading portfolio...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;
  if (!portfolio) return <div>No portfolio data available.</div>;

  const pieAssets = portfolio?.assets || portfolio?.positions || [];
  const pieData = pieAssets.map(asset => ({ name: asset.symbol || asset.name, value: asset.value || asset.amount || 0 }));

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Portfolio Dashboard</h2>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white p-4 rounded-lg shadow-md">
          <h3 className="text-lg font-semibold">Asset Allocation</h3>
          <PieChart width={400} height={400}>
            <Pie
              data={pieData}
              cx={200}
              cy={200}
              labelLine={false}
              outerRadius={80}
              fill="#8884d8"
              dataKey="value"
            >
              {pieData.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip />
            <Legend />
          </PieChart>
        </div>
        <div className="bg-white p-4 rounded-lg shadow-md">
          <h3 className="text-lg font-semibold">Portfolio History</h3>
          <LineChart
            width={500}
            height={300}
            data={history}
            margin={{ top: 5, right: 30, left: 20, bottom: 5 }}
          >
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="timestamp" />
            <YAxis />
            <Tooltip />
            <Legend />
            <Line type="monotone" dataKey="total_value" stroke="#8884d8" activeDot={{ r: 8 }} />
          </LineChart>
        </div>
      </div>
    </div>
  );
};

export default PortfolioDashboard;

