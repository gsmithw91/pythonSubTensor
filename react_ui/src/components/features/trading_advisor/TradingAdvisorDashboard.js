
import React, { useState } from 'react';
import * as orchestratorApi from '../../../services/orchestratorApi';

const TradingAdvisorDashboard = () => {
  const [advice, setAdvice] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleGetQuickAssessment = async () => {
    try {
      setLoading(true);
      const data = await orchestratorApi.getQuickMarketAssessment();
      setAdvice(data);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to get quick assessment');
    } finally {
      setLoading(false);
    }
  };

  const handleGetPortfolioAnalysis = async () => {
    try {
      setLoading(true);
      const data = await orchestratorApi.getPortfolioAnalysis();
      setAdvice(data);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to get portfolio analysis');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Trading Advisor</h2>
      <div className="bg-white p-4 rounded-lg shadow-md">
        <div className="flex space-x-2 mb-4">
          <button onClick={handleGetQuickAssessment} className="bg-blue-500 text-white px-3 py-1 rounded hover:bg-blue-600">Quick Assessment</button>
          <button onClick={handleGetPortfolioAnalysis} className="bg-blue-500 text-white px-3 py-1 rounded hover:bg-blue-600">Portfolio Analysis</button>
        </div>
        {loading && <div>Loading...</div>}
        {error && <div className="text-red-500">Error: {error}</div>}
        {advice && <pre className="bg-gray-100 p-2 rounded">{JSON.stringify(advice, null, 2)}</pre>}
      </div>
    </div>
  );
};

export default TradingAdvisorDashboard;
