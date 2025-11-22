/**
 * Agent Status Card - Reusable Agent Status Component
 * Displays agent status information in a consistent format
 */

import React from 'react';
import { Bot, CheckCircle, XCircle, AlertTriangle, Clock, Play, Square } from 'lucide-react';

const AgentStatusCard = ({ 
  agentName, 
  status, 
  capabilities = [], 
  metrics = {},
  lastExecution = null,
  onExecute = null,
  onStop = null,
  className = ''
}) => {
  const getStatusColor = (status) => {
    switch (status) {
      case 'active':
      case 'healthy':
        return 'text-green-600 bg-green-100 border-green-200';
      case 'busy':
      case 'executing':
        return 'text-blue-600 bg-blue-100 border-blue-200';
      case 'error':
      case 'failed':
        return 'text-red-600 bg-red-100 border-red-200';
      case 'idle':
        return 'text-yellow-600 bg-yellow-100 border-yellow-200';
      default:
        return 'text-gray-600 bg-gray-100 border-gray-200';
    }
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'active':
      case 'healthy':
        return <CheckCircle className="w-4 h-4" />;
      case 'busy':
      case 'executing':
        return <Clock className="w-4 h-4 animate-spin" />;
      case 'error':
      case 'failed':
        return <XCircle className="w-4 h-4" />;
      case 'idle':
        return <AlertTriangle className="w-4 h-4" />;
      default:
        return <Bot className="w-4 h-4" />;
    }
  };

  const formatTimestamp = (timestamp) => {
    if (!timestamp) return 'Never';
    const date = new Date(timestamp);
    return date.toLocaleTimeString();
  };

  const formatMetric = (value, suffix = '') => {
    if (typeof value === 'number') {
      return value.toFixed(value < 10 ? 1 : 0) + suffix;
    }
    return value || 'N/A';
  };

  const getSuccessRate = () => {
    if (!metrics.totalExecutions || metrics.totalExecutions === 0) return 0;
    return Math.round((metrics.successfulExecutions / metrics.totalExecutions) * 100);
  };

  const canExecute = status !== 'busy' && status !== 'executing' && onExecute;
  const canStop = (status === 'busy' || status === 'executing') && onStop;

  return (
    <div className={`bg-white rounded-lg border shadow-sm p-4 transition-all hover:shadow-md ${className}`}>
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center space-x-3">
          <div className={`p-2 rounded-full border ${getStatusColor(status)}`}>
            {getStatusIcon(status)}
          </div>
          <div>
            <h3 className="font-medium text-gray-900">{agentName}</h3>
            <p className="text-sm text-gray-500">
              {capabilities.length > 0 
                ? `${capabilities.length} capabilities`
                : 'Agent'
              }
            </p>
          </div>
        </div>
        
        <div className="flex items-center space-x-2">
          <span className={`px-2 py-1 rounded-full text-xs font-medium border ${getStatusColor(status)}`}>
            {status || 'unknown'}
          </span>
        </div>
      </div>

      {/* Metrics */}
      {metrics && Object.keys(metrics).length > 0 && (
        <div className="grid grid-cols-3 gap-2 mb-3">
          <div className="text-center">
            <p className="text-lg font-semibold text-gray-900">
              {formatMetric(metrics.totalExecutions || 0)}
            </p>
            <p className="text-xs text-gray-500">Executions</p>
          </div>
          
          <div className="text-center">
            <p className="text-lg font-semibold text-gray-900">
              {formatMetric(getSuccessRate(), '%')}
            </p>
            <p className="text-xs text-gray-500">Success Rate</p>
          </div>
          
          <div className="text-center">
            <p className="text-lg font-semibold text-gray-900">
              {formatMetric(metrics.avgExecutionTime || 0, 'ms')}
            </p>
            <p className="text-xs text-gray-500">Avg Time</p>
          </div>
        </div>
      )}

      {/* Last Execution */}
      {lastExecution && (
        <div className="mb-3 p-2 bg-gray-50 rounded-lg">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-900">
                Last: {lastExecution.command}
              </p>
              <p className="text-xs text-gray-500">
                {formatTimestamp(lastExecution.timestamp)}
              </p>
            </div>
            <div className={`p-1 rounded-full ${
              lastExecution.success 
                ? 'bg-green-100 text-green-600' 
                : 'bg-red-100 text-red-600'
            }`}>
              {lastExecution.success ? (
                <CheckCircle className="w-3 h-3" />
              ) : (
                <XCircle className="w-3 h-3" />
              )}
            </div>
          </div>
        </div>
      )}

      {/* Capabilities */}
      {capabilities.length > 0 && (
        <div className="mb-3">
          <p className="text-xs font-medium text-gray-700 mb-1">Capabilities:</p>
          <div className="flex flex-wrap gap-1">
            {capabilities.slice(0, 2).map((capability) => (
              <span
                key={capability}
                className="px-2 py-1 bg-purple-100 text-purple-800 text-xs rounded-full"
              >
                {capability.replace(/_/g, ' ')}
              </span>
            ))}
            {capabilities.length > 2 && (
              <span className="px-2 py-1 bg-gray-100 text-gray-600 text-xs rounded-full">
                +{capabilities.length - 2} more
              </span>
            )}
          </div>
        </div>
      )}

      {/* Action Buttons */}
      {(canExecute || canStop) && (
        <div className="flex space-x-2 pt-2 border-t border-gray-100">
          {canExecute && (
            <button
              onClick={onExecute}
              className="flex-1 flex items-center justify-center space-x-1 px-3 py-1 bg-purple-600 text-white text-sm rounded-md hover:bg-purple-700 transition-colors"
            >
              <Play className="w-3 h-3" />
              <span>Execute</span>
            </button>
          )}
          
          {canStop && (
            <button
              onClick={onStop}
              className="flex-1 flex items-center justify-center space-x-1 px-3 py-1 bg-red-600 text-white text-sm rounded-md hover:bg-red-700 transition-colors"
            >
              <Square className="w-3 h-3" />
              <span>Stop</span>
            </button>
          )}
        </div>
      )}

      {/* Footer */}
      <div className="flex items-center justify-between text-xs text-gray-500 pt-2 border-t border-gray-100 mt-2">
        <div className="flex items-center space-x-1">
          <Bot className="w-3 h-3" />
          <span>Agent</span>
        </div>
        
        {status === 'active' && (
          <div className="flex items-center space-x-1 text-green-600">
            <div className="w-2 h-2 bg-green-500 rounded-full"></div>
            <span>Ready</span>
          </div>
        )}
        
        {status === 'busy' && (
          <div className="flex items-center space-x-1 text-blue-600">
            <div className="w-2 h-2 bg-blue-500 rounded-full animate-pulse"></div>
            <span>Executing</span>
          </div>
        )}
      </div>
    </div>
  );
};

export default AgentStatusCard;
