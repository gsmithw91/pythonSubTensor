import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';

export default function RebalanceRulesPanel({ walletNameDefault = 'STSCryptoVid' }) {
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [wallet, setWallet] = useState(walletNameDefault);
  const [snapshotId, setSnapshotId] = useState('');
  const [drift, setDrift] = useState('5.0');
  const [minTrade, setMinTrade] = useState('0.05');
  const [autoExec, setAutoExec] = useState(false);
  const [dryRun, setDryRun] = useState(true);

  const loadRules = async () => {
    setLoading(true); setError('');
    try {
      const res = await orchestratorApi.getRebalanceRules();
      if (res && res.success && Array.isArray(res.rules) && res.rules.length) {
        const r = res.rules[0];
        setWallet(r.wallet_name || walletNameDefault);
        setSnapshotId(r.snapshot_id || '');
        setDrift(String(r.drift_threshold_pct ?? '5.0'));
        setMinTrade(String(r.min_trade_tao ?? '0.05'));
        setAutoExec(Boolean(r.execute_auto));
        setDryRun(Boolean(r.dry_run));
      }
    } catch (e) {
      setError(String(e.message || e));
    } finally { setLoading(false); }
  };

  useEffect(() => { loadRules(); }, []);

  const saveRules = async () => {
    setSaving(true); setError('');
    try {
      const payload = {
        wallet_name: wallet,
        snapshot_id: snapshotId,
        drift_threshold_pct: parseFloat(drift || '5.0') || 5.0,
        min_trade_tao: parseFloat(minTrade || '0.05') || 0.05,
        execute_auto: !!autoExec,
        dry_run: !!dryRun,
      };
      const res = await orchestratorApi.setRebalanceRules(payload);
      if (!(res && res.success)) throw new Error(res?.error || 'Failed to save');
    } catch (e) {
      setError(String(e.message || e));
    } finally { setSaving(false); }
  };

  return (
    <div className="border rounded p-3 space-y-2" data-testid="rebalance-rules">
      <div className="font-semibold text-gray-900">Rebalance Rules</div>
      {error && <div className="text-sm text-red-600">{error}</div>}
      <div className="grid grid-cols-2 md:grid-cols-3 gap-2 text-sm">
        <input className="border rounded px-2 py-1" value={wallet} onChange={e=>setWallet(e.target.value)} placeholder="wallet_name" />
        <input className="border rounded px-2 py-1" value={snapshotId} onChange={e=>setSnapshotId(e.target.value)} placeholder="snapshot_id (optional)" />
        <input className="border rounded px-2 py-1" value={drift} onChange={e=>setDrift(e.target.value)} placeholder="drift_threshold_pct" />
        <input className="border rounded px-2 py-1" value={minTrade} onChange={e=>setMinTrade(e.target.value)} placeholder="min_trade_tao" />
        <label className="flex items-center gap-2"><input type="checkbox" checked={autoExec} onChange={e=>setAutoExec(e.target.checked)} /> Auto-execute</label>
        <label className="flex items-center gap-2"><input type="checkbox" checked={dryRun} onChange={e=>setDryRun(e.target.checked)} /> Dry-run</label>
      </div>
      <div>
        <button onClick={saveRules} disabled={saving || loading} className="px-3 py-1 rounded bg-indigo-600 text-white" data-testid="save-rules">{saving ? 'Saving…' : 'Save Rules'}</button>
      </div>
    </div>
  );
}

