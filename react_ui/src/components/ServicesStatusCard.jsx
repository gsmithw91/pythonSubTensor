import React from 'react';

// status shape expected:
// {
//   summary: { healthy: number, degraded: number, down: number, total: number },
//   heartbeats: { [serviceName]: { last_beat_ts: string|number, age_sec: number, status: 'ok'|'stale'|'down' } },
//   runtime: { started_at?: string, uptime_sec?: number }
// }
const ServicesStatusCard = ({ status = {}, onRefresh }) => {
  const summary = status.summary || {};
  const heartbeats = status.heartbeats || {};
  const runtime = status.runtime || {};

  const items = Object.entries(heartbeats);

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-lg font-semibold text-gray-900">Services Liveness</h3>
        <button onClick={onRefresh} className="text-sm px-2 py-1 rounded bg-gray-100 hover:bg-gray-200">Refresh</button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
        <div className="p-3 rounded border bg-gray-50">
          <div className="text-xs text-gray-500">Total</div>
          <div className="text-xl font-semibold">{summary.total ?? '-'}</div>
        </div>
        <div className="p-3 rounded border bg-green-50">
          <div className="text-xs text-gray-500">Healthy</div>
          <div className="text-xl font-semibold text-green-700">{summary.healthy ?? '-'}</div>
        </div>
        <div className="p-3 rounded border bg-yellow-50">
          <div className="text-xs text-gray-500">Degraded</div>
          <div className="text-xl font-semibold text-yellow-700">{summary.degraded ?? '-'}</div>
        </div>
        <div className="p-3 rounded border bg-red-50">
          <div className="text-xs text-gray-500">Down</div>
          <div className="text-xl font-semibold text-red-700">{summary.down ?? '-'}</div>
        </div>
      </div>

      {runtime.started_at && (
        <div className="text-xs text-gray-600 mb-3">Started: {runtime.started_at} • Uptime: {runtime.uptime_sec ?? '-'}s</div>
      )}

      {items.length === 0 ? (
        <div className="text-sm text-gray-500">No heartbeat data available.</div>
      ) : (
        <div className="max-h-64 overflow-auto border rounded">
          <table className="w-full text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="text-left p-2">Service</th>
                <th className="text-left p-2">Status</th>
                <th className="text-left p-2">Last Beat</th>
                <th className="text-left p-2">Age (s)</th>
              </tr>
            </thead>
            <tbody>
              {items.map(([name, hb]) => (
                <tr key={name} className="border-t">
                  <td className="p-2 font-mono">{name}</td>
                  <td className="p-2">
                    <span className={`px-2 py-0.5 rounded text-xs ${hb.status === 'ok' ? 'bg-green-100 text-green-700' : hb.status === 'stale' ? 'bg-yellow-100 text-yellow-700' : 'bg-red-100 text-red-700'}`}>
                      {hb.status || 'unknown'}
                    </span>
                  </td>
                  <td className="p-2">{hb.last_beat_ts || '-'}</td>
                  <td className="p-2">{hb.age_sec ?? '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export default ServicesStatusCard;
