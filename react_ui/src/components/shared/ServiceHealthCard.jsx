/**
 * Service Health Card - Reusable Service Status Component
 * Displays service health information in a consistent format
 */

import React from 'react';
import { CheckCircle, XCircle, AlertTriangle, Clock, Activity } from 'lucide-react';

const ServiceHealthCard = ({ 
  serviceName, 
  status, 
  metrics = {}, 
  capabilities = [], 
  lastCheck = null,
  onClick = null,
  className = ''
}) => {
  const getStatusColor = (status) => {
    switch (status) {
      case 'healthy':
      case 'ok':
        return 'text-green-600 bg-green-100 border-green-200';
      case 'degraded':
        return 'text-yellow-600 bg-yellow-100 border-yellow-200';
      case 'error':
      case 'critical':
        return 'text-red-600 bg-red-100 border-red-200';
      case 'unknown':
        return 'text-gray-600 bg-gray-100 border-gray-200';
      default:
        return 'text-gray-600 bg-gray-100 border-gray-200';
    }
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'healthy':
      case 'ok':
        return <CheckCircle className="w-4 h-4" />;
      case 'degraded':
        return <AlertTriangle className="w-4 h-4" />;
      case 'error':
      case 'critical':
        return <XCircle className="w-4 h-4" />;
      case 'unknown':
        return <Activity className="w-4 h-4" />;
      default:
        return <Activity className="w-4 h-4" />;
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

  return (
    <div 
      className={`bg-white rounded-lg border shadow-sm p-4 transition-all hover:shadow-md ${
        onClick ? 'cursor-pointer' : ''
      } ${className}`}
      onClick={onClick}
    >
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center space-x-3">
          <div className={`p-2 rounded-full border ${getStatusColor(status)}`}>
            {getStatusIcon(status)}
          </div>
          <div>
            <h3 className="font-medium text-gray-900">{serviceName}</h3>
            <p className="text-sm text-gray-500">
              {capabilities.length > 0 
                ? `${capabilities.length} capabilities`
                : 'Service'
              }
            </p>
          </div>
        </div>
        
        <span className={`px-2 py-1 rounded-full text-xs font-medium border ${getStatusColor(status)}`}>
          {status || 'unknown'}
        </span>
      </div>

      {/* Metrics */}
      {metrics && Object.keys(metrics).length > 0 && (
        <div className="grid grid-cols-2 gap-3 mb-3">
          {metrics.avgResponseTime !== undefined && (
            <div className="text-center">
              <p className="text-lg font-semibold text-gray-900">
                {formatMetric(metrics.avgResponseTime, 'ms')}
              </p>
              <p className="text-xs text-gray-500">Avg Response</p>
            </div>
          )}
          
          {metrics.successfulRequests !== undefined && metrics.totalRequests !== undefined && (
            <div className="text-center">
              <p className="text-lg font-semibold text-gray-900">
                {metrics.totalRequests > 0 
                  ? formatMetric((metrics.successfulRequests / metrics.totalRequests) * 100, '%')
                  : '0%'
                }
              </p>
              <p className="text-xs text-gray-500">Success Rate</p>
            </div>
          )}
          
          {metrics.totalRequests !== undefined && (
            <div className="text-center">
              <p className="text-lg font-semibold text-gray-900">
                {formatMetric(metrics.totalRequests)}
              </p>
              <p className="text-xs text-gray-500">Total Requests</p>
            </div>
          )}
          
          {metrics.consecutiveFailures !== undefined && metrics.consecutiveFailures > 0 && (
            <div className="text-center">
              <p className="text-lg font-semibold text-red-600">
                {formatMetric(metrics.consecutiveFailures)}
              </p>
              <p className="text-xs text-gray-500">Failures</p>
            </div>
          )}
        </div>
      )}

      {/* Capabilities */}
      {capabilities.length > 0 && (
        <div className="mb-3">
          <p className="text-xs font-medium text-gray-700 mb-1">Capabilities:</p>
          <div className="flex flex-wrap gap-1">
            {capabilities.slice(0, 3).map((capability) => (
              <span
                key={capability}
                className="px-2 py-1 bg-blue-100 text-blue-800 text-xs rounded-full"
              >
                {capability}
              </span>
            ))}
            {capabilities.length > 3 && (
              <span className="px-2 py-1 bg-gray-100 text-gray-600 text-xs rounded-full">
                +{capabilities.length - 3} more
              </span>
            )}
          </div>
        </div>
      )}

      {/* Footer */}
      <div className="flex items-center justify-between text-xs text-gray-500 pt-2 border-t border-gray-100">
        <div className="flex items-center space-x-1">
          <Clock className="w-3 h-3" />
          <span>Last check: {formatTimestamp(lastCheck)}</span>
        </div>
        
        {status === 'healthy' && (
          <div className="flex items-center space-x-1 text-green-600">
            <div className="w-2 h-2 bg-green-500 rounded-full"></div>
            <span>Online</span>
          </div>
        )}
      </div>
    </div>
  );
};

export default ServiceHealthCard;
