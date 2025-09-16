import React, { useEffect, useMemo, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';

function normalizeRows(input) {
  const rows = Array.isArray(input) ? input : [];
  return rows.map((r) => {
    const netuid = r.netuid ?? r.Netuid ?? null;
    const name = r.name ?? r.Name ?? (netuid != null ? `Subnet ${netuid}` : 'Unknown');
    const price = r.price_tau_per_alpha ?? r['Price (τ_in/α_in)'] ?? r['Price'] ?? null;
    const emission = r.emission_tau ?? r['Emission (τ)'] ?? r['Emission τ'] ?? r['Emission'] ?? null;
    const updated = r.updated_at ?? null;
    return { netuid, name, price_tau_per_alpha: price, emission_tau: emission, updated_at: updated };
  }).filter(r => r.netuid != null && r.name);
}

function fmtNum(v) {
  if (v == null || v === '') return '—';
  const n = Number(v);
  if (Number.isNaN(n)) return String(v);
  // Use compact formatting for small numbers
  if (Math.abs(n) >= 1) return n.toFixed(4);
  return n.toFixed(6);
}

export default function SubnetRegistryPanel() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [lastRefreshCount, setLastRefreshCount] = useState(null);
  const [lastRefreshedAt, setLastRefreshedAt] = useState(null);

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await orchestratorApi.getSubnetRegistry();
      if (data && data.success) setRows(normalizeRows(data.rows || []));
      else setError(data.error || 'Failed to load registry');
    } catch (e) {
      setError(String(e.message || e));
    } finally {
      setLoading(false);
    }
  };

  const refresh = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await orchestratorApi.request('/api/subnets/refresh', { method: 'POST', body: '{}' });
      if (data && data.success) {
        setLastRefreshCount(typeof data.count === 'number' ? data.count : (data.rows?.length ?? null));
        setLastRefreshedAt(new Date().toISOString());
        // Prefer fresh rows from refresh response if present
        const fresh = normalizeRows(data.rows || []);
        if (fresh.length > 0) setRows(fresh);
        else await load();
      } else {
        setError(data.error || 'Failed to refresh registry');
        await load();
      }
    } catch (e) {
      setError(String(e.message || e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const rowCount = rows.length;

  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-3">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-lg font-semibold text-gray-900">Subnet Registry</h3>
          <div className="text-xs text-gray-500 mt-0.5">
            Rows: {rowCount}{lastRefreshCount != null ? ` · Last refresh: ${lastRefreshCount}` : ''}{lastRefreshedAt ? ` · ${new Date(lastRefreshedAt).toLocaleString()}` : ''}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button className="px-3 py-1 rounded bg-gray-100 hover:bg-gray-200 disabled:opacity-50" onClick={load} disabled={loading}>{loading ? 'Loading…' : 'Reload'}</button>
          <button className="px-3 py-1 rounded bg-blue-600 text-white disabled:opacity-50" onClick={refresh} disabled={loading}>Refresh From btcli</button>
        </div>
      </div>
      {error && <div className="text-sm text-red-600">{error}</div>}
      <div className="max-h-96 overflow-auto border rounded">
        <table className="min-w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-2 py-1">Netuid</th>
              <th className="text-left px-2 py-1">Name</th>
              <th className="text-left px-2 py-1">Price τ/α</th>
              <th className="text-left px-2 py-1">Emission τ</th>
              <th className="text-left px-2 py-1">Updated</th>
            </tr>
          </thead>
          <tbody>
            {rowCount > 0 ? rows.map((r, i) => (
              <tr key={i} className="odd:bg-white even:bg-gray-50">
                <td className="px-2 py-1">{r.netuid}</td>
                <td className="px-2 py-1">{r.name || `Subnet ${r.netuid}`}</td>
                <td className="px-2 py-1">{fmtNum(r.price_tau_per_alpha)}</td>
                <td className="px-2 py-1">{fmtNum(r.emission_tau)}</td>
                <td className="px-2 py-1 text-gray-500">{r.updated_at || '—'}</td>
              </tr>
            )) : (
              <tr><td className="px-2 py-2 text-gray-500" colSpan={5}>No registry rows.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
