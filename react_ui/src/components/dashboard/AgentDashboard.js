
import React from 'react';
import AgentWorkflowPanel from '../agent/AgentWorkflowPanel';

const AgentDashboard = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold text-gray-900">Agent Dashboard</h1>
      
      <div className="bg-white p-6 rounded-lg shadow-md">
        <h2 className="text-xl font-semibold mb-4">Agent & Workflow Control</h2>
        <AgentWorkflowPanel />
      </div>
      
      {/* Future additions: Agent status, recent tasks, etc. */}
    </div>
  );
};

export default AgentDashboard;
