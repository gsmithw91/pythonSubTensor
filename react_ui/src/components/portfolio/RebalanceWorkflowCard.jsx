import React, { useMemo, useState } from 'react';

const formatNumber = (value, digits = 6) => {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  try {
    return Number(value).toFixed(digits);
  } catch {
    return String(value);
  }
};

const sumAmounts = (entries = [], keys = ['amount_tao', 'amount']) => {
  return entries.reduce((total, entry) => {
    for (const key of keys) {
      if (entry[key] !== undefined && entry[key] !== null) {
        const amt = parseFloat(entry[key]);
        if (!Number.isNaN(amt)) {
          return total + amt;
        }
      }
    }
    return total;
  }, 0);
};

const RebalanceWorkflowCard = () => {
  const [riskTolerance, setRiskTolerance] = useState('moderate');
  const [targetTimeframe, setTargetTimeframe] = useState('24h');
  const [diversificationMode, setDiversificationMode] = useState('equal_weight');
  const [executing, setExecuting] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const runWorkflow = async () => {
    setExecuting(true);
    setError('');
    try {
      const payload = {
        workflow_name: 'rebalance_with_decision',
        parameters: {
          risk_tolerance: riskTolerance,
          target_timeframe: targetTimeframe,
          diversification_mode: diversificationMode,
        },
        max_steps: 8,
        enable_real_time_updates: true,
      };

      const res = await fetch('/api/orchestrator/workflow/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const json = await res.json();
      setResult(json);
      if (!res.ok || json.success === false) {
        const message = json?.status?.error || json?.error || 'Workflow execution failed';
        throw new Error(message);
      }
    } catch (e) {
      setError(String(e.message || e));
    } finally {
      setExecuting(false);
    }
  };

  const downloadPlan = () => {
    const shared = result?.status?.shared_context || {};
    const executionPlan =
      shared?.execution_plan ||
      shared?.decision_agent_results?.execution_plan ||
      shared?.decision_agent_results?.staking_actions ||
      {};
    const batchOps = shared?.batch_operations || shared?.ui_batch_preview?.operations || [];
    if (!executionPlan && !batchOps?.length) return;

    const payload = {
      workflow_id: result?.workflow_id,
      workflow_name: result?.workflow_name,
      timestamp: new Date().toISOString(),
      execution_plan: executionPlan,
      batch_operations: batchOps,
      risk_validation: shared?.stake_agent_results || {},
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `rebalance_plan_${result?.workflow_id || 'latest'}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const derived = useMemo(() => {
    const status = result?.status || {};
    const shared = status?.shared_context || {};
    const executionPlan =
      shared?.execution_plan ||
      shared?.decision_agent_results?.execution_plan ||
      shared?.decision_agent_results?.staking_actions ||
      {};
    const actions = executionPlan?.actions || [];
    const batchOperations = shared?.batch_operations || shared?.ui_batch_preview?.operations || [];
    const walletBalance = shared?.wallet_balance || shared?.current_wallet_balance;
    const validation = (shared?.stake_agent_results && typeof shared.stake_agent_results === 'object')
      ? shared.stake_agent_results
      : {};
    const issues = validation?.issues || validation?.errors || [];
    const warnings = validation?.warnings || [];
    const planTotal = sumAmounts(actions);
    const batchTotal = sumAmounts(batchOperations, ['amount', 'amount_tao']);
    return {
      status,
      shared,
      executionPlan,
      actions,
      batchOperations,
      validation,
      issues,
      warnings,
      planTotal,
      batchTotal,
      walletBalance,
    };
  }, [result]);

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-lg font-medium text-gray-900">Decision Rebalance Workflow</h3>
        <div className="text-xs text-gray-500 uppercase">
          {result?.workflow_id ? `Workflow: ${result.workflow_id}` : 'Ready'}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-6 gap-3">
        <div>
          <label className="block text-xs text-gray-600 mb-1">Risk Tolerance</label>
          <select
            value={riskTolerance}
            onChange={e => setRiskTolerance(e.target.value)}
            className="w-full border rounded px-2 py-1"
          >
            <option value="low">low</option>
            <option value="moderate">moderate</option>
            <option value="high">high</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">Target Timeframe</label>
          <select
            value={targetTimeframe}
            onChange={e => setTargetTimeframe(e.target.value)}
            className="w-full border rounded px-2 py-1"
          >
            <option value="12h">12h</option>
            <option value="24h">24h</option>
            <option value="48h">48h</option>
            <option value="7d">7d</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">Diversification</label>
          <select
            value={diversificationMode}
            onChange={e => setDiversificationMode(e.target.value)}
            className="w-full border rounded px-2 py-1"
          >
            <option value="equal_weight">equal_weight</option>
            <option value="weighted">weighted</option>
            <option value="single">single</option>
          </select>
        </div>
        <div className="md:col-span-3 flex items-end justify-end space-x-2">
          <button
            disabled={executing}
            onClick={runWorkflow}
            className={`px-3 py-2 rounded text-white ${executing ? 'bg-gray-400' : 'bg-indigo-600 hover:bg-indigo-700'}`}
          >
            {executing ? 'Processing...' : 'Generate Plan'}
          </button>
          <button
            disabled={!derived.actions.length}
            onClick={downloadPlan}
            className="px-3 py-2 rounded border border-gray-300 text-sm text-gray-700 hover:bg-gray-100"
          >
            Download JSON
          </button>
        </div>
      </div>

      {error && <div className="mt-4 text-sm text-red-600">{error}</div>}

      {derived.executionPlan && derived.actions.length > 0 && (
        <div className="mt-4 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <div className="border rounded p-3">
              <p className="text-xs text-gray-500 uppercase mb-1">Execution Plan Actions</p>
              <p className="text-xl font-semibold text-gray-900">{derived.actions.length}</p>
              <p className="text-xs text-gray-500">Total {formatNumber(derived.planTotal)} TAO</p>
            </div>
            <div className="border rounded p-3">
              <p className="text-xs text-gray-500 uppercase mb-1">Batch Operations</p>
              <p className="text-xl font-semibold text-gray-900">{derived.batchOperations.length}</p>
              <p className="text-xs text-gray-500">Total {formatNumber(derived.batchTotal)} TAO</p>
            </div>
            <div className="border rounded p-3">
              <p className="text-xs text-gray-500 uppercase mb-1">Wallet Balance</p>
              <p className="text-xl font-semibold text-gray-900">
                {derived.walletBalance !== undefined ? formatNumber(derived.walletBalance) : 'N/A'}
              </p>
            </div>
            <div className={`border rounded p-3 ${derived.validation?.passed === false ? 'border-red-300' : 'border-green-200'}`}>
              <p className="text-xs text-gray-500 uppercase mb-1">Risk Validation</p>
              <p className={`text-xl font-semibold ${derived.validation?.passed === false ? 'text-red-600' : 'text-green-600'}`}>
                {derived.validation?.passed === false ? 'Failed' : 'Passed'}
              </p>
              <p className="text-xs text-gray-500">
                {derived.issues.length} issue(s) • {derived.warnings.length} warning(s)
              </p>
            </div>
          </div>

          <div className="overflow-x-auto border rounded">
            <table className="min-w-full divide-y divide-gray-200 text-sm">
              <thead className="bg-gray-50">
                <tr className="text-left">
                  <th className="px-3 py-2 font-medium text-gray-600">Action</th>
                  <th className="px-3 py-2 font-medium text-gray-600">Subnet</th>
                  <th className="px-3 py-2 font-medium text-gray-600 text-right">TAO</th>
                  <th className="px-3 py-2 font-medium text-gray-600 text-right">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {derived.actions.map((action, idx) => (
                  <tr key={`${action.action_type || action.type}-${idx}`}>
                    <td className="px-3 py-2 text-gray-800">{(action.action_type || action.type || '').toUpperCase()}</td>
                    <td className="px-3 py-2 text-gray-700">{action.subnet_id || action.netuid}</td>
                    <td className="px-3 py-2 text-right text-gray-900">{formatNumber(action.amount_tao || action.amount)}</td>
                    <td className="px-3 py-2 text-right text-gray-500">{action.reasoning || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {derived.batchOperations.length > 0 && (
            <div>
              <h4 className="text-sm font-semibold text-gray-800 mb-2">Batch Operations</h4>
              <div className="overflow-x-auto border rounded">
                <table className="min-w-full divide-y divide-gray-200 text-sm">
                  <thead className="bg-gray-50">
                    <tr className="text-left">
                      <th className="px-3 py-2 font-medium text-gray-600">Command</th>
                      <th className="px-3 py-2 font-medium text-gray-600">Subnet</th>
                      <th className="px-3 py-2 font-medium text-gray-600 text-right">Amount</th>
                      <th className="px-3 py-2 font-medium text-gray-600 text-right">Meta</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {derived.batchOperations.map((op, idx) => (
                      <tr key={`${op.command}-${idx}`}>
                        <td className="px-3 py-2 text-gray-800">{op.command}</td>
                        <td className="px-3 py-2 text-gray-700">{op.netuid || op.subnet_id}</td>
                        <td className="px-3 py-2 text-right text-gray-900">{formatNumber(op.amount || op.amount_tao)}</td>
                        <td className="px-3 py-2 text-right text-gray-500">
                          {op.drift_pct ? `${formatNumber(op.drift_pct, 2)}% drift` : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {(derived.issues.length > 0 || derived.warnings.length > 0) && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {derived.issues.length > 0 && (
                <div className="border border-red-200 rounded p-3 bg-red-50">
                  <h4 className="text-sm font-semibold text-red-700 mb-2">Risk Issues</h4>
                  <ul className="list-disc list-inside text-sm text-red-700 space-y-1">
                    {derived.issues.map((issue, idx) => (
                      <li key={`issue-${idx}`}>{issue}</li>
                    ))}
                  </ul>
                </div>
              )}
              {derived.warnings.length > 0 && (
                <div className="border border-yellow-200 rounded p-3 bg-yellow-50">
                  <h4 className="text-sm font-semibold text-yellow-700 mb-2">Warnings</h4>
                  <ul className="list-disc list-inside text-sm text-yellow-700 space-y-1">
                    {derived.warnings.map((warning, idx) => (
                      <li key={`warning-${idx}`}>{warning}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default RebalanceWorkflowCard;
