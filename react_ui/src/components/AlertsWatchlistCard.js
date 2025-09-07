import React, { useEffect, useState } from 'react';
import orchestratorApi from '../services/orchestratorApi';

export default function AlertsWatchlistCard() {
  const [tiers, setTiers] = useState({ '1m': [], '5m': [], '15m': [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  async function load() {
    setLoading(true);
    setError('');
    const res = await orchestratorApi.getAlertTiersSnapshot();
    if (res && res.success) {
      setTiers(res.tiers || { '1m': [], '5m': [], '15m': [] });
    } else {
      setError(res.error || 'Failed to load');
    }
    setLoading(false);
  }

  useEffect(() => { load(); }, []);

  async function promote(n, tier) {
    await orchestratorApi.promoteAlertTier({ netuid: n, tier });
    await load();
  }
  async function demote(n) {
    await orchestratorApi.demoteAlertTier({ netuid: n });
    await load();
  }
  async function removeN(n) {
    await orchestratorApi.removeAlertTier({ netuid: n });
    await load();
  }

  async function quickStakeAdd(n) {
    const amt = prompt(`Add stake to subnet ${n} (TAO amount):`, '0.10');
    if (!amt) return;
    try {
      await orchestratorApi.executeAgentCommand({
        agent_name: 'stake_agent',
        command: 'btcli_stake_add',
        parameters: { netuid: parseInt(n, 10), amount: parseFloat(amt) }
      });
      alert('Stake add requested');
    } catch (e) {
      alert('Stake add failed: ' + e.message);
    }
  }

  async function quickStakeRemove(n) {
    const amt = prompt(`Remove stake from subnet ${n} (alpha amount):`, '0.10');
    if (!amt) return;
    try {
      await orchestratorApi.executeAgentCommand({
        agent_name: 'stake_agent',
        command: 'btcli_stake_remove',
        parameters: { netuid: parseInt(n, 10), amount: parseFloat(amt) }
      });
      alert('Stake removal requested');
    } catch (e) {
      alert('Stake removal failed: ' + e.message);
    }
  }

  const renderTier = (name, items) => (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="flex items-center justify-between mb-2">
        <h4 className="text-sm font-semibold text-gray-800">{name} Watch</h4>
        <span className="text-xs text-gray-500">{items.length} tracked</span>
      </div>
      {items.length === 0 ? (
        <div className="text-xs text-gray-500">(none)</div>
      ) : (
        <div className="space-y-2">
          {items.map((n) => (
            <div key={`${name}-${n}`} className="flex items-center justify-between text-sm">
              <span className="font-mono">{n}</span>
              <div className="space-x-2">
                {name !== '1m' && (
                  <button onClick={() => promote(n, name === '5m' ? '1m' : '5m')} className="px-2 py-0.5 text-xs bg-blue-600 text-white rounded">Promote</button>
                )}
                {name !== '15m' && (
                  <button onClick={() => demote(n)} className="px-2 py-0.5 text-xs bg-yellow-500 text-white rounded">Demote</button>
                )}
                <button onClick={() => removeN(n)} className="px-2 py-0.5 text-xs bg-gray-500 text-white rounded">Remove</button>
                <button onClick={() => quickStakeAdd(n)} className="px-2 py-0.5 text-xs bg-emerald-600 text-white rounded">Add</button>
                <button onClick={() => quickStakeRemove(n)} className="px-2 py-0.5 text-xs bg-rose-600 text-white rounded">Unstake</button>
                <a
                  href={require('../utils/backendBase').buildBackendUrl('/returns', { scope: 'all', mode: 'all', netuids: n, timeframe: '1h', res_hint: '1m' })}
                  className="px-2 py-0.5 text-xs bg-indigo-600 text-white rounded"
                  target="_blank"
                  rel="noreferrer"
                >View</a>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-lg font-semibold text-gray-900">Alerts Watchlist</h3>
        <button onClick={load} className="px-3 py-1 text-xs bg-blue-600 text-white rounded">Refresh</button>
      </div>
      {loading ? (
        <div className="text-sm text-gray-500">Loading…</div>
      ) : error ? (
        <div className="text-sm text-red-600">{error}</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {renderTier('1m', tiers['1m'] || [])}
          {renderTier('5m', tiers['5m'] || [])}
          {renderTier('15m', tiers['15m'] || [])}
        </div>
      )}
    </div>
  );
}
