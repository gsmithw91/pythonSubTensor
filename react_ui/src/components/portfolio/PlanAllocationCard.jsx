import React, { useMemo, useState } from 'react';

const parseList = (s) => {
  if (!s) return [];
  return s
    .split(',')
    .map(token => token.trim())
    .filter(Boolean)
    .map(v => parseInt(v, 10))
    .filter(n => !Number.isNaN(n));
};

const parseMap = (s) => {
  if (!s) return {};
  return s
    .split(',')
    .map(pair => pair.trim())
    .filter(Boolean)
    .reduce((acc, item) => {
      const [key, value] = item.split(':').map(part => part.trim());
      if (key && value) {
        const netuid = parseInt(key, 10);
        const amount = parseFloat(value);
        if (!Number.isNaN(netuid) && !Number.isNaN(amount)) {
          acc[netuid] = amount;
        }
      }
      return acc;
    }, {});
};

const formatNumber = (value, digits = 6) => {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  try {
    return Number(value).toFixed(digits);
  } catch {
    return String(value);
  }
};

const PlanAllocationCard = () => {
  const [amount, setAmount] = useState(0.5);
  const [strategy, setStrategy] = useState('risk');
  const [freeze, setFreeze] = useState('');
  const [topN, setTopN] = useState(8);
  const [thresholdPct, setThresholdPct] = useState(2.0);
  const [minTrade, setMinTrade] = useState(0.05);
  const [minKeep, setMinKeep] = useState('3:0.2,17:0.1');
  const [minTradeMap, setMinTradeMap] = useState('45:0.02,46:0.03');
  const [noSell, setNoSell] = useState(true);
  const [summaryMode, setSummaryMode] = useState('detailed');
  const [executing, setExecuting] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const onPlan = async (doExecute = false) => {
    setExecuting(true);
    setError('');
    try {
      const parameters = {
        wallet_name: undefined,
        amount: parseFloat(amount) || 0,
        strategy,
        freeze_netuids: parseList(freeze),
        top_n: parseInt(topN, 10) || 0,
        threshold_pct: parseFloat(thresholdPct) || 0,
        min_trade_tao: parseFloat(minTrade) || 0,
        min_keep_tao: parseMap(minKeep),
        min_trade_map: parseMap(minTradeMap),
        no_sell: !!noSell,
        execute: !!doExecute,
      };

      const payload = {
        workflow_name: 'plan_allocation_workflow',
        parameters,
        max_steps: 6,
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
    let planBlock = shared?.plan;
    if (planBlock && planBlock.plan) planBlock = planBlock.plan;
    if (!planBlock && shared?.stake_agent_results?.plan) planBlock = shared.stake_agent_results.plan;
    if (!planBlock) return;

    const downloadPayload = {
      workflow_id: result?.workflow_id,
      workflow_name: result?.workflow_name,
      timestamp: new Date().toISOString(),
      plan: planBlock,
    };
    const blob = new Blob([JSON.stringify(downloadPayload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `plan_allocation_${result?.workflow_id || 'latest'}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const derived = useMemo(() => {
    const status = result?.status || {};
    const steps = result?.steps || [];
    const shared = status?.shared_context || {};
    let planBlock = shared?.plan;
    if (planBlock && planBlock.plan) planBlock = planBlock.plan;
    if (!planBlock && shared?.stake_agent_results?.plan) planBlock = shared.stake_agent_results.plan;
    const actions = planBlock?.actions || [];
    const floors = planBlock?.min_keep_tao || {};
    const tradeGuards = planBlock?.min_trade_map || {};
    const allocations = planBlock?.target_allocations_pct || {};
    const targetAllocList = Object.entries(allocations)
      .map(([netuid, pct]) => ({ netuid, pct: parseFloat(pct) }))
      .sort((a, b) => b.pct - a.pct)
      .slice(0, 8);
    return {
      status,
      steps,
      shared,
      plan: planBlock,
      actions,
      floors,
      tradeGuards,
      targetAllocList,
    };
  }, [result]);

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-lg font-medium text-gray-900">Plan Staking Allocation (Orchestrator)</h3>
        <div className="flex items-center space-x-2">
          <span className="text-xs text-gray-600">Summary</span>
          <select
            value={summaryMode}
            onChange={e => setSummaryMode(e.target.value)}
            className="border rounded px-2 py-1 text-sm"
          >
            <option value="detailed">Detailed</option>
            <option value="compact">Compact</option>
            <option value="actions">Actions</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-6 gap-3 items-end">
        <div>
          <label className="block text-xs text-gray-600 mb-1">Amount (TAO)</label>
          <input
            type="number"
            step="0.001"
            value={amount}
            onChange={e => setAmount(e.target.value)}
            className="w-full border rounded px-2 py-1"
          />
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">Strategy</label>
          <select
            value={strategy}
            onChange={e => setStrategy(e.target.value)}
            className="w-full border rounded px-2 py-1"
          >
            <option value="risk">risk</option>
            <option value="momentum">momentum</option>
            <option value="equal_weight">equal_weight</option>
          </select>
        </div>
        <div className="md:col-span-2">
          <label className="block text-xs text-gray-600 mb-1">Freeze Subnets</label>
          <input
            type="text"
            placeholder="e.g. 3,17"
            value={freeze}
            onChange={e => setFreeze(e.target.value)}
            className="w-full border rounded px-2 py-1"
          />
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">Top N</label>
          <input
            type="number"
            value={topN}
            onChange={e => setTopN(e.target.value)}
            className="w-full border rounded px-2 py-1"
          />
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">No Sell</label>
          <div className="flex items-center space-x-2">
            <input type="checkbox" checked={noSell} onChange={e => setNoSell(e.target.checked)} />
            <span className="text-sm text-gray-700">Prevent reductions</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-6 gap-3 items-end mt-3">
        <div>
          <label className="block text-xs text-gray-600 mb-1">Drift Threshold %</label>
          <input
            type="number"
            step="0.1"
            value={thresholdPct}
            onChange={e => setThresholdPct(e.target.value)}
            className="w-full border rounded px-2 py-1"
          />
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">Min Trade (TAO)</label>
          <input
            type="number"
            step="0.001"
            value={minTrade}
            onChange={e => setMinTrade(e.target.value)}
            className="w-full border rounded px-2 py-1"
          />
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">Min Keep Map</label>
          <input
            type="text"
            placeholder="netuid:tao,..."
            value={minKeep}
            onChange={e => setMinKeep(e.target.value)}
            className="w-full border rounded px-2 py-1"
          />
        </div>
        <div>
          <label className="block text-xs text-gray-600 mb-1">Min Trade Map</label>
          <input
            type="text"
            placeholder="netuid:tao,..."
            value={minTradeMap}
            onChange={e => setMinTradeMap(e.target.value)}
            className="w-full border rounded px-2 py-1"
          />
        </div>
        <div className="flex space-x-2 md:col-span-2 justify-end">
          <button
            disabled={executing}
            onClick={() => onPlan(false)}
            className={`px-3 py-2 rounded text-white ${executing ? 'bg-gray-400' : 'bg-blue-600 hover:bg-blue-700'}`}
          >
            {executing ? 'Planning...' : 'Plan Only'}
          </button>
          <button
            disabled={executing}
            onClick={() => onPlan(true)}
            className={`px-3 py-2 rounded text-white ${executing ? 'bg-gray-400' : 'bg-green-600 hover:bg-green-700'}`}
          >
            {executing ? 'Executing...' : 'Plan + Execute'}
          </button>
          <button
            disabled={!derived.plan}
            onClick={downloadPlan}
            className="px-3 py-2 rounded border border-gray-300 text-sm text-gray-700 hover:bg-gray-100"
          >
            Download JSON
          </button>
        </div>
      </div>

      {error && <div className="mt-4 text-sm text-red-600">{error}</div>}

      {derived.plan && (
        <div className="mt-4 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <div className="border rounded p-3">
              <p className="text-xs text-gray-500 uppercase mb-1">Workflow ID</p>
              <p className="text-sm font-mono break-all text-gray-800">{result?.workflow_id}</p>
            </div>
            <div className="border rounded p-3">
              <p className="text-xs text-gray-500 uppercase mb-1">Actions</p>
              <p className="text-xl font-semibold text-gray-900">{derived.actions.length}</p>
            </div>
            <div className="border rounded p-3">
              <p className="text-xs text-gray-500 uppercase mb-1">Target Total TAO</p>
              <p className="text-xl font-semibold text-gray-900">{formatNumber(derived.plan?.target_total_tao)}</p>
            </div>
            <div className="border rounded p-3">
              <p className="text-xs text-gray-500 uppercase mb-1">Floors / Guards</p>
              <p className="text-sm text-gray-900">
                {Object.keys(derived.floors || {}).length} floors • {Object.keys(derived.tradeGuards || {}).length} guards
              </p>
            </div>
          </div>

          {summaryMode === 'compact' && (
            <div className="text-sm text-gray-700">
              {derived.actions.length} action(s) targeting {formatNumber(derived.plan?.target_total_tao)} TAO • no-sell {derived.plan?.no_sell ? 'enabled' : 'disabled'}
            </div>
          )}

          {summaryMode !== 'compact' && (
            <>
              <div className="overflow-x-auto border rounded">
                <table className="min-w-full divide-y divide-gray-200 text-sm">
                  <thead className="bg-gray-50">
                    <tr className="text-left">
                      <th className="px-3 py-2 font-medium text-gray-600">Type</th>
                      <th className="px-3 py-2 font-medium text-gray-600">Netuid</th>
                      <th className="px-3 py-2 font-medium text-gray-600 text-right">TAO</th>
                      <th className="px-3 py-2 font-medium text-gray-600 text-right">Alpha</th>
                      <th className="px-3 py-2 font-medium text-gray-600 text-right">Drift %</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {(summaryMode === 'actions' ? derived.actions : derived.actions.slice(0, 10)).map((action, idx) => (
                      <tr key={`${action.type}-${action.netuid}-${idx}`}>
                        <td className="px-3 py-2 text-gray-800">{(action.type || '').toUpperCase()}</td>
                        <td className="px-3 py-2 text-gray-700">{action.netuid}</td>
                        <td className="px-3 py-2 text-gray-900 text-right">{formatNumber(action.amount_tao)}</td>
                        <td className="px-3 py-2 text-gray-700 text-right">{formatNumber(action.amount_alpha)}</td>
                        <td className="px-3 py-2 text-gray-500 text-right">
                          {action.drift_pct !== undefined ? formatNumber(action.drift_pct, 2) : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {summaryMode !== 'actions' && derived.actions.length > 10 && (
                <p className="text-xs text-gray-500">Showing first 10 actions of {derived.actions.length} total.</p>
              )}
            </>
          )}

          {derived.targetAllocList.length > 0 && (
            <div>
              <h4 className="text-sm font-semibold text-gray-800 mb-2">Target Allocation % (Top 8)</h4>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2 text-sm text-gray-700">
                {derived.targetAllocList.map(item => (
                  <div key={item.netuid} className="border rounded px-3 py-2">
                    <div className="text-xs text-gray-500 uppercase">Netuid {item.netuid}</div>
                    <div className="text-sm font-medium text-gray-900">{formatNumber(item.pct, 2)}%</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default PlanAllocationCard;
