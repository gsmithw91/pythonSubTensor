import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';
import { buildBackendUrl } from '../../utils/backendBase';

export default function StakeCard() {
  const [netuid, setNetuid] = useState('');
  const [amount, setAmount] = useState('0.10');
  const [mode, setMode] = useState('add'); // 'add' | 'remove'
  const [loading, setLoading] = useState(false);
  const [balance, setBalance] = useState(null);
  const [message, setMessage] = useState('');

  // Pull default netuid from URL query if present
  useEffect(() => {
    try {
      const params = new URLSearchParams(window.location.search);
      const nu = params.get('netuid');
      if (nu) setNetuid(nu);
    } catch {}
  }, []);

  // Load wallet balance (optional)
  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const res = await orchestratorApi.executeAgentCommand({
          agent_name: 'stake_agent',
          command: 'btcli_wallet_balance',
          parameters: {}
        });
        if (mounted && res && (res.success || res.data)) {
          const data = res.data || res.result || {};
          setBalance(data);
        }
      } catch {
        // ignore
      }
    })();
    return () => { mounted = false; };
  }, []);

  const confirmLimits = (amt, isAdd) => {
    const n = Number(amt);
    if (!Number.isFinite(n) || n <= 0) {
      return window.confirm('Amount looks invalid or non-positive. Continue anyway?');
    }
    // Soft limits — just ask for confirmation when outside typical ranges
    if (isAdd && n > 5) {
      return window.confirm('Large add (> 5 TAO). Confirm to proceed.');
    }
    if (!isAdd && n > 10) {
      return window.confirm('Large unstake (> 10 α). Confirm to proceed.');
    }
    if (n < 0.0001) {
      return window.confirm('Very small amount (< 0.0001). Confirm to proceed.');
    }
    return true;
  };

  const runStake = async () => {
    if (loading) return;
    setMessage('');
    const isAdd = mode === 'add';
    const amt = amount.trim();
    const nid = netuid.trim();
    if (!nid) { setMessage('Enter a subnet ID'); return; }
    if (!amt) { setMessage('Enter an amount'); return; }
    if (!confirmLimits(amt, isAdd)) return;

    setLoading(true);
    try {
      const cmd = isAdd ? 'btcli_stake_add' : 'btcli_stake_remove';
      const params = { netuid: parseInt(nid, 10), amount: parseFloat(amt) };
      const res = await orchestratorApi.executeAgentCommand({ agent_name: 'stake_agent', command: cmd, parameters: params });
      if (!res || res.success === false) throw new Error(res?.error || 'Stake command failed');
      setMessage('Request submitted. Monitor backend logs or Discord for confirmation.');
    } catch (e) {
      setMessage('Error: ' + (e.message || String(e)));
    } finally {
      setLoading(false);
    }
  };

  const returnsUrl = netuid
    ? buildBackendUrl('/returns', { scope: 'all', mode: 'all', netuids: netuid, timeframe: '1h', res_hint: '1m' })
    : buildBackendUrl('/returns');

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-lg font-semibold text-gray-900">Stake</h3>
        <a href={returnsUrl} className="text-xs text-indigo-600 hover:underline" target="_blank" rel="noreferrer">Open Returns</a>
      </div>

      <div className="space-y-2">
        <div>
          <label className="text-xs text-gray-600">Subnet ID</label>
          <input className="w-full border rounded px-2 py-1" value={netuid} onChange={(e)=>setNetuid(e.target.value)} placeholder="e.g., 62" />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="text-xs text-gray-600">Mode</label>
            <select className="w-full border rounded px-2 py-1" value={mode} onChange={(e)=>setMode(e.target.value)}>
              <option value="add">Add (TAO)</option>
              <option value="remove">Unstake (alpha)</option>
            </select>
          </div>
          <div>
            <label className="text-xs text-gray-600">Amount</label>
            <input className="w-full border rounded px-2 py-1" value={amount} onChange={(e)=>setAmount(e.target.value)} />
          </div>
        </div>
      </div>

      <div className="mt-3 flex items-center gap-2">
        <button onClick={runStake} disabled={loading} className={`px-3 py-1 rounded text-white ${loading ? 'bg-gray-400' : (mode === 'add' ? 'bg-emerald-600 hover:bg-emerald-700' : 'bg-rose-600 hover:bg-rose-700')}`}>{loading ? 'Submitting…' : (mode === 'add' ? 'Add Stake' : 'Unstake')}</button>
        {balance && (
          <span className="text-xs text-gray-500">Free TAO: {Number(balance.free_tao || balance.free || 0).toFixed(6)}</span>
        )}
      </div>

      {message && <div className="mt-2 text-xs text-gray-700">{message}</div>}
      <div className="mt-2 text-xs text-gray-500">Admin-only wallet writes are enforced server-side.</div>
    </div>
  );
}
