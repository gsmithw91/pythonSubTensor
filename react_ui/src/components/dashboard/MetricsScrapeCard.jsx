import React, { useEffect, useState, useCallback } from 'react';
import servicesApi from '../../services/servicesApi';

export default function MetricsScrapeCard() {
  const [body, setBody] = useState('');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await servicesApi.getPrometheusMetrics();
      if (res && res.success) {
        setBody(res.body || '');
      } else {
        setError(res?.error || 'Failed to load metrics');
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const id = setInterval(() => { void load(); }, 30000);
    return () => clearInterval(id);
  }, [load]);

  return (
    <div className="bg-white rounded-lg shadow">
      <div className="px-6 py-4 border-b border-gray-200 flex items-center justify-between">
        <h3 className="text-lg font-medium text-gray-900">Prometheus Metrics (raw)</h3>
        <button onClick={load} disabled={loading} className="px-3 py-1 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50">
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>
      <div className="p-4">
        {error ? (
          <div className="text-red-600 text-sm">{error}</div>
        ) : (
          <pre className="text-xs bg-gray-50 border border-gray-200 rounded p-3 overflow-auto" style={{ maxHeight: 240 }}>
{body || '# No metrics available'}
          </pre>
        )}
      </div>
    </div>
  );
}

