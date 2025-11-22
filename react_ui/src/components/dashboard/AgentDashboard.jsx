/**
 * Agent Dashboard - Agent Orchestration Hub
 * Provides interface for agent management, execution, and workflow coordination
 */

import React, { useState, useEffect } from 'react';
import { 
  Bot, 
  Play, 
  Square, 
  Activity, 
  Clock, 
  CheckCircle, 
  XCircle, 
  AlertTriangle,
  Settings,
  BarChart3,
  Workflow
} from 'lucide-react';
import { useServices } from '../core/ServiceProvider';

const AgentDashboard = () => {
  const {
    agents,
    executeAgentCommand,
    getAgent,
    getAgentsByCapability,
    getAllAgentStatus,
    refreshAll
  } = useServices();

  const [selectedAgent, setSelectedAgent] = useState(null);
  const [commandInput, setCommandInput] = useState('');
  const [commandParams, setCommandParams] = useState('{}');
  const [executionResult, setExecutionResult] = useState(null);
  const [isExecuting, setIsExecuting] = useState(false);
  const [agentStatuses, setAgentStatuses] = useState({});
  const [workflowContext, setWorkflowContext] = useState(null);

  // Fetch agent statuses on mount
  useEffect(() => {
    const fetchAgentStatuses = async () => {
      try {
        const statuses = await getAllAgentStatus();
        const statusMap = {};
        
        statuses.forEach(({ status, value }) => {
          if (status === 'fulfilled' && value) {
            statusMap[value.name] = value;
          }
        });
        
        setAgentStatuses(statusMap);
      } catch (error) {
        console.error('Failed to fetch agent statuses:', error);
      }
    };

    fetchAgentStatuses();
  }, [getAllAgentStatus]);

  const handleExecuteCommand = async () => {
    if (!selectedAgent || !commandInput.trim()) return;

    setIsExecuting(true);
    setExecutionResult(null);

    try {
      let params = {};
      if (commandParams.trim()) {
        params = JSON.parse(commandParams);
      }

      const result = await executeAgentCommand(
        selectedAgent,
        commandInput.trim(),
        params,
        workflowContext
      );

      setExecutionResult(result);
    } catch (error) {
      setExecutionResult({
        success: false,
        error: error.message,
        agent: selectedAgent,
        command: commandInput
      });
    } finally {
      setIsExecuting(false);
    }
  };

  const getAgentStatusColor = (status) => {
    switch (status) {
      case 'active':
      case 'healthy':
        return 'text-green-600 bg-green-100';
      case 'busy':
        return 'text-yellow-600 bg-yellow-100';
      case 'error':
        return 'text-red-600 bg-red-100';
      default:
        return 'text-gray-600 bg-gray-100';
    }
  };

  const getAgentStatusIcon = (status) => {
    switch (status) {
      case 'active':
      case 'healthy':
        return <CheckCircle className="w-4 h-4" />;
      case 'busy':
        return <Clock className="w-4 h-4" />;
      case 'error':
        return <XCircle className="w-4 h-4" />;
      default:
        return <Activity className="w-4 h-4" />;
    }
  };

  const agentList = Object.entries(agents);
  const selectedAgentData = selectedAgent ? agents[selectedAgent] : null;
  const selectedAgentStatus = selectedAgent ? agentStatuses[selectedAgent] : null;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <Bot className="w-6 h-6 text-purple-600" />
          <h1 className="text-2xl font-bold text-gray-900">Agent Dashboard</h1>
        </div>
        
        <button
          onClick={refreshAll}
          className="flex items-center space-x-2 px-3 py-1 bg-purple-600 text-white rounded-md hover:bg-purple-700"
        >
          <Activity className="w-4 h-4" />
          <span>Refresh Status</span>
        </button>
      </div>

      {/* Agent Overview Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Total Agents</p>
              <p className="text-2xl font-bold text-gray-900">{agentList.length}</p>
            </div>
            <div className="p-3 rounded-full bg-purple-100 text-purple-600">
              <Bot className="w-5 h-5" />
            </div>
          </div>
        </div>

        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Active Agents</p>
              <p className="text-2xl font-bold text-gray-900">
                {Object.values(agentStatuses).filter(s => s.status?.status === 'active').length}
              </p>
            </div>
            <div className="p-3 rounded-full bg-green-100 text-green-600">
              <CheckCircle className="w-5 h-5" />
            </div>
          </div>
        </div>

        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Total Executions</p>
              <p className="text-2xl font-bold text-gray-900">
                {Object.values(agentStatuses).reduce((sum, s) => 
                  sum + (s.status?.metrics?.totalExecutions || 0), 0
                )}
              </p>
            </div>
            <div className="p-3 rounded-full bg-blue-100 text-blue-600">
              <BarChart3 className="w-5 h-5" />
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Agent List */}
        <div className="bg-white rounded-lg shadow">
          <div className="px-6 py-4 border-b border-gray-200">
            <h3 className="text-lg font-medium text-gray-900">Available Agents</h3>
          </div>
          <div className="p-6">
            <div className="space-y-3">
              {agentList.map(([name, agent]) => {
                const status = agentStatuses[name];
                const isSelected = selectedAgent === name;
                
                return (
                  <div
                    key={name}
                    onClick={() => setSelectedAgent(name)}
                    className={`p-4 rounded-lg border cursor-pointer transition-colors ${
                      isSelected 
                        ? 'border-purple-200 bg-purple-50' 
                        : 'border-gray-200 hover:border-gray-300'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center space-x-3">
                        <div className={`p-2 rounded-full ${getAgentStatusColor(status?.status?.status)}`}>
                          {getAgentStatusIcon(status?.status?.status)}
                        </div>
                        <div>
                          <p className="font-medium text-gray-900">{name}</p>
                          <p className="text-sm text-gray-500">
                            {agent.capabilities?.slice(0, 2).join(', ')}
                            {agent.capabilities?.length > 2 && '...'}
                          </p>
                        </div>
                      </div>
                      <div className="text-right">
                        <span className={`px-2 py-1 rounded-full text-xs ${getAgentStatusColor(status?.status?.status)}`}>
                          {status?.status?.status || 'unknown'}
                        </span>
                        {status?.status?.metrics && (
                          <p className="text-xs text-gray-500 mt-1">
                            {status.status.metrics.totalExecutions} executions
                          </p>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Agent Control Panel */}
        <div className="bg-white rounded-lg shadow">
          <div className="px-6 py-4 border-b border-gray-200">
            <h3 className="text-lg font-medium text-gray-900">
              {selectedAgent ? `Control: ${selectedAgent}` : 'Select an Agent'}
            </h3>
          </div>
          <div className="p-6">
            {selectedAgent ? (
              <div className="space-y-4">
                {/* Agent Info */}
                <div className="bg-gray-50 rounded-lg p-4">
                  <h4 className="font-medium text-gray-900 mb-2">Agent Information</h4>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-gray-600">Status:</span>
                      <span className={`px-2 py-1 rounded-full text-xs ${getAgentStatusColor(selectedAgentStatus?.status?.status)}`}>
                        {selectedAgentStatus?.status?.status || 'unknown'}
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-gray-600">Capabilities:</span>
                      <span className="text-gray-900">{selectedAgentData?.capabilities?.length || 0}</span>
                    </div>
                    {selectedAgentStatus?.status?.metrics && (
                      <>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Total Executions:</span>
                          <span className="text-gray-900">{selectedAgentStatus.status.metrics.totalExecutions}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-gray-600">Success Rate:</span>
                          <span className="text-gray-900">
                            {selectedAgentStatus.status.metrics.totalExecutions > 0 
                              ? Math.round((selectedAgentStatus.status.metrics.successfulExecutions / selectedAgentStatus.status.metrics.totalExecutions) * 100)
                              : 0}%
                          </span>
                        </div>
                      </>
                    )}
                  </div>
                </div>

                {/* Command Execution */}
                <div className="space-y-3">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Command
                    </label>
                    <input
                      type="text"
                      value={commandInput}
                      onChange={(e) => setCommandInput(e.target.value)}
                      placeholder="Enter command name"
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-purple-500"
                    />
                  </div>

                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                      Parameters (JSON)
                    </label>
                    <textarea
                      value={commandParams}
                      onChange={(e) => setCommandParams(e.target.value)}
                      placeholder='{"param1": "value1", "param2": "value2"}'
                      rows={3}
                      className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-purple-500"
                    />
                  </div>

                  <button
                    onClick={handleExecuteCommand}
                    disabled={!commandInput.trim() || isExecuting}
                    className="w-full flex items-center justify-center space-x-2 px-4 py-2 bg-purple-600 text-white rounded-md hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    {isExecuting ? (
                      <>
                        <Clock className="w-4 h-4 animate-spin" />
                        <span>Executing...</span>
                      </>
                    ) : (
                      <>
                        <Play className="w-4 h-4" />
                        <span>Execute Command</span>
                      </>
                    )}
                  </button>
                </div>

                {/* Execution Result */}
                {executionResult && (
                  <div className="mt-4">
                    <h4 className="font-medium text-gray-900 mb-2">Execution Result</h4>
                    <div className={`p-4 rounded-lg ${
                      executionResult.success 
                        ? 'bg-green-50 border border-green-200' 
                        : 'bg-red-50 border border-red-200'
                    }`}>
                      <div className="flex items-center space-x-2 mb-2">
                        {executionResult.success ? (
                          <CheckCircle className="w-4 h-4 text-green-600" />
                        ) : (
                          <XCircle className="w-4 h-4 text-red-600" />
                        )}
                        <span className={`font-medium ${
                          executionResult.success ? 'text-green-800' : 'text-red-800'
                        }`}>
                          {executionResult.success ? 'Success' : 'Error'}
                        </span>
                        {executionResult.executionTime && (
                          <span className="text-sm text-gray-600">
                            ({executionResult.executionTime}ms)
                          </span>
                        )}
                      </div>
                      <pre className={`text-sm overflow-auto ${
                        executionResult.success ? 'text-green-700' : 'text-red-700'
                      }`}>
                        {JSON.stringify(
                          executionResult.data || executionResult.error || executionResult, 
                          null, 
                          2
                        )}
                      </pre>
                    </div>
                  </div>
                )}

                {/* Capabilities */}
                {selectedAgentData?.capabilities && (
                  <div className="mt-4">
                    <h4 className="font-medium text-gray-900 mb-2">Capabilities</h4>
                    <div className="flex flex-wrap gap-2">
                      {selectedAgentData.capabilities.map((capability) => (
                        <span
                          key={capability}
                          className="px-2 py-1 bg-purple-100 text-purple-800 text-xs rounded-full"
                        >
                          {capability}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="text-center py-8 text-gray-500">
                <Bot className="w-12 h-12 mx-auto mb-3 text-gray-400" />
                <p>Select an agent to view details and execute commands</p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default AgentDashboard;
