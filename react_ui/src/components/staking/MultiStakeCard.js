import React, { useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';

export default function MultiStakeCard() {
  const [entries, setEntries] = useState('62, 0.10\n83, 0.10\n93, 0.10');
  const [mode, setMode] = useState('add'); // add | remove
  const [batchMode, setBatchMode] = useState('per_line'); // per_line | equal_split | strategy
  const [equalNetuids, setEqualNetuids] = useState('62,83,93');
  const [equalTotal, setEqualTotal] = useState('0.30');
  const [strategyFile, setStrategyFile] = useState('data/strategies/strategy_json.json');
  const [running, setRunning] = useState(false);
  const [validateFirst, setValidateFirst] = useState(true);
  const [log, setLog] = useState([]);

  const parseEntries = () => {
    return entries
      .split(/\n+/)
      .map(line => line.trim())
      .filter(Boolean)
      .map(line => {
        const [n, a] = line.split(',').map(s => (s || '').trim());
        return { netuid: parseInt(n, 10), amount: parseFloat(a) };
      })
      .filter(e => Number.isFinite(e.netuid) && Number.isFinite(e.amount) && e.amount > 0);
  };

  const runBatch = async () => {
    if (running) return;
    setRunning(true);
    setLog([]);
    try {
      if (batchMode === 'equal_split') {
        // Equal split: compute per-netuid amount and submit
        const ids = (equalNetuids || '')
          .split(',')
          .map(s => parseInt(s.trim(), 10))
          .filter(n => Number.isFinite(n));
        const total = parseFloat(equalTotal || '0');
        if (!ids.length || !(total > 0)) {
          alert('Provide netuids CSV and a positive total TAO');
          setRunning(false);
          return;
        }
        const per = total / ids.length;
        const confirmMsg = `Add (equal split) ${total} TAO across ${ids.length} netuids ≈ ${per.toFixed(6)} each. Continue?`;
        if (!window.confirm(confirmMsg)) { setRunning(false); return; }
        // Optional risk validation
        if (validateFirst) {
          try {
            const ops = ids.map(n => ({ netuid: n, amount: per }));
            const vr = await orchestratorApi.executeAgentCommand({
              agent_name: 'stake_agent',
              command: 'validate_batch_risk_limits',
              parameters: { stake_operations: ops }
            });
            const v = (vr?.data || vr?.result || vr) || {};
            if (v.passed === false || (v.issues && v.issues.length)) {
              const detail = (v.issues || []).join('\n- ');
              const cont = window.confirm(`Risk validation flagged issues:\n- ${detail || 'unknown'}\nProceed anyway?`);
              if (!cont) { setRunning(false); return; }
            }
          } catch (e) {
            const cont = window.confirm(`Risk validation failed (${e.message || e}). Proceed anyway?`);
            if (!cont) { setRunning(false); return; }
          }
        }
        // Use batch add tool when possible
        try {
          const ops = ids.map(n => ({ netuid: n, amount: per }));
          const res = await orchestratorApi.executeAgentCommand({
            agent_name: 'stake_agent',
            command: 'batch_stake_add',
            parameters: { operations: ops }
          });
          if (!res || res.success === false) throw new Error(res?.error || 'batch_stake_add failed');
          setLog(l => [...l, '✅ batch_stake_add submitted']);
        } catch (e) {
          // Fallback: loop per operation
          for (const n of ids) {
            setLog(l => [...l, `Submitting add ${per.toFixed(6)} on ${n}…`]);
            const res2 = await orchestratorApi.executeAgentCommand({
              agent_name: 'stake_agent',
              command: 'btcli_stake_add',
              parameters: { netuid: n, amount: per }
            });
            if (!res2 || res2.success === false) setLog(l => [...l, `❌ ${n}: ${res2?.error || 'failed'}`]);
            else setLog(l => [...l, `✅ ${n}: submitted`]);
          }
        }
        setLog(l => [...l, 'Batch complete. Monitor logs/Discord for confirmations.']);
      } else if (batchMode === 'strategy') {
        // Drive via Strategy Agent automation (immediate execution)
        const file = strategyFile.trim();
        if (!file) { alert('Provide a strategy file path'); setRunning(false); return; }
        setLog(l => [...l, `Executing strategy from ${file}…`]);
        const res = await orchestratorApi.executeAgentCommand({
          agent_name: 'strategy_agent',
          command: 'select_and_execute_strategy',
          parameters: { strategy_file: file, execution_mode: 'immediate' }
        });
        if (!res || res.success === false) throw new Error(res?.error || 'strategy execution failed');
        setLog(l => [...l, '✅ Strategy execution submitted']);
      } else {
        // per_line mode
        const rows = parseEntries();
        if (!rows.length) {
          alert('Provide one "netuid, amount" per line');
          setRunning(false);
          return;
        }
        const confirmMsg = `${mode === 'add' ? 'Add' : 'Unstake'} ${rows.length} operation(s). Continue?`;
        if (!window.confirm(confirmMsg)) { setRunning(false); return; }
        // Optional risk validation (only for Add)
        if (validateFirst && mode === 'add') {
          try {
            const vr = await orchestratorApi.executeAgentCommand({
              agent_name: 'stake_agent',
              command: 'validate_batch_risk_limits',
              parameters: { stake_operations: rows }
            });
            const v = (vr?.data || vr?.result || vr) || {};
            if (v.passed === false || (v.issues && v.issues.length)) {
              const detail = (v.issues || []).join('\n- ');
              const cont = window.confirm(`Risk validation flagged issues:\n- ${detail || 'unknown'}\nProceed anyway?`);
              if (!cont) { setRunning(false); return; }
            }
          } catch (e) {
            const cont = window.confirm(`Risk validation failed (${e.message || e}). Proceed anyway?`);
            if (!cont) { setRunning(false); return; }
          }
        }
        for (const r of rows) {
          setLog(l => [...l, `Submitting ${mode} ${r.amount} on ${r.netuid}…`]);
          const cmd = mode === 'add' ? 'btcli_stake_add' : 'btcli_stake_remove';
          const res = await orchestratorApi.executeAgentCommand({
            agent_name: 'stake_agent',
            command: cmd,
            parameters: { netuid: r.netuid, amount: r.amount }
          });
          if (!res || res.success === false) setLog(l => [...l, `❌ ${r.netuid}: ${res?.error || 'failed'}`]);
          else setLog(l => [...l, `✅ ${r.netuid}: submitted`]);
        }
        setLog(l => [...l, 'Batch complete. Monitor logs/Discord for confirmations.']);
      }
    } catch (e) {
      setLog(l => [...l, `Error: ${e.message || String(e)}`]);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-lg font-semibold text-gray-900">Multi‑Stake</h3>
        <span className="text-xs text-gray-500">Batch add/unstake</span>
      </div>
      <div className="space-y-2">
        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="text-xs text-gray-600">Stake Mode</label>
            <select className="w-full border rounded px-2 py-1" value={mode} onChange={(e)=>setMode(e.target.value)}>
              <option value="add">Add (TAO)</option>
              <option value="remove">Unstake (alpha)</option>
            </select>
          </div>
          <div>
            <label className="text-xs text-gray-600">Batch Type</label>
            <select className="w-full border rounded px-2 py-1" value={batchMode} onChange={(e)=>setBatchMode(e.target.value)}>
              <option value="per_line">Per line</option>
              <option value="equal_split">Equal split (total TAO)</option>
              <option value="strategy">From strategy file</option>
            </select>
          </div>
        </div>

        {batchMode === 'per_line' && (
          <div>
            <label className="text-xs text-gray-600">Entries (one per line): netuid, amount</label>
            <textarea className="w-full border rounded px-2 py-1 h-24" value={entries} onChange={(e)=>setEntries(e.target.value)} />
          </div>
        )}

        {batchMode === 'equal_split' && (
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-xs text-gray-600">Netuids (CSV)</label>
              <input className="w-full border rounded px-2 py-1" value={equalNetuids} onChange={(e)=>setEqualNetuids(e.target.value)} placeholder="e.g., 62,83,93" />
            </div>
            <div>
              <label className="text-xs text-gray-600">Total TAO</label>
              <input className="w-full border rounded px-2 py-1" value={equalTotal} onChange={(e)=>setEqualTotal(e.target.value)} placeholder="e.g., 1.0" />
            </div>
          </div>
        )}

        {batchMode === 'strategy' && (
          <div>
            <label className="text-xs text-gray-600">Strategy File Path</label>
            <div className="flex gap-2">
              <input className="w-full border rounded px-2 py-1" value={strategyFile} onChange={(e)=>setStrategyFile(e.target.value)} placeholder="data/strategies/strategy_json.json" />
              <button
                onClick={async ()=>{
                  try {
                    // Ask strategy agent for available strategies, pick most recent
                    const res = await orchestratorApi.executeAgentCommand({ agent_name: 'strategy_agent', command: 'list_available_strategies', parameters: {} });
                    const items = (res?.data || res?.result || {}).strategies || [];
                    if (!items.length) { alert('No strategies found'); return; }
                    items.sort((a, b) => (new Date(b.created_at || 0)) - (new Date(a.created_at || 0)));
                    setStrategyFile(items[0].file_path);
                  } catch (e) {
                    alert('Failed to resolve latest strategy: ' + (e.message || e));
                  }
                }}
                className="px-2 py-1 text-xs rounded bg-indigo-600 text-white hover:bg-indigo-700"
              >Use latest</button>
            </div>
            <div className="text-xs text-gray-500 mt-1">Executes via Strategy Agent (immediate).</div>
          </div>
        )}

        <div className="flex items-center justify-between">
          <label className="flex items-center gap-2 text-xs text-gray-700">
            <input type="checkbox" checked={validateFirst} onChange={(e)=>setValidateFirst(e.target.checked)} />
            Validate risk before execution (recommended)
          </label>
          <button onClick={runBatch} disabled={running} className={`px-3 py-1 rounded text-white ${running ? 'bg-gray-400' : 'bg-blue-600 hover:bg-blue-700'}`}>{running ? 'Running…' : 'Run Batch'}</button>
        </div>
      </div>
      {log.length > 0 && (
        <div className="mt-3 bg-gray-50 border rounded p-2 text-xs text-gray-700 max-h-40 overflow-auto">
          {log.map((l, i) => (<div key={i}>{l}</div>))}
        </div>
      )}
      <div className="mt-2 text-xs text-gray-500">Writes require admin permissions; backend enforces. Use small test amounts first.</div>
    </div>
  );
}
