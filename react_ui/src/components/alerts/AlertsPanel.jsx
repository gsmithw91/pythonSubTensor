import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';

const severities = ['all', 'info', 'warning', 'error', 'critical'];

export default function AlertsPanel() {
  const logger = useComponentLogger('AlertsPanel');
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [severity, setSeverity] = useState('all');
  const [source, setSource] = useState('');

  const load = async () => {
    setLoading(true);
    const t0 = performance.now();
    logger.apiCall('/api/alerts/recent', 'GET', { limit: 20, source, severity });
    try {
      const res = await orchestratorApi.getRecentAlerts({ limit: 20, source: source || undefined, severity: severity !== 'all' ? severity : undefined });
      const dt = Math.round(performance.now() - t0);
      logger.apiResponse('/api/alerts/recent', !!(res && res.success), res || {}, dt);
      if (res && res.success) setItems(res.rows || []);
    } catch (e) {
      logger.error('Failed to load alerts', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const handler = () => load();
    window.addEventListener('alerts:refresh', handler);
    return () => window.removeEventListener('alerts:refresh', handler);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const badge = items.length;

  return (
    <div id="alerts-panel" className="bg-white rounded-lg shadow-lg p-4" data-testid="panel-alerts">
      <div className="flex items-center justify-between mb-2">
        <h4 className="font-semibold text-gray-900 flex items-center">
          Alerts
          <span className="ml-2 inline-flex items-center justify-center text-xs font-medium px-2 py-0.5 rounded-full bg-blue-100 text-blue-800">{badge}</span>
        </h4>
        <div className="flex items-center space-x-2">
          <select value={severity} onChange={e => { setSeverity(e.target.value); logger.userInteraction('change_filter', 'severity', { value: e.target.value }); }} className="text-xs border rounded px-1 py-0.5">
            {severities.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
          <input value={source} onChange={e => { setSource(e.target.value); }} onBlur={()=>logger.userInteraction('change_filter','source',{ value: source })} placeholder="source" className="text-xs border rounded px-1 py-0.5 w-24" />
          <button onClick={() => { logger.userInteraction('click','refresh'); load(); }} className="text-xs px-2 py-1 rounded bg-gray-100 hover:bg-gray-200" disabled={loading} data-testid="alerts-refresh">{loading ? '...' : 'Refresh'}</button>
        </div>
      </div>
      <div className="space-y-2 max-h-64 overflow-auto">
        {items && items.length > 0 ? (
          items.map((a, idx) => (
            <div key={idx} className="text-xs p-2 rounded border border-gray-200 bg-gray-50" data-testid="alerts-row">
              <div className="flex justify-between">
                <span className="font-medium text-gray-800">[{a.severity}] {a.source}</span>
                <span className="text-gray-400">{a.ts?.replace('T', ' ').split('.')[0]}</span>
              </div>
              <div className="text-gray-700 mt-1">{a.message}</div>
            </div>
          ))
        ) : (
          <p className="text-xs text-gray-500">No recent alerts.</p>
        )}
      </div>
    </div>
  );
}
