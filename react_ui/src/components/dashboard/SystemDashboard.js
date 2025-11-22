
import React from 'react';
import HealthWidget from '../common/HealthWidget';
import ServicesDashboard from '../services/ServicesDashboard';

const SystemDashboard = () => {
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold text-gray-900">System Dashboard</h1>
      
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-1">
          <div className="bg-white p-6 rounded-lg shadow-md">
            <h2 className="text-xl font-semibold mb-4">System Health</h2>
            <HealthWidget />
          </div>
        </div>
        
        <div className="lg:col-span-2">
          <div className="bg-white p-6 rounded-lg shadow-md">
            <h2 className="text-xl font-semibold mb-4">Core Services</h2>
            <ServicesDashboard />
          </div>
        </div>
      </div>
    </div>
  );
};

export default SystemDashboard;
