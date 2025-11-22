
import React from 'react';
import PortfolioDashboard from '../dashboard/PortfolioDashboard';
import ReturnsSummaryPage from '../data/ReturnsSummaryPage';

const PortfolioUnifiedDashboard = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold text-gray-900">Portfolio Unified Dashboard</h1>
      
      <div className="bg-white p-6 rounded-lg shadow-md">
        <h2 className="text-xl font-semibold mb-4">Portfolio Overview</h2>
        <PortfolioDashboard />
      </div>
      
      <div className="bg-white p-6 rounded-lg shadow-md">
        <h2 className="text-xl font-semibold mb-4">Returns Summary</h2>
        <ReturnsSummaryPage />
      </div>
    </div>
  );
};

export default PortfolioUnifiedDashboard;
