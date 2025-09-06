import React, { useState } from 'react';
import { Activity, CheckCircle, XCircle, Clock, ChevronDown, ChevronUp } from 'lucide-react';

const AgentPanel = ({ activities }) => {
  const [expandedAgent, setExpandedAgent] = useState(null);

  const getStatusIcon = (status) => {
    switch (status) {
      case 'running':
        return <Clock className="w-4 h-4 text-yellow-500 animate-pulse" />;
      case 'completed':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'error':
        return <XCircle className="w-4 h-4 text-red-500" />;
      default:
        return <Activity className="w-4 h-4 text-gray-400" />;
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'running':
        return 'border-yellow-200 bg-yellow-50';
      case 'completed':
        return 'border-green-200 bg-green-50';
      case 'error':
        return 'border-red-200 bg-red-50';
      default:
        return 'border-gray-200 bg-gray-50';
    }
  };

  const formatTime = (timestamp) => {
    if (!timestamp) return '';
    return new Date(timestamp).toLocaleTimeString();
  };

  const toggleExpanded = (agentName) => {
    setExpandedAgent(expandedAgent === agentName ? null : agentName);
  };

  const agentNames = Object.keys(activities);

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center mb-4">
        <Activity className="w-5 h-5 text-blue-600 mr-2" />
        <h3 className="text-lg font-semibold text-gray-800">Agent Activities</h3>
      </div>

      {agentNames.length === 0 ? (
        <div className="text-center py-8 text-gray-500">
          <Activity className="w-8 h-8 mx-auto mb-2 opacity-50" />
          <p>No agent activities yet</p>
          <p className="text-sm">Send a message to see agents in action</p>
        </div>
      ) : (
        <div className="space-y-3">
          {agentNames.map((agentName) => {
            const activity = activities[agentName];
            const isExpanded = expandedAgent === agentName;
            
            return (
              <div
                key={agentName}
                className={`border rounded-lg p-3 transition-all duration-200 ${getStatusColor(activity.status)}`}
              >
                <div 
                  className="flex items-center justify-between cursor-pointer"
                  onClick={() => toggleExpanded(agentName)}
                >
                  <div className="flex items-center space-x-2">
                    {getStatusIcon(activity.status)}
                    <span className="font-medium text-gray-800 capitalize">
                      {agentName.replace('_', ' ')}
                    </span>
                  </div>
                  <div className="flex items-center space-x-2">
                    <span className="text-xs text-gray-500">
                      {activity.status}
                    </span>
                    {isExpanded ? (
                      <ChevronUp className="w-4 h-4 text-gray-400" />
                    ) : (
                      <ChevronDown className="w-4 h-4 text-gray-400" />
                    )}
                  </div>
                </div>

                {isExpanded && (
                  <div className="mt-3 pt-3 border-t border-gray-200 space-y-2">
                    {activity.command && (
                      <div>
                        <span className="text-xs font-medium text-gray-600">Command:</span>
                        <p className="text-sm text-gray-800">{activity.command}</p>
                      </div>
                    )}
                    
                    {activity.startTime && (
                      <div>
                        <span className="text-xs font-medium text-gray-600">Started:</span>
                        <p className="text-sm text-gray-800">{formatTime(activity.startTime)}</p>
                      </div>
                    )}

                    {activity.completedTime && (
                      <div>
                        <span className="text-xs font-medium text-gray-600">Completed:</span>
                        <p className="text-sm text-gray-800">{formatTime(activity.completedTime)}</p>
                      </div>
                    )}

                    {activity.response && (
                      <div>
                        <span className="text-xs font-medium text-gray-600">Response:</span>
                        <div className="text-sm text-gray-800 bg-white p-2 rounded border mt-1">
                          {activity.response.success ? (
                            <div>
                              <div className="flex items-center text-green-600 mb-1">
                                <CheckCircle className="w-3 h-3 mr-1" />
                                <span className="text-xs font-medium">Success</span>
                              </div>
                              {activity.response.message && (
                                <p className="text-xs">{activity.response.message}</p>
                              )}
                              {activity.response.result && activity.response.result.data && (
                                <div className="mt-2">
                                  <span className="text-xs font-medium text-gray-600">Data:</span>
                                  <pre className="text-xs bg-gray-50 p-2 rounded mt-1 overflow-x-auto">
                                    {JSON.stringify(activity.response.result.data, null, 2)}
                                  </pre>
                                </div>
                              )}
                            </div>
                          ) : (
                            <div>
                              <div className="flex items-center text-red-600 mb-1">
                                <XCircle className="w-3 h-3 mr-1" />
                                <span className="text-xs font-medium">Failed</span>
                              </div>
                              <p className="text-xs">{activity.response.error || 'Unknown error'}</p>
                            </div>
                          )}
                        </div>
                      </div>
                    )}

                    {activity.error && (
                      <div>
                        <span className="text-xs font-medium text-red-600">Error:</span>
                        <p className="text-sm text-red-800 bg-red-50 p-2 rounded mt-1">
                          {activity.error}
                        </p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default AgentPanel;
