import React, { useState, useEffect } from 'react';
import { 
  Play, 
  Pause, 
  Square, 
  RotateCcw, 
  Clock, 
  CheckCircle, 
  XCircle, 
  Activity,
  ChevronDown,
  ChevronUp,
  Eye,
  PlayCircle,
  Settings
} from 'lucide-react';

const PlanApprovalView = ({ workflow, orchestratorApi, onApproved }) => {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [chatMsg, setChatMsg] = useState('');
  const [chatBusy, setChatBusy] = useState(false);

  const refresh = async () => {
    try {
      const res = await orchestratorApi.getWorkflowStatus({ workflow_id: workflow.workflow_id });
      if (res && res.workflow_id) setStatus(res);
    } catch (_) {}
  };
  useEffect(() => { refresh(); }, []);

  const approve = async () => {
    setLoading(true);
    try {
      await onApproved?.();
      await refresh();
    } catch (_) {}
    setLoading(false);
  };

  const replan = async () => {
    setLoading(true);
    try {
      // Re-run steps 3..5 to regenerate insights/strategy/plan
      for (let step = 3; step <= 5; step++) {
        await orchestratorApi.executeWorkflowStep({ workflow_id: workflow.workflow_id, step_number: step });
      }
      await refresh();
    } catch (e) {
      console.error('Re-Plan failed', e);
    }
    setLoading(false);
  };

  const sendChat = async () => {
    if (!chatMsg.trim()) return;
    setChatBusy(true);
    try {
      // Send to chat endpoint with workflow context hint
      await orchestratorApi.request('/api/chat', { method: 'POST', body: JSON.stringify({ message: `[workflow ${workflow.workflow_id}] ${chatMsg}`, enable_commands: true })});
      setChatMsg('');
    } catch (_) {}
    setChatBusy(false);
  };

  const applyChanges = async () => {
    if (!chatMsg.trim()) return;
    setChatBusy(true);
    try {
      await orchestratorApi.request('/api/workflows/plan/adjust', { method: 'POST', body: JSON.stringify({ workflow_id: workflow.workflow_id, adjustments_text: chatMsg }) });
      setChatMsg('');
      await refresh();
    } catch (_) {}
    setChatBusy(false);
  };

  const extractOps = (ctx) => {
    const candidates = [];
    const blocks = [ctx?.decision_agent_results, ctx?.strategy_agent_results, ctx?.execution_plan, ctx];
    const visit = (obj) => {
      if (!obj) return;
      if (Array.isArray(obj)) obj.forEach(visit);
      else if (typeof obj === 'object') {
        if (obj.netuid !== undefined && obj.amount !== undefined) candidates.push({ netuid: obj.netuid, amount: obj.amount });
        Object.values(obj).forEach(visit);
      }
    };
    blocks.forEach(visit);
    // Deduplicate by netuid/amount string
    const seen = new Set();
    return candidates.filter(op => {
      const key = `${op.netuid}:${op.amount}`;
      if (seen.has(key)) return false; seen.add(key); return true;
    }).slice(0, 50);
  };

  const shared = status?.shared_context || {};
  const ops = extractOps(shared);

  const executeSingle = async (op) => {
    try {
      const payload = {
        agent_name: 'stake_agent',
        command: 'batch_stake_add',
        parameters: { stake_operations: [{ netuid: op.netuid, amount: op.amount }], validate_before_execution: true, max_concurrent: 1 }
      };
      await orchestratorApi.request('/api/orchestrator/agent/execute', { method: 'POST', body: JSON.stringify(payload) });
      await refresh();
    } catch (_) {}
  };

  // Doc summaries for the selected netuids, using tooltips via SubnetIcon hover; optional deeper fetch can be added
  const netuids = Array.from(new Set(ops.map(o => o.netuid))).slice(0, 20);

  return (
    <div className="border rounded p-3">
      <div className="flex items-center justify-between mb-2">
        <div className="font-medium text-gray-800">Execution Plan</div>
        <div className="flex items-center gap-2">
          <button onClick={replan} disabled={loading} className="px-3 py-1 rounded bg-indigo-600 text-white">{loading ? 'Re‑Planning…' : 'Re‑Plan'}</button>
          <button onClick={approve} disabled={loading} className="px-3 py-1 rounded bg-emerald-600 text-white">{loading ? 'Approving…' : 'Approve & Execute'}</button>
        </div>
      </div>
      <div className="text-sm text-gray-700 mb-2">Workflow: {workflow.workflow_id}</div>
      <div className="text-sm text-gray-700 mb-3">Proposed operations: {ops.length}</div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
        {ops.map((op, i) => (
          <div key={i} className="border rounded p-2 flex items-center justify-between text-sm">
            <div>Subnet {op.netuid} • amount {op.amount}</div>
            <div className="flex items-center gap-2">
              <button onClick={()=>executeSingle(op)} className="px-2 py-0.5 rounded bg-blue-600 text-white">Stake</button>
            </div>
          </div>
        ))}
      </div>
      <div className="mt-3">
        <div className="font-medium text-gray-800 mb-1">Discuss & Adjust</div>
        <div className="flex items-center gap-2">
          <input value={chatMsg} onChange={e=>setChatMsg(e.target.value)} placeholder="Suggest changes (e.g., reduce 83 to 0.2 TAO, add 93 @ 0.3 TAO)" className="flex-1 border rounded px-2 py-1" />
          <button onClick={sendChat} disabled={chatBusy} className="px-3 py-1 rounded bg-gray-100 hover:bg-gray-200">{chatBusy ? 'Sending…' : 'Discuss'}</button>
          <button onClick={applyChanges} disabled={chatBusy} className="px-3 py-1 rounded bg-indigo-600 text-white">{chatBusy ? 'Applying…' : 'Apply Changes'}</button>
        </div>
      </div>
    </div>
  );
};

const WorkflowManager = ({ orchestratorApi, onWorkflowSelect }) => {
  const [workflows, setWorkflows] = useState([]);
  const [activeWorkflows, setActiveWorkflows] = useState([]);
  const [selectedTemplate, setSelectedTemplate] = useState('');
  const [workflowParams, setWorkflowParams] = useState({});
  const [expandedWorkflow, setExpandedWorkflow] = useState(null);
  const [loading, setLoading] = useState(true);
  const [docsListing, setDocsListing] = useState(null);
  const [docsSelected, setDocsSelected] = useState({});

  // Available workflow templates
  const workflowTemplates = {
    'complete_portfolio_analysis': {
      name: 'Complete Portfolio Analysis',
      description: 'Comprehensive analysis with risk assessment and performance metrics',
      icon: <Activity className="w-4 h-4" />,
      color: 'blue',
      params: {
        wallet_name: { type: 'text', label: 'Wallet Name', default: 'STSCryptoVid' },
        analysis_type: { 
          type: 'select', 
          label: 'Analysis Type', 
          options: ['comprehensive', 'risk_focused', 'performance_only'],
          default: 'comprehensive'
        }
      }
    },
    'investment_pipeline_with_execution': {
      name: 'Investment Pipeline',
      description: 'Full pipeline from analysis to strategy execution',
      icon: <PlayCircle className="w-4 h-4" />,
      color: 'green',
      params: {
        wallet_name: { type: 'text', label: 'Wallet Name', default: 'STSCryptoVid' },
        investment_amount: { type: 'number', label: 'Investment Amount (TAO)', default: 1.0 },
        risk_tolerance: { 
          type: 'select', 
          label: 'Risk Tolerance', 
          options: ['conservative', 'moderate', 'aggressive'],
          default: 'moderate'
        }
      }
    },
    'automated_rebalancing': {
      name: 'Automated Rebalancing',
      description: 'Smart portfolio rebalancing with ML optimization',
      icon: <RotateCcw className="w-4 h-4" />,
      color: 'purple',
      params: {
        wallet_name: { type: 'text', label: 'Wallet Name', default: 'STSCryptoVid' },
        rebalance_threshold: { type: 'number', label: 'Rebalance Threshold (%)', default: 10 },
        max_positions: { type: 'number', label: 'Max Positions', default: 5 }
      }
    },
    'strategy_development': {
      name: 'Strategy Development',
      description: 'Create and backtest investment strategies',
      icon: <Settings className="w-4 h-4" />,
      color: 'orange',
      params: {
        strategy_type: { 
          type: 'select', 
          label: 'Strategy Type', 
          options: ['momentum', 'contrarian', 'balanced', 'custom'],
          default: 'balanced'
        },
        lookback_period: { type: 'number', label: 'Lookback Period (days)', default: 30 }
      }
    },
    'mcp_chain_with_knowledge': {
      name: 'MCP Chain + Knowledge',
      description: 'Inject knowledge context, run one MCP tool (deterministic), then generate a returns-based strategy',
      icon: <Settings className="w-4 h-4" />,
      color: 'rose',
      params: {
        query: { type: 'text', label: 'Knowledge Query', default: 'subnet alpha/TAO relationships' },
        mcp_tool_name: { type: 'text', label: 'MCP Tool Name', default: '' },
        mcp_arguments_json: { type: 'text', label: 'MCP Arguments (JSON)', default: '{}' },
        investment_amount: { type: 'number', label: 'Investment Amount (TAO)', default: 1.0 },
        risk_tolerance: { type: 'select', label: 'Risk Tolerance', options: ['low','moderate','high'], default: 'moderate' },
        target_timeframe: { type: 'select', label: 'Target Timeframe', options: ['24h','7d','30d'], default: '24h' },
        top_n: { type: 'number', label: 'Top N Subnets', default: 5 }
      }
    },
    'mcp_pandas_inline_demo': {
      name: 'MCP Pandas Inline Demo',
      description: 'Run a simple pandas_inline pipeline deterministically via MCP',
      icon: <Settings className="w-4 h-4" />,
      color: 'rose',
      params: {
        mcp_tool_name: { type: 'text', label: 'MCP Tool Name', default: 'pandas_inline' },
        mcp_arguments_json: { type: 'text', label: 'MCP Arguments (JSON)', default: '{"data": [[1,2],[3,4],[5,6]], "columns": ["a","b"], "pipeline": [{"method":"head","kwargs":{"n":2}}]}' }
      }
    },
    'strategy_with_knowledge': {
      name: 'Strategy With Knowledge',
      description: 'Fetch knowledge context, then generate a returns-driven strategy with citations',
      icon: <Settings className="w-4 h-4" />,
      color: 'cyan',
      params: {
        query: { type: 'text', label: 'Knowledge Query', default: 'position sizing best practices for TAO subnets' },
        investment_amount: { type: 'number', label: 'Investment Amount (TAO)', default: 1.0 },
        risk_tolerance: { type: 'select', label: 'Risk Tolerance', options: ['low','moderate','high'], default: 'moderate' },
        target_timeframe: { type: 'select', label: 'Target Timeframe', options: ['24h','7d','30d'], default: '24h' },
        top_n: { type: 'number', label: 'Top N Subnets', default: 5 }
      }
    }
  };

  useEffect(() => {
    loadActiveWorkflows();
  }, []);

  // Load docs list when a knowledge-enabled template is selected
  useEffect(() => {
    const fetchDocs = async () => {
      try {
        const resp = await fetch('/api/docs/knowledge/list');
        const data = await resp.json();
        if (data && data.success) {
          setDocsListing(data);
          const initial = {};
          (data.documents || []).forEach(d => { initial[d.doc_id] = false; });
          setDocsSelected(prev => ({ ...initial, ...prev }));
        }
      } catch (e) {
        console.warn('Failed to fetch docs listing:', e);
      }
    };
    if (selectedTemplate === 'strategy_with_knowledge' || selectedTemplate === 'mcp_chain_with_knowledge') {
      fetchDocs();
    }
  }, [selectedTemplate]);

  const loadActiveWorkflows = async () => {
    try {
      const response = await orchestratorApi.getActiveWorkflows();
      if (response.success) {
        setActiveWorkflows(response.workflows || []);
      }
    } catch (error) {
      console.error('Failed to load active workflows:', error);
    } finally {
      setLoading(false);
    }
  };

  const startWorkflow = async () => {
    if (!selectedTemplate) return;

    try {
      const template = workflowTemplates[selectedTemplate];
      const params = {};
      
      // Collect parameter values
      Object.keys(template.params).forEach(key => {
        params[key] = workflowParams[key] || template.params[key].default;
      });

      // Add selected document IDs for knowledge workflows
      if (selectedTemplate === 'strategy_with_knowledge' || selectedTemplate === 'mcp_chain_with_knowledge') {
        const ids = Object.keys(docsSelected || {}).filter(k => docsSelected[k]);
        if (ids.length > 0) params['doc_ids'] = ids;
      }

      const response = await orchestratorApi.createWorkflow({
        workflow_name: selectedTemplate,
        parameters: params,
        output_format: 'json',
        enable_real_time_updates: true
      });

      if (response.success) {
        setActiveWorkflows(prev => [...prev, response.workflow]);
        setSelectedTemplate('');
        setWorkflowParams({});
        
        // Execute first step automatically
        if (response.workflow.workflow_id) {
          await orchestratorApi.executeWorkflowStep({
            workflow_id: response.workflow.workflow_id,
            step_number: 1
          });
        }
      }
    } catch (error) {
      console.error('Failed to start workflow:', error);
    }
  };

  // One-click: Create + Run to Plan (invest_with_confirmation, steps 1..5)
  const createAndRunToPlan = async () => {
    try {
      const key = 'invest_with_confirmation';
      const template = workflowTemplates[key];
      const params = {};
      Object.keys(template.params).forEach(k => { params[k] = workflowParams[k] || template.params[k].default; });
      const resp = await orchestratorApi.createWorkflow({ workflow_name: key, parameters: params, output_format: 'json', enable_real_time_updates: true });
      if (!resp.success) return;
      const wid = resp.workflow.workflow_id;
      // Execute steps 1..5 sequentially
      for (let step = 1; step <= 5; step++) {
        await orchestratorApi.executeWorkflowStep({ workflow_id: wid, step_number: step });
      }
      // Refresh active list and expand
      await loadActiveWorkflows();
      setExpandedWorkflow(wid);
    } catch (e) {
      console.error('createAndRunToPlan failed', e);
    }
  };

  const stopWorkflow = async (workflowId) => {
    try {
      await orchestratorApi.stopWorkflow({ workflow_id: workflowId });
      loadActiveWorkflows(); // Refresh the list
    } catch (error) {
      console.error('Failed to stop workflow:', error);
    }
  };

  const getStatusIcon = (status) => {
    switch (status) {
      case 'running':
        return <Play className="w-4 h-4 text-yellow-500 animate-pulse" />;
      case 'completed':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'failed':
        return <XCircle className="w-4 h-4 text-red-500" />;
      case 'paused':
        return <Pause className="w-4 h-4 text-blue-500" />;
      default:
        return <Clock className="w-4 h-4 text-gray-400" />;
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'running':
        return 'border-yellow-200 bg-yellow-50';
      case 'completed':
        return 'border-green-200 bg-green-50';
      case 'failed':
        return 'border-red-200 bg-red-50';
      case 'paused':
        return 'border-blue-200 bg-blue-50';
      default:
        return 'border-gray-200 bg-gray-50';
    }
  };

  const getTemplateColor = (color) => {
    const colors = {
      blue: 'bg-blue-100 text-blue-800 border-blue-200',
      green: 'bg-green-100 text-green-800 border-green-200',
      purple: 'bg-purple-100 text-purple-800 border-purple-200',
      orange: 'bg-orange-100 text-orange-800 border-orange-200'
    };
    return colors[color] || colors.blue;
  };

  return (
    <div className="space-y-6">
      {/* Workflow Creation */}
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-lg font-semibold text-gray-900">Create New Workflow</h3>
          <button
            className="px-3 py-1 rounded bg-blue-600 text-white text-sm"
            onClick={async ()=>{
              try {
                const res = await orchestratorApi.executeWorkflow({
                  workflow_name: 'rebalance_with_decision',
                  parameters: {
                    risk_tolerance: 'moderate',
                    target_timeframe: '24h',
                    diversification_mode: 'equal_weight'
                  },
                  output_format: 'json',
                  enable_real_time_updates: true
                });
                console.log('Decision rebalance executed', res);
                loadActiveWorkflows();
              } catch (e) {
                console.error('Decision rebalance failed', e);
              }
            }}
            title="Run decision-informed rebalance with default parameters"
          >
            Run Decision Rebalance (defaults)
          </button>
        </div>
        
        
        
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
          {Object.entries(workflowTemplates).map(([key, template]) => (
            <div
              key={key}
              className={`p-4 rounded-lg border-2 cursor-pointer transition-all ${
                selectedTemplate === key 
                  ? getTemplateColor(template.color) 
                  : 'border-gray-200 hover:border-gray-300'
              }`}
              onClick={() => setSelectedTemplate(key)}
            >
              <div className="flex items-center space-x-3 mb-2">
                {template.icon}
                <h4 className="font-medium">{template.name}</h4>
              </div>
              <p className="text-sm text-gray-600">{template.description}</p>
            </div>
          ))}
        </div>

        {/* Parameter Configuration */}
        {selectedTemplate && (
          <div className="border-t pt-4">
            <h4 className="font-medium text-gray-900 mb-3">Configuration</h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {Object.entries(workflowTemplates[selectedTemplate].params).map(([key, param]) => (
                <div key={key}>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    {param.label}
                  </label>
                  {param.type === 'select' ? (
                    <select
                      value={workflowParams[key] || param.default}
                      onChange={(e) => setWorkflowParams(prev => ({ ...prev, [key]: e.target.value }))}
                      className="w-full p-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500"
                    >
                      {param.options.map(option => (
                        <option key={option} value={option}>{option}</option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type={param.type}
                      value={workflowParams[key] || param.default}
                      onChange={(e) => setWorkflowParams(prev => ({ 
                        ...prev, 
                        [key]: param.type === 'number' ? parseFloat(e.target.value) : e.target.value 
                      }))}
                      className="w-full p-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500"
                    />
                  )}
                </div>
              ))}
              {selectedTemplate === 'strategy_with_knowledge' && (
                <div className="md:col-span-2">
                  <label className="block text-sm font-medium text-gray-700 mb-1">Documents</label>
                  {docsListing && docsListing.documents && docsListing.documents.length > 0 ? (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2 p-3 border rounded">
                      {docsListing.documents.map(d => (
                        <label key={d.doc_id} className="flex items-center gap-2 text-sm text-gray-700">
                          <input type="checkbox" checked={!!docsSelected[d.doc_id]} onChange={(e)=>setDocsSelected(prev=>({ ...prev, [d.doc_id]: e.target.checked }))} />
                          <span>{d.doc_name} <span className="text-gray-400">({d.entries} entries)</span></span>
                        </label>
                      ))}
                    </div>
                  ) : (
                    <div className="text-sm text-gray-500">No documents found. Build index in the Docs tab first.</div>
                  )}
                </div>
              )}
            </div>
            <div className="flex justify-end mt-4">
              <button
                onClick={startWorkflow}
                className="flex items-center space-x-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
              >
                <Play className="w-4 h-4" />
                <span>Start Workflow</span>
              </button>
              {selectedTemplate === 'invest_with_confirmation' && (
                <button
                  onClick={createAndRunToPlan}
                  className="ml-2 flex items-center space-x-2 px-4 py-2 bg-emerald-600 text-white rounded-lg hover:bg-emerald-700"
                >
                  <Play className="w-4 h-4" />
                  <span>Create + Run to Plan</span>
                </button>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Active Workflows */}
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900">Active Workflows</h3>
          <button
            onClick={loadActiveWorkflows}
            className="text-blue-600 hover:text-blue-700"
          >
            <RotateCcw className="w-4 h-4" />
          </button>
        </div>

        {loading ? (
          <div className="animate-pulse space-y-3">
            {[1, 2, 3].map(i => (
              <div key={i} className="h-16 bg-gray-200 rounded-lg"></div>
            ))}
          </div>
        ) : activeWorkflows.length === 0 ? (
          <div className="text-center py-8 text-gray-500">
            <Activity className="w-8 h-8 mx-auto mb-2 opacity-50" />
            <p>No active workflows</p>
            <p className="text-sm">Create a workflow above to get started</p>
          </div>
        ) : (
          <div className="space-y-3">
            {activeWorkflows.map((workflow) => (
              <div
                key={workflow.workflow_id}
                className={`border rounded-lg p-4 transition-all ${getStatusColor(workflow.status)}`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center space-x-3">
                    {getStatusIcon(workflow.status)}
                    <div>
                      <h4 className="font-medium text-gray-900">
                        {workflowTemplates[workflow.workflow_name]?.name || workflow.workflow_name}
                      </h4>
                      <p className="text-sm text-gray-600">
                        Step {workflow.current_step}/{workflow.total_steps} • {workflow.progress_percentage}%
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center space-x-2">
                    <button
                      onClick={() => onWorkflowSelect?.(workflow)}
                      className="p-1 text-blue-600 hover:bg-blue-100 rounded"
                    >
                      <Eye className="w-4 h-4" />
                    </button>
                    {workflow.status === 'running' && (
                      <button
                        onClick={() => stopWorkflow(workflow.workflow_id)}
                        className="p-1 text-red-600 hover:bg-red-100 rounded"
                      >
                        <Square className="w-4 h-4" />
                      </button>
                    )}
                    <button
                      onClick={() => setExpandedWorkflow(
                        expandedWorkflow === workflow.workflow_id ? null : workflow.workflow_id
                      )}
                      className="p-1 text-gray-600 hover:bg-gray-100 rounded"
                    >
                      {expandedWorkflow === workflow.workflow_id ? (
                        <ChevronUp className="w-4 h-4" />
                      ) : (
                        <ChevronDown className="w-4 h-4" />
                      )}
                    </button>
                  </div>
                </div>

                {/* Progress Bar */}
                <div className="mt-3">
                  <div className="w-full bg-gray-200 rounded-full h-2">
                    <div
                      className={`h-2 rounded-full transition-all duration-300 ${
                        workflow.status === 'completed' 
                          ? 'bg-green-500' 
                          : workflow.status === 'failed'
                          ? 'bg-red-500'
                          : 'bg-blue-500'
                      }`}
                      style={{ width: `${workflow.progress_percentage}%` }}
                    ></div>
                  </div>
                </div>

                {/* Expanded Details */}
                {expandedWorkflow === workflow.workflow_id && (
                  <div className="mt-4 pt-4 border-t border-gray-200 space-y-3">
                    <div>
                      <h5 className="text-sm font-medium text-gray-700 mb-2">Parameters</h5>
                      <div className="bg-gray-50 p-3 rounded text-sm">
                        <pre>{JSON.stringify(workflow.parameters, null, 2)}</pre>
                      </div>
                    </div>

                    {/* Planned Ops and Results Cards */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div>
                        {(() => {
                          const PlannedOpsCard = require('../portfolio/PlannedOpsCard').default;
                          return <PlannedOpsCard workflow={workflow} />;
                        })()}
                      </div>
                      <div>
                        {(() => {
                          const StakeExecutionResultsCard = require('../staking/StakeExecutionResultsCard').default;
                          return <StakeExecutionResultsCard workflow={workflow} />;
                        })()}
                      </div>
                    </div>
                    
                    {workflow.steps_status && (
                      <div>
                        <h5 className="text-sm font-medium text-gray-700 mb-2">Step Status</h5>
                        <div className="space-y-2">
                          {workflow.steps_status.map((step, index) => (
                            <div key={index} className="flex items-center justify-between text-sm">
                              <span>{step.agent}: {step.action}</span>
                              <div className="flex items-center space-x-1">
                                {getStatusIcon(step.status)}
                                <span className="capitalize">{step.status}</span>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {workflow.execution_metrics && (
                      <div>
                        <h5 className="text-sm font-medium text-gray-700 mb-2">Execution Metrics</h5>
                        <div className="grid grid-cols-2 gap-4 text-sm">
                          <div>
                            <span className="text-gray-600">Start Time:</span>
                            <p>{new Date(workflow.execution_metrics.start_time).toLocaleString()}</p>
                          </div>
                          <div>
                            <span className="text-gray-600">Duration:</span>
                            <p>{workflow.execution_metrics.total_execution_time?.toFixed(1) || 0}s</p>
                          </div>
                        </div>
                      </div>
                    )}

                    {/* Plan and Approval UI for invest_with_confirmation */}
                    {workflow.workflow_name === 'invest_with_confirmation' && workflow.current_step >= 5 && (
                      <PlanApprovalView workflow={workflow} orchestratorApi={orchestratorApi} onApproved={async ()=>{ await orchestratorApi.executeWorkflowStep({ workflow_id: workflow.workflow_id, step_number: 6 }); loadActiveWorkflows(); }} />
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default WorkflowManager;
