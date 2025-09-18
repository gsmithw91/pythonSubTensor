import React, { useState } from 'react';
import { 
  CheckCircle, 
  AlertTriangle, 
  XCircle, 
  Clock, 
  ChevronDown, 
  ChevronRight,
  Activity,
  Settings,
  Loader2,
  Database,
  Server,
  Zap,
  MoreHorizontal
} from 'lucide-react';

const STATUS_CONFIG = {
  ok: {
    icon: CheckCircle,
    color: 'text-green-600 bg-green-50',
    borderColor: 'border-green-200'
  },
  degraded: {
    icon: AlertTriangle,
    color: 'text-amber-600 bg-amber-50',
    borderColor: 'border-amber-200'
  },
  error: {
    icon: XCircle,
    color: 'text-red-600 bg-red-50',
    borderColor: 'border-red-200'
  },
  starting: {
    icon: Clock,
    color: 'text-blue-600 bg-blue-50',
    borderColor: 'border-blue-200'
  },
  stopped: {
    icon: XCircle,
    color: 'text-gray-600 bg-gray-50',
    borderColor: 'border-gray-200'
  }
};

export default function ServiceHealthCard({ 
  service, 
  healthData = {}, 
  metricsData = {},
  heartbeatInfo = {},
  environmentData = {},
  onManage,
  onAction, // (service, action) => void
  isManaging = false,
  className = '',
  // New props for enhanced functionality
  isSelected = false,
  onToggleSelection,
  onAdvanced
}) {
  const [isExpanded, setIsExpanded] = useState(false);
  
  const status = healthData.status || 'stopped';
  const hasEnvironmentData = Object.keys(environmentData).length > 0;
  
  // Extract relevant environment variables for this service
  const serviceEnvVars = service.config_keys ? 
    service.config_keys.reduce((acc, key) => {
      if (environmentData[key] !== undefined) {
        acc[key] = environmentData[key];
      }
      return acc;
    }, {}) : {};
  const details = healthData.details || {};
  const running = details.running === true;
  const StatusIcon = STATUS_CONFIG[status]?.icon || XCircle;
  const statusConfig = STATUS_CONFIG[status] || STATUS_CONFIG.stopped;
  
  const formatValue = (value) => {
    if (typeof value === 'boolean') return value ? 'Yes' : 'No';
    if (typeof value === 'number') return value.toLocaleString();
    if (typeof value === 'object') return JSON.stringify(value, null, 2);
    return String(value || '—');
  };

  return (
    <div className={`bg-white rounded-xl border ${statusConfig.borderColor} shadow-md ${className} ${isSelected ? 'ring-2 ring-blue-500 ring-opacity-50' : ''}`}>
      {/* Header */}
      <div className="p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            {/* Selection Checkbox */}
            {onToggleSelection && (
              <input
                type="checkbox"
                checked={isSelected}
                onChange={onToggleSelection}
                className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 rounded"
                onClick={(e) => e.stopPropagation()}
              />
            )}
            <div className={`p-2.5 rounded-lg ${statusConfig.color}`}>
              <StatusIcon className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-gray-900">{service.name}</h3>
              <p className="text-sm text-gray-500">{service.description}</p>
            </div>
          </div>
          
          <div className="flex items-center flex-wrap sm:flex-nowrap gap-1.5 sm:gap-3">
            {/* Overall health status */}
            <span className={`inline-flex items-center px-2.5 py-1.5 rounded-full text-sm font-medium ${statusConfig.color}`}>
              {status}
            </span>
            {/* Running state */}
            <span className={`inline-flex items-center px-2.5 py-1.5 rounded-full text-sm font-medium ${running ? 'bg-green-50 text-green-700 border border-green-200' : 'bg-gray-50 text-gray-600 border border-gray-200'}`}
                  title={running ? 'Service loop is running' : 'Service is stopped'}>
              <span className={`w-2.5 h-2.5 rounded-full mr-1.5 ${running ? 'bg-green-500' : 'bg-gray-400'}`}></span>
              {running ? 'running' : 'stopped'}
            </span>
            {/* Category chip */}
            {service?.category && (
              <span className="hidden sm:inline-flex items-center px-2.5 py-1.5 rounded-full text-sm font-medium bg-slate-50 text-slate-600 border border-slate-200" title="Category">
                {service.category}
              </span>
            )}
            {/* Heartbeat / next run */}
            {heartbeatInfo && (heartbeatInfo.agoSec != null || heartbeatInfo.intervalSec > 0) && (
              <span className="inline-flex items-center px-2.5 py-1.5 rounded-full text-xs font-medium bg-gray-50 text-gray-700 border border-gray-200" title="Heartbeat age">
                {heartbeatInfo.agoSec != null ? `${heartbeatInfo.agoSec}s ago` : '—'}
                {heartbeatInfo.intervalSec > 0 ? ` · next ~${Math.max(0, heartbeatInfo.intervalSec - (heartbeatInfo.agoSec||0))}s` : ''}
              </span>
            )}
            {heartbeatInfo?.late && (
              <span className="inline-flex items-center px-2.5 py-1.5 rounded-full text-xs font-medium bg-amber-50 text-amber-700 border border-amber-200" title="Late (last > 2× interval)">
                late
              </span>
            )}
            {/* Inline actions */}
            {onAction && (
              <div className="flex items-center space-x-1 mr-1">
                {(() => {
                  const sup = service?.supports; // may be undefined initially
                  const isSupported = (v) => (v === false ? false : true); // default true if unknown
                  const btn = (label, action, classes, enabledFlag) => (
                    <button
                      key={action}
                      onClick={(e) => { e.stopPropagation(); if (enabledFlag) onAction(service, action); }}
                      disabled={!enabledFlag}
                      className={
                        `text-sm px-3 py-1.5 rounded-md border ${classes} transition-colors ` +
                        (enabledFlag ? '' : 'opacity-50 cursor-not-allowed')
                      }
                      title={enabledFlag ? label : `${label} not available in current state`}
                    >
                      {label}
                    </button>
                  );
                  return (
                    <>
                      {btn('Start', 'start', 'bg-green-50 text-green-700 hover:bg-green-100 border-green-200', isSupported(sup?.start) && !running)}
                      {btn('Stop', 'stop', 'bg-red-50 text-red-700 hover:bg-red-100 border-red-200', isSupported(sup?.stop) && running)}
                      {btn('Restart', 'restart', 'bg-blue-50 text-blue-700 hover:bg-blue-100 border-blue-200', isSupported(sup?.restart))}
                    </>
                  );
                })()}
              </div>
            )}

            {onManage && (
              <button
                onClick={() => onManage && onManage(service)}
                disabled={isManaging}
                className={`p-2 rounded-md transition-colors ${
                  isManaging 
                    ? 'text-gray-300 cursor-not-allowed' 
                    : 'text-gray-400 hover:text-gray-600 hover:bg-gray-100'
                }`}
                title={isManaging ? 'Managing service...' : 'Manage service'}
              >
                {isManaging ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Settings className="h-4 w-4" />
                )}
              </button>
            )}

            {/* Advanced Actions Button */}
            {onAdvanced && (
              <button
                onClick={() => onAdvanced(service)}
                className="p-2 rounded-md transition-colors text-gray-400 hover:text-gray-600 hover:bg-gray-100"
                title="Advanced service management"
              >
                <MoreHorizontal className="h-4 w-4" />
              </button>
            )}
            
            <button
              onClick={() => setIsExpanded(!isExpanded)}
              className="p-1 text-gray-400 hover:text-gray-600 rounded"
            >
              {isExpanded ? (
                <ChevronDown className="h-4 w-4" />
              ) : (
                <ChevronRight className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>

        {/* Quick Stats */}
        <div className="mt-4 grid grid-cols-2 md:grid-cols-3 gap-4">
          {details.running !== undefined && (
            <div className="flex items-center space-x-2">
              <Activity className="h-4 w-4 text-gray-400" />
              <span className="text-sm text-gray-600">
                Running: <span className={details.running ? 'text-green-600' : 'text-red-600'}>
                  {details.running ? 'Yes' : 'No'}
                </span>
              </span>
            </div>
          )}
          
          {details.interval_seconds && (
            <div className="text-sm text-gray-600">
              Interval: {details.interval_seconds}s
            </div>
          )}
          
          {metricsData && Object.keys(metricsData).length > 0 && (
            <div className="text-sm text-gray-600">
              Metrics: {Object.keys(metricsData).length} items
            </div>
          )}
        </div>
      </div>

      {/* Expanded Details */}
      {isExpanded && (
        <div className="border-t border-gray-100 bg-gray-50">
          <div className="p-5 space-y-5">
            {/* Health Details */}
            {details && Object.keys(details).length > 0 && (
              <div>
                <h4 className="text-sm font-semibold text-gray-700 mb-2">Health Details</h4>
                <div className="bg-white rounded border p-4 grid grid-cols-1 md:grid-cols-2 gap-3">
                  {Object.entries(details).map(([key, value]) => (
                    <div key={key} className="flex justify-between items-start text-sm">
                      <span className="text-gray-600 font-medium">{key}:</span>
                      <span className="text-gray-900 text-right max-w-xs break-words">
                        {formatValue(value)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Metrics */}
            {Object.keys(metricsData).length > 0 && (
              <div className="space-y-2">
                <h4 className="text-base font-medium text-gray-900 flex items-center">
                  <Activity className="h-5 w-5 mr-2" />
                  Metrics
                </h4>
                <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                  {Object.entries(metricsData).map(([key, value]) => (
                    <div key={key} className="bg-gray-50 rounded p-3">
                      <div className="text-sm font-medium text-gray-500 truncate" title={key}>
                        {key}
                      </div>
                      <div className="text-base text-gray-900 truncate" title={String(value)}>
                        {String(value)}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Environment Configuration */}
            {Object.keys(serviceEnvVars).length > 0 && (
              <div className="space-y-2">
                <h4 className="text-sm font-medium text-gray-900 flex items-center">
                  <Server className="h-4 w-4 mr-2" />
                  Environment
                </h4>
                <div className="space-y-1">
                  {Object.entries(serviceEnvVars).map(([key, value]) => (
                    <div key={key} className="flex justify-between items-center py-1">
                      <span className="text-xs font-medium text-gray-500 truncate" title={key}>
                        {key}
                      </span>
                      <span className={`text-xs px-2 py-1 rounded ${
                        value ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
                      }`}>
                        {value ? '✓' : '✗'}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Dependencies */}
            {service.dependencies && service.dependencies.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-sm font-medium text-gray-900 flex items-center">
                  <Database className="h-4 w-4 mr-2" />
                  Dependencies
                </h4>
                <div className="space-y-1">
                  {service.dependencies.map((dep) => (
                    <div key={dep} className="flex items-center space-x-2">
                      <div className="w-2 h-2 bg-blue-500 rounded-full" />
                      <span className="text-sm text-gray-700">{dep}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* API Endpoints */}
            {service.api_endpoints && service.api_endpoints.length > 0 && (
              <div className="space-y-2">
                <h4 className="text-sm font-medium text-gray-900 flex items-center">
                  <Zap className="h-4 w-4 mr-2" />
                  API Endpoints
                </h4>
                <div className="space-y-1">
                  {service.api_endpoints.map((endpoint, idx) => (
                    <div key={idx} className="text-xs text-gray-600 font-mono bg-gray-50 px-2 py-1 rounded">
                      {endpoint}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Service Configuration */}
            <div>
              <h4 className="text-xs font-semibold text-gray-700 mb-2">Configuration</h4>
              <div className="bg-white rounded border p-3 space-y-2">
                <div className="flex justify-between text-xs">
                  <span className="text-gray-600">Category:</span>
                  <span className="text-gray-900">{service.category}</span>
                </div>
                <div className="flex justify-between text-xs">
                  <span className="text-gray-600">Dependencies:</span>
                  <span className="text-gray-900">{service.dependencies?.length || 0}</span>
                </div>
                {service.api_endpoints?.length > 0 && (
                  <div className="flex justify-between text-xs">
                    <span className="text-gray-600">API Endpoints:</span>
                    <span className="text-gray-900">{service.api_endpoints.length}</span>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
