import React from 'react';
import { Server, Wifi, WifiOff, AlertTriangle, CheckCircle } from 'lucide-react';
import useComponentLogger from '../../hooks/useComponentLogger';

const SystemStatus = ({ isConnected, systemInfo }) => {
  const logger = useComponentLogger('SystemStatus');
  const getConnectionStatus = () => {
    if (isConnected) {
      return {
        icon: <Wifi className="w-4 h-4 text-green-500" />,
        text: 'Connected',
        color: 'text-green-600',
        bgColor: 'bg-green-50',
        borderColor: 'border-green-200'
      };
    } else {
      return {
        icon: <WifiOff className="w-4 h-4 text-red-500" />,
        text: 'Disconnected',
        color: 'text-red-600',
        bgColor: 'bg-red-50',
        borderColor: 'border-red-200'
      };
    }
  };

  const status = getConnectionStatus();

  return (
    <div className="bg-white rounded-lg shadow-lg p-4" data-testid="panel-system-status">
      <div className="flex items-center mb-4">
        <Server className="w-5 h-5 text-blue-600 mr-2" />
        <h3 className="text-lg font-semibold text-gray-800">System Status</h3>
      </div>

      {/* Connection Status */}
      <div className={`flex items-center p-3 rounded-lg border ${status.bgColor} ${status.borderColor} mb-4`}>
        {status.icon}
        <span className={`ml-2 font-medium ${status.color}`} data-testid="connection-text">
          {status.text}
        </span>
      </div>

      {/* System Information */}
      {systemInfo && (
        <div className="space-y-3">
          <div className="border-t pt-3">
            <h4 className="text-sm font-semibold text-gray-700 mb-2">System Information</h4>
            
            {systemInfo.orchestrator_status && (
              <div className="flex items-center justify-between py-2">
                <span className="text-sm text-gray-600">Orchestrator</span>
                <div className="flex items-center">
                  {systemInfo.orchestrator_status === 'active' ? (
                    <>
                      <CheckCircle className="w-3 h-3 text-green-500 mr-1" />
                      <span className="text-xs text-green-600">Active</span>
                    </>
                  ) : (
                    <>
                      <AlertTriangle className="w-3 h-3 text-yellow-500 mr-1" />
                      <span className="text-xs text-yellow-600">Inactive</span>
                    </>
                  )}
                </div>
              </div>
            )}

            {systemInfo.active_agents && (
              <div className="flex items-center justify-between py-2">
                <span className="text-sm text-gray-600">Active Agents</span>
                <span className="text-xs font-medium text-blue-600">
                  {systemInfo.active_agents}
                </span>
              </div>
            )}

            {systemInfo.total_workflows && (
              <div className="flex items-center justify-between py-2">
                <span className="text-sm text-gray-600">Total Workflows</span>
                <span className="text-xs font-medium text-blue-600">
                  {systemInfo.total_workflows}
                </span>
              </div>
            )}

            {systemInfo.server_uptime && (
              <div className="flex items-center justify-between py-2">
                <span className="text-sm text-gray-600">Server Uptime</span>
                <span className="text-xs text-gray-500">
                  {systemInfo.server_uptime}
                </span>
              </div>
            )}

            {systemInfo.last_updated && (
              <div className="flex items-center justify-between py-2">
                <span className="text-sm text-gray-600">Last Updated</span>
                <span className="text-xs text-gray-500">
                  {new Date(systemInfo.last_updated).toLocaleTimeString()}
                </span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Connection Help */}
      {!isConnected && (
        <div className="mt-4 p-3 bg-yellow-50 border border-yellow-200 rounded-lg">
          <div className="flex items-start">
            <AlertTriangle className="w-4 h-4 text-yellow-600 mt-0.5 mr-2 flex-shrink-0" />
            <div>
              <p className="text-sm text-yellow-800 font-medium">Connection Lost</p>
              <p className="text-xs text-yellow-700 mt-1">
                Check if the backend server is running on port 5001
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default SystemStatus;
