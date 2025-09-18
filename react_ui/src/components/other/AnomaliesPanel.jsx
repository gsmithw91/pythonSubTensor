import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';

export default function AnomaliesPanel() {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(false);

  const refresh = async () => {
    setLoading(true);
    try {
      const res = await orchestratorApi.getRecentAnomalies({ limit: 20 });
      if (res && res.success) setRows(res.rows || []);
    } catch (_) {}
    setLoading(false);
  };

  const runNow = async () => {
    setLoading(true);
    try {
      await orchestratorApi.runAnomalyNow();
      await refresh();
    } catch (_) {}
    setLoading(false);
  };

  useEffect(() => { refresh(); }, []);

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <h4 className="font-semibold text-gray-900">Anomalies</h4>
        <div className="flex items-center space-x-2">
          <button onClick={refresh} className="text-xs px-2 py-1 rounded bg-gray-100 hover:bg-gray-200" disabled={loading}>{loading ? '...' : 'Refresh'}</button>
          <button onClick={runNow} className="text-xs px-2 py-1 rounded bg-red-600 text-white hover:bg-red-700" disabled={loading}>Run Now</button>
        </div>
      </div>
      <div className="space-y-2 max-h-64 overflow-auto">
        {rows && rows.length > 0 ? rows.map((r, i) => {
          let details = {}; try { details = JSON.parse(r.details_json || '{}'); } catch (_) {}
          return (
            <div key={i} className="text-xs p-2 rounded border border-gray-200 bg-gray-50">
              <div className="flex justify-between">
                <span className="font-medium text-gray-800">netuid {r.netuid} • {r.type}</span>
                <span className="text-gray-500">{r.ts?.replace('T',' ').split('.')[0]}</span>
              </div>
              <div className="text-gray-700 mt-1">z={Number(r.score).toFixed ? Number(r.score).toFixed(2) : r.score} • window {r.window}</div>
              {details && details.return_pct != null && (
                <div className="text-gray-500 mt-0.5">return {Number(details.return_pct).toFixed ? Number(details.return_pct).toFixed(2) : details.return_pct}%</div>
              )}
            </div>
          );
        }) : (
          <p className="text-xs text-gray-500">No recent anomalies.</p>
        )}
      </div>
    </div>
  );
}

