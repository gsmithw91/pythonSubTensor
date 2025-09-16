import React, { useEffect, useState } from 'react';
import useComponentLogger from '../../hooks/useComponentLogger';
import orchestratorApi from '../../services/orchestratorApi';
import RebalanceRulesPanel from './RebalanceRulesPanel';

export default function RebalancePanel() {
  const logger = useComponentLogger('RebalancePanel');
  const [wallet, setWallet] = useState('');
  const [targetCount, setTargetCount] = useState(6);
  const [timeframe, setTimeframe] = useState('24h');
  const [resHint, setResHint] = useState('5m');
  const [investAmount, setInvestAmount] = useState('0');
  const [riskTol, setRiskTol] = useState('moderate');
  const [maxWeight, setMaxWeight] = useState('0.5');
  const [minStake, setMinStake] = useState('0.1');
  const [preferDocs, setPreferDocs] = useState(true);
  const [planning, setPlanning] = useState(false);
  const [executing, setExecuting] = useState(false);
  const [plan, setPlan] = useState(null);
  const [error, setError] = useState('');
  const [status, setStatus] = useState({ targets: {}, alloc: {}, drifts: [] });
  const [targetsEditing, setTargetsEditing] = useState([]);

  const loadStatus = async () => {
    try {
      const res = await orchestratorApi.getRebalanceStatus();
      if (res && res.success) {
        setStatus(res);
        const t = res.targets || {};
        const arr = Object.keys(t).map(k => ({ netuid: Number(k), target_pct: Number(t[k]) }));
        if (arr.length) setTargetsEditing(arr);
      }
    } catch (e) {}
  };
  useEffect(() => { loadStatus(); }, []);

  const callAgent = async (dryRun) => {
    const payload = {
      agent_name: 'rebalance_agent',
      command: 'rebalance',
      parameters: {
        wallet_name: wallet || undefined,
        dry_run: dryRun,
        target_count: Number(targetCount) || 6,
        timeframe,
        res_hint: resHint,
        invest_amount: parseFloat(investAmount || '0') || 0,
        risk_tolerance: riskTol,
        max_weight: parseFloat(maxWeight || '0.5') || 0.5,
        min_stake: parseFloat(minStake || '0.1') || 0.1,
        knowledge_prefer_docs: !!preferDocs,
      }
    };
    const res = await fetch('/api/orchestrator/agent/execute', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await res.json();
    // unwrap if formatted
    const raw = data?.data?.raw_result || data;
    return raw;
  };

  const planRebalance = async () => {
    setPlanning(true);
    setError('');
    try {
      logger.userInteraction('click','plan');
      const res = await callAgent(true);
      if (res && res.success) setPlan(res.plan || res);
      else setError(res?.error || 'Plan failed');
    } catch (e) {
      setError(String(e));
    } finally {
      setPlanning(false);
    }
  };

  const executeRebalance = async () => {
    if (!plan) return;
    setExecuting(true);
    setError('');
    try {
      logger.userInteraction('click','execute');
      const res = await callAgent(false);
      if (res && res.success) {
        // show results in plan area
        setPlan((prev) => ({ ...(prev || {}), executed: true, results: res.results || [] }));
      } else {
        setError(res?.error || 'Execution failed');
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setExecuting(false);
    }
  };

  const saveTargets = async () => {
    setError('');
    try {
      const wallet_name = wallet || 'STSCryptoVid';
      const snapshot_id = '';
      const targets = (targetsEditing || []).filter(r => r && r.netuid !== '' && r.target_pct !== '');
      const res = await orchestratorApi.setRebalanceTargets({ wallet_name, snapshot_id, targets });
      if (!(res && res.success)) throw new Error(res?.error || 'Failed saving targets');
      await loadStatus();
    } catch (e) { setError(String(e.message || e)); }
  };

  const deltas = plan?.deltas || {};
  const docStatus = plan?.doc_status || {};

  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-4" data-testid="panel-rebalance">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900" data-testid="title-rebalance">Portfolio Rebalance</h3>
        <div className="flex items-center gap-2">
          <button onClick={planRebalance} disabled={planning} className="px-3 py-1 rounded bg-blue-600 text-white" data-testid="rebalance-plan">{planning ? 'Planning…' : 'Plan'}</button>
          <button onClick={executeRebalance} disabled={!plan || executing} className="px-3 py-1 rounded bg-emerald-600 text-white" data-testid="rebalance-execute">{executing ? 'Executing…' : 'Execute'}</button>
        </div>
      </div>

      {error && <div className="text-sm text-red-600">{error}</div>}

      <RebalanceRulesPanel />

      <div className="border rounded p-3 space-y-2" data-testid="rebalance-targets">
        <div className="font-semibold text-gray-900">Targets</div>
        <div className="text-xs text-gray-600">Edit target allocations (%). Drift = |current - target|.</div>
        <div className="max-h-64 overflow-auto">
          <table className="min-w-full text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="text-left px-2 py-1">Netuid</th>
                <th className="text-left px-2 py-1">Current %</th>
                <th className="text-left px-2 py-1">Target %</th>
                <th className="text-left px-2 py-1">Drift %</th>
              </tr>
            </thead>
            <tbody>
              {(targetsEditing.length ? targetsEditing : [{ netuid: '', target_pct: '' }]).map((row, idx) => {
                const cur = status.alloc?.[row.netuid] ?? 0;
                const drift = Math.abs((Number(cur)||0) - (Number(row.target_pct)||0));
                return (
                  <tr key={idx} className="odd:bg-white even:bg-gray-50">
                    <td className="px-2 py-1"><input className="border rounded px-2 py-1 w-24" value={row.netuid} onChange={e=>{
                      const v=[...targetsEditing]; v[idx]={...v[idx], netuid: e.target.value === '' ? '' : Number(e.target.value)}; setTargetsEditing(v);
                    }} /></td>
                    <td className="px-2 py-1">{(cur||0).toFixed(2)}</td>
                    <td className="px-2 py-1"><input className="border rounded px-2 py-1 w-24" value={row.target_pct} onChange={e=>{
                      const v=[...targetsEditing]; v[idx]={...v[idx], target_pct: e.target.value === '' ? '' : Number(e.target.value)}; setTargetsEditing(v);
                    }} /></td>
                    <td className="px-2 py-1">{drift.toFixed(2)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="flex gap-2">
          <button className="px-3 py-1 rounded bg-gray-200" onClick={()=>setTargetsEditing([...targetsEditing, { netuid: '', target_pct: '' }])}>Add Row</button>
          <button className="px-3 py-1 rounded bg-indigo-600 text-white" onClick={saveTargets} data-testid="save-targets">Save Targets</button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 gap-2">
        <input value={wallet} onChange={e=>setWallet(e.target.value)} placeholder="wallet_name (optional)" className="border rounded px-2 py-1" />
        <input value={targetCount} onChange={e=>setTargetCount(e.target.value)} placeholder="target_count" className="border rounded px-2 py-1" />
        <select value={timeframe} onChange={e=>{ setTimeframe(e.target.value); logger.userInteraction('change','timeframe',{value:e.target.value}); }} className="border rounded px-2 py-1">
          {['24h','12h','48h','7d'].map(t => <option key={t}>{t}</option>)}
        </select>
        <select value={resHint} onChange={e=>{ setResHint(e.target.value); logger.userInteraction('change','res_hint',{value:e.target.value}); }} className="border rounded px-2 py-1">
          {['1m','5m','15m','1h'].map(t => <option key={t}>{t}</option>)}
        </select>
        <input value={investAmount} onChange={e=>setInvestAmount(e.target.value)} placeholder="invest_amount" className="border rounded px-2 py-1" />
        <select value={riskTol} onChange={e=>setRiskTol(e.target.value)} className="border rounded px-2 py-1">
          {['low','moderate','high'].map(t => <option key={t}>{t}</option>)}
        </select>
        <input value={maxWeight} onChange={e=>setMaxWeight(e.target.value)} placeholder="max_weight" className="border rounded px-2 py-1" />
        <input value={minStake} onChange={e=>setMinStake(e.target.value)} placeholder="min_stake" className="border rounded px-2 py-1" />
        <label className="text-sm text-gray-700 flex items-center gap-1"><input type="checkbox" checked={preferDocs} onChange={e=>setPreferDocs(e.target.checked)} /> Prefer subnets with docs</label>
      </div>

      {plan && (
        <div className="border rounded p-3">
          <div className="font-medium text-gray-800 mb-2">Plan</div>
          <div className="text-sm text-gray-700">Total current: {plan.total_current} • Total target: {plan.total_target}</div>
          <div className="mt-2 max-h-72 overflow-auto">
            <table className="min-w-full text-sm">
              <thead className="bg-gray-50">
                <tr>
                  <th className="text-left px-2 py-1">Netuid</th>
                  <th className="text-left px-2 py-1">Have</th>
                  <th className="text-left px-2 py-1">Target</th>
                  <th className="text-left px-2 py-1">Delta</th>
                  <th className="text-left px-2 py-1">Doc</th>
                </tr>
              </thead>
              <tbody>
                {Object.keys({ ...(plan.current||{}), ...(plan.target||{}) }).map(k => parseInt(k,10)).sort((a,b)=>a-b).map(n => {
                  const have = plan.current?.[n] || 0;
                  const want = plan.target?.[n] || 0;
                  const d = (plan.deltas?.[n]) ?? (want - have);
                  const doc = docStatus?.[n];
                  return (
                    <tr key={n} className="odd:bg-white even:bg-gray-50">
                      <td className="px-2 py-1">{n}</td>
                      <td className="px-2 py-1">{have}</td>
                      <td className="px-2 py-1">{want}</td>
                      <td className="px-2 py-1">{d}</td>
                      <td className="px-2 py-1">{doc ? (doc.status || 'unknown') : '—'}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {plan.executed && plan.results && (
            <div className="mt-3">
              <div className="font-medium text-gray-800 mb-1">Execution Results</div>
              <ul className="text-xs list-disc list-inside">
                {plan.results.map((r,i)=>(
                  <li key={i}>{r.action} {r.amount} on {r.netuid}: {r.result?.returncode === 0 ? 'ok' : (r.result?.stderr || 'fail')}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
