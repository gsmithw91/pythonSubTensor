import React, { useState, useEffect } from 'react';
import { 
  Activity, 
  CheckCircle, 
  XCircle, 
  Clock, 
  Zap,
  TrendingUp,
  AlertTriangle,
  PlayCircle,
  PauseCircle
} from 'lucide-react';

const RealtimeProgress = ({ workflowId, orchestratorApi, onComplete }) => {
  const [progress, setProgress] = useState(null);
  const [logs, setLogs] = useState([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (workflowId) {
      startProgressStreaming();
    }
    return () => {
      stopProgressStreaming();
    };
  }, [workflowId]);

  const startProgressStreaming = async () => {
    if (isStreaming) return;
    
    setIsStreaming(true);
    setError(null);

    try {
      // Initialize progress stream
      const stream = await orchestratorApi.streamWorkflowProgress({
        workflow_id: workflowId,
        include_logs: true,
        include_metrics: true
      });

      // Handle streaming updates
      stream.on('progress', (data) => {
        setProgress(data);
        
        // Add new log entries
        if (data.logs && data.logs.length > 0) {
          setLogs(prev => [...prev, ...data.logs].slice(-50)); // Keep last 50 logs
        }

        // Check if workflow completed
        if (data.status === 'completed' || data.status === 'failed') {
          setIsStreaming(false);
          onComplete?.(data);
        }
      });

      stream.on('error', (err) => {
        setError(err.message);
        setIsStreaming(false);
      });

    } catch (err) {
      setError(err.message);
      setIsStreaming(false);
    }
  };

  const stopProgressStreaming = () => {
    setIsStreaming(false);
    // In a real implementation, this would close the stream connection
  };

  const getStepIcon = (status) => {
    switch (status) {
      case 'running':
        return <Clock className="w-4 h-4 text-yellow-500 animate-pulse" />;
      case 'completed':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'failed':
        return <XCircle className="w-4 h-4 text-red-500" />;
      case 'pending':
        return <Clock className="w-4 h-4 text-gray-400" />;
      default:
        return <Activity className="w-4 h-4 text-blue-500" />;
    }
  };

  const getProgressColor = (status) => {
    switch (status) {
      case 'running':
        return 'bg-yellow-500';
      case 'completed':
        return 'bg-green-500';
      case 'failed':
        return 'bg-red-500';
      case 'paused':
        return 'bg-blue-500';
      default:
        return 'bg-gray-300';
    }
  };

  const getLogIcon = (level) => {
    switch (level) {
      case 'error':
        return <XCircle className="w-3 h-3 text-red-500" />;
      case 'warning':
        return <AlertTriangle className="w-3 h-3 text-yellow-500" />;
      case 'success':
        return <CheckCircle className="w-3 h-3 text-green-500" />;
      case 'info':
        return <Activity className="w-3 h-3 text-blue-500" />;
      default:
        return <Clock className="w-3 h-3 text-gray-400" />;
    }
  };

  if (!workflowId) {
    return (
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="text-center py-8 text-gray-500">
          <PlayCircle className="w-12 h-12 mx-auto mb-4 opacity-50" />
          <h3 className="text-lg font-medium mb-2">No Active Workflow</h3>
          <p>Start a workflow to see real-time progress updates</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="text-center py-8">
          <XCircle className="w-12 h-12 text-red-500 mx-auto mb-4" />
          <h3 className="text-lg font-medium text-gray-900 mb-2">Streaming Error</h3>
          <p className="text-red-600">{error}</p>
          <button
            onClick={startProgressStreaming}
            className="mt-4 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
          >
            Retry Connection
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Progress Overview */}
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center space-x-3">
            <div className="flex items-center space-x-2">
              {isStreaming ? (
                <Activity className="w-5 h-5 text-green-500 animate-pulse" />
              ) : (
                <PauseCircle className="w-5 h-5 text-gray-400" />
              )}
              <h3 className="text-lg font-semibold text-gray-900">Real-time Progress</h3>
            </div>
            <div className="flex items-center space-x-1 text-sm text-gray-500">
              <div className={`w-2 h-2 rounded-full ${isStreaming ? 'bg-green-500' : 'bg-gray-400'}`}></div>
              <span>{isStreaming ? 'Live' : 'Disconnected'}</span>
            </div>
          </div>
          
          {progress && (
            <div className="text-right">
              <div className="text-2xl font-bold text-gray-900">
                {progress.progress_percentage?.toFixed(1) || 0}%
              </div>
              <div className="text-sm text-gray-500">
                Step {progress.current_step || 0}/{progress.total_steps || 0}
              </div>
            </div>
          )}
        </div>

        {/* Progress Bar */}
        {progress && (
          <div className="mb-6">
            <div className="w-full bg-gray-200 rounded-full h-3">
              <div
                className={`h-3 rounded-full transition-all duration-500 ${getProgressColor(progress.status)}`}
                style={{ width: `${progress.progress_percentage || 0}%` }}
              ></div>
            </div>
            <div className="flex justify-between text-xs text-gray-500 mt-1">
              <span>Started {progress.start_time ? new Date(progress.start_time).toLocaleTimeString() : ''}</span>
              <span>ETA: {progress.estimated_completion || 'Calculating...'}</span>
            </div>
          </div>
        )}

        {/* Current Step Details */}
        {progress && progress.current_step_details && (
          <div className="bg-gray-50 rounded-lg p-4 mb-4">
            <div className="flex items-center space-x-3 mb-2">
              {getStepIcon(progress.current_step_details.status)}
              <h4 className="font-medium text-gray-900">
                {progress.current_step_details.agent}: {progress.current_step_details.action}
              </h4>
            </div>
            <p className="text-sm text-gray-600">
              {progress.current_step_details.description || 'Processing...'}
            </p>
            {progress.current_step_details.duration && (
              <p className="text-xs text-gray-500 mt-1">
                Duration: {progress.current_step_details.duration.toFixed(1)}s
              </p>
            )}
          </div>
        )}

        {/* Performance Metrics */}
        {progress && progress.metrics && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="text-center p-3 bg-blue-50 rounded-lg">
              <Zap className="w-5 h-5 text-blue-600 mx-auto mb-1" />
              <p className="text-xs text-gray-600">Avg Step Time</p>
              <p className="font-bold text-blue-900">
                {progress.metrics.average_step_time?.toFixed(1) || 0}s
              </p>
            </div>
            <div className="text-center p-3 bg-green-50 rounded-lg">
              <TrendingUp className="w-5 h-5 text-green-600 mx-auto mb-1" />
              <p className="text-xs text-gray-600">Steps/Min</p>
              <p className="font-bold text-green-900">
                {progress.metrics.steps_per_minute?.toFixed(1) || 0}
              </p>
            </div>
            <div className="text-center p-3 bg-purple-50 rounded-lg">
              <CheckCircle className="w-5 h-5 text-purple-600 mx-auto mb-1" />
              <p className="text-xs text-gray-600">Success Rate</p>
              <p className="font-bold text-purple-900">
                {progress.metrics.success_rate?.toFixed(0) || 0}%
              </p>
            </div>
            <div className="text-center p-3 bg-yellow-50 rounded-lg">
              <Activity className="w-5 h-5 text-yellow-600 mx-auto mb-1" />
              <p className="text-xs text-gray-600">Total Time</p>
              <p className="font-bold text-yellow-900">
                {progress.metrics.total_execution_time?.toFixed(1) || 0}s
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Step Progress */}
      {progress && progress.steps_status && (
        <div className="bg-white rounded-lg shadow-lg p-6">
          <h4 className="text-lg font-semibold text-gray-900 mb-4">Step Progress</h4>
          <div className="space-y-3">
            {progress.steps_status.map((step, index) => (
              <div key={index} className="flex items-center space-x-4">
                <div className="flex-shrink-0">
                  {getStepIcon(step.status)}
                </div>
                <div className="flex-grow">
                  <div className="flex items-center justify-between">
                    <span className="font-medium text-gray-900">
                      {step.agent}: {step.action}
                    </span>
                    <div className="flex items-center space-x-2 text-sm">
                      <span className={`capitalize ${
                        step.status === 'completed' ? 'text-green-600' :
                        step.status === 'failed' ? 'text-red-600' :
                        step.status === 'running' ? 'text-yellow-600' :
                        'text-gray-500'
                      }`}>
                        {step.status}
                      </span>
                      {step.duration && (
                        <span className="text-gray-500">
                          ({step.duration.toFixed(1)}s)
                        </span>
                      )}
                    </div>
                  </div>
                  {step.description && (
                    <p className="text-sm text-gray-600 mt-1">{step.description}</p>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Live Activity Log */}
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="flex items-center justify-between mb-4">
          <h4 className="text-lg font-semibold text-gray-900">Live Activity Log</h4>
          <button
            onClick={() => setLogs([])}
            className="text-gray-500 hover:text-gray-700 text-sm"
          >
            Clear
          </button>
        </div>
        
        <div className="h-64 overflow-y-auto space-y-2 bg-gray-50 rounded-lg p-3">
          {logs.length === 0 ? (
            <div className="text-center text-gray-500 py-8">
              <Activity className="w-6 h-6 mx-auto mb-2 opacity-50" />
              <p>No activity logs yet</p>
            </div>
          ) : (
            logs.map((log, index) => (
              <div key={index} className="flex items-start space-x-2 text-sm">
                <div className="flex-shrink-0 mt-0.5">
                  {getLogIcon(log.level)}
                </div>
                <div className="flex-grow">
                  <div className="flex items-center justify-between">
                    <span className="text-gray-600 text-xs">
                      {new Date(log.timestamp).toLocaleTimeString()}
                    </span>
                    {log.agent && (
                      <span className="text-blue-600 text-xs font-medium">
                        {log.agent}
                      </span>
                    )}
                  </div>
                  <p className="text-gray-900 mt-1">{log.message}</p>
                  {log.data && (
                    <pre className="text-xs text-gray-600 mt-1 bg-white p-2 rounded">
                      {JSON.stringify(log.data, null, 2).slice(0, 200)}...
                    </pre>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};

export default RealtimeProgress;
