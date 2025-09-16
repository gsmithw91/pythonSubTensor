import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';

export default function PriceSnapshotPanel() {
  const logger = useComponentLogger('PriceSnapshotPanel');
  const [snap, setSnap] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      logger.apiCall('/api/metrics/price-snapshot', 'GET');
      const res = await orchestratorApi.getPriceSnapshot();
      if (res && res.success) {
        setSnap(res.snapshot || res);
        logger.apiResponse('/api/metrics/price-snapshot', true, res, 0);
      } else {
        setError(res.error || 'Failed to load snapshot');
        logger.apiResponse('/api/metrics/price-snapshot', false, res, 0);
      }
    } catch (e) {
      setError(String(e));
      logger.error('Failed to load price snapshot', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const rows = snap?.rows || 0;
  const conf = snap?.confidence;
  const sample = snap?.sample || [];
  const src = snap?.source;
  const ts = snap?.timestamp;

  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-3" data-testid="panel-price-snapshot">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900" data-testid="title-price">Price Snapshot</h3>
        <button className="px-3 py-1 rounded bg-gray-100 hover:bg-gray-200" onClick={() => { logger.userInteraction('click','reload'); load(); }} disabled={loading} data-testid="price-reload">{loading ? 'Loading…' : 'Reload'}</button>
      </div>
      {loading && (
        <div className="animate-pulse space-y-2">
          <div className="h-4 bg-gray-200 rounded" />
          <div className="h-4 bg-gray-200 rounded w-1/2" />
        </div>
      )}
      {error && <div className="text-sm text-red-600">{error}</div>}
      {!error && (
        <div className="text-sm text-gray-700">
          <div>Updated: {ts}</div>
          <div>Rows: {rows} • Confidence: {typeof conf === 'number' ? conf.toFixed(2) : conf}</div>
          <div className="mt-2">
            <div className="font-medium text-gray-800">Sample</div>
            {sample.length === 0 ? (
              <div className="text-gray-500">No sample available.</div>
            ) : (
              <ul className="list-disc list-inside">
                {sample.slice(0, 5).map((r, i) => (
                  <li key={i}>netuid {r.netuid}: {r.price_tao_per_alpha}</li>
                ))}
              </ul>
            )}
          </div>
          <div className="text-xs text-gray-500 mt-1">Source: {src}</div>
        </div>
      )}
    </div>
  );
}
