import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';

export default function ValidatorInsightsPanel() {
  const [netuid, setNetuid] = useState('83');
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);

  const refresh = async () => {
    setLoading(true);
    try {
      const res = await orchestratorApi.getValidatorsRecent({ netuid: netuid ? Number(netuid) : null });
      if (res && res.success) setRows(res.rows || []);
    } catch (_) {}
    setLoading(false);
  };

  const snapshot = async () => {
    setLoading(true);
    try {
      await orchestratorApi.createValidatorsSnapshot({ netuid: netuid ? Number(netuid) : null });
      await refresh();
    } catch (_) {}
    setLoading(false);
  };

  useEffect(() => { refresh(); }, []);

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <h4 className="font-semibold text-gray-900">Validator Insights</h4>
        <div className="flex items-center space-x-2">
          <input value={netuid} onChange={e => setNetuid(e.target.value)} className="text-xs border rounded px-1 py-0.5 w-16" placeholder="netuid" />
          <button onClick={refresh} className="text-xs px-2 py-1 rounded bg-gray-100 hover:bg-gray-200" disabled={loading}>{loading ? '...' : 'Refresh'}</button>
          <button onClick={snapshot} className="text-xs px-2 py-1 rounded bg-indigo-600 text-white hover:bg-indigo-700" disabled={loading}>Snapshot</button>
        </div>
      </div>
      <div className="space-y-2 max-h-64 overflow-auto">
        {rows && rows.length > 0 ? rows.slice(0, 12).map((r, i) => (
          <div key={i} className="text-xs p-2 rounded border border-gray-200 bg-gray-50">
            <div className="flex justify-between">
              <span className="font-medium text-gray-800">netuid {r.netuid} • uid {r.uid}</span>
              <span className="text-gray-500">{r.ts?.replace('T',' ').split('.')[0]}</span>
            </div>
            <div className="text-gray-700 mt-1">tao {r.tao} • alpha {r.alpha} • div {r.dividends} • inc {r.incentive}</div>
            {r.hotkey && <div className="text-gray-500 truncate">{r.hotkey}</div>}
          </div>
        )) : (
          <p className="text-xs text-gray-500">No validator snapshots yet.</p>
        )}
      </div>
    </div>
  );
}

