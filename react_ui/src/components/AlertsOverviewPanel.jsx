import React, { useEffect, useState } from 'react';

const severities = ['info', 'warning', 'error'];

const AlertsOverviewPanel = ({ orchestratorApi }) => {
  const [severity, setSeverity] = useState('');
  const [source, setSource] = useState('');
  const [limit, setLimit] = useState(50);
  const [loading, setLoading] = useState(false);
  const [rows, setRows] = useState([]);

  const fetchAlerts = async () => {
    setLoading(true);
    try {
      const res = await orchestratorApi.getRecentAlerts({ limit, source: source || undefined, severity: severity || undefined });
      if (res && res.success) {
        setRows(res.rows || []);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchAlerts(); }, []);

  const exportCsv = () => {
    const url = orchestratorApi.getAlertsExportUrl({ hours: 24, source: source || undefined, severity: severity || undefined });
    window.open(url, '_blank');
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded shadow p-4">
        <h3 className="text-lg font-semibold text-gray-900">Alerts Overview</h3>
        <div className="mt-3 grid grid-cols-1 md:grid-cols-4 gap-3">
          <div>
            <label className="text-xs text-gray-600">Severity</label>
            <select className="w-full border rounded px-2 py-1" value={severity} onChange={e=>setSeverity(e.target.value)}>
              <option value="">All</option>
              {severities.map(s => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div className="md:col-span-2">
            <label className="text-xs text-gray-600">Source (optional)</label>
            <input className="w-full border rounded px-2 py-1" value={source} onChange={e=>setSource(e.target.value)} placeholder="e.g., price, all_subnets, anomaly_detector" />
          </div>
          <div>
            <label className="text-xs text-gray-600">Limit</label>
            <input className="w-full border rounded px-2 py-1" value={limit} onChange={e=>setLimit(e.target.value)} />
          </div>
        </div>
        <div className="mt-3 flex gap-2">
          <button onClick={fetchAlerts} disabled={loading} className={`px-3 py-1 rounded text-white ${loading ? 'bg-gray-400' : 'bg-blue-600 hover:bg-blue-700'}`}>Refresh</button>
          <button onClick={exportCsv} className="px-3 py-1 rounded text-white bg-emerald-600 hover:bg-emerald-700">Export CSV</button>
        </div>
      </div>

      <div className="bg-white rounded shadow">
        <div className="overflow-auto">
          <table className="min-w-full text-sm">
            <thead className="bg-gray-50 text-gray-600">
              <tr>
                <th className="px-3 py-2 text-left">Time</th>
                <th className="px-3 py-2 text-left">Severity</th>
                <th className="px-3 py-2 text-left">Source</th>
                <th className="px-3 py-2 text-left">Message</th>
              </tr>
            </thead>
            <tbody>
              {rows && rows.length > 0 ? rows.map((r, idx) => (
                <tr key={idx} className={idx % 2 ? 'bg-white' : 'bg-gray-50'}>
                  <td className="px-3 py-2 text-gray-700">{r.event_time || r.ts || ''}</td>
                  <td className="px-3 py-2">
                    <span className={`px-2 py-0.5 rounded-full text-xs ${String(r.severity).toLowerCase()==='error'?'bg-red-100 text-red-800':String(r.severity).toLowerCase()==='warning'?'bg-amber-100 text-amber-800':'bg-blue-100 text-blue-800'}`}>{r.severity}</span>
                  </td>
                  <td className="px-3 py-2 text-gray-700">{r.source}</td>
                  <td className="px-3 py-2 text-gray-800">{r.message}</td>
                </tr>
              )) : (
                <tr>
                  <td colSpan={4} className="px-3 py-4 text-center text-gray-500">No alerts found</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default AlertsOverviewPanel;

