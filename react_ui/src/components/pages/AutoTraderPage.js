
import React from 'react';
import OrchestratorChat from '../agent/OrchestratorChat';

const AutoTraderPage = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold text-gray-900">Auto-Trader</h1>
      
      <div className="bg-white p-6 rounded-lg shadow-md">
        <h2 className="text-xl font-semibold mb-4">Orchestrator Chat</h2>
        <OrchestratorChat />
      </div>
      
      {/* Future additions: Trading status, open positions, etc. */}
    </div>
  );
};

export default AutoTraderPage;
