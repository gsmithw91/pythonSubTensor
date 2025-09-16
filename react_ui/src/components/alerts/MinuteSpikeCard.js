import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';

export default function MinuteSpikeCard() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [svc, setSvc] = useState(null);

  const load = async () => {
    try {
      setLoading(true);
      setError('');
      const res = await orchestratorApi.getMinuteSpikeStatus();
      if (res && res.success) {
        setSvc(res.service || {});
      } else {
        setError(res?.error || 'Failed to load status');
      }
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setLoading(false);
    }
  };

  const runNow = async () => {
    try {
      setLoading(true);
      setError('');
      const res = await orchestratorApi.runMinuteSpikeNow();
      if (!res || res.success === false) throw new Error(res?.error || 'Run failed');
      await load();
    } catch (e) {
      setError(e.message || String(e));
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const last = svc?.stats?.last_cycle ? new Date(svc.stats.last_cycle).toLocaleTimeString() : '-';
  const hot = svc?.stats?.last_hot_count ?? 0;
  const hotList = (svc?.stats?.last_netuids || []).slice(0, 10);

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-lg font-semibold text-gray-900">Minute Spike</h3>
        <div className={`text-xs ${svc?.running ? 'text-green-600' : 'text-red-600'}`}>{svc?.running ? 'Running' : 'Stopped'}</div>
      </div>

      <div className="grid grid-cols-2 gap-2 text-sm">
        <div>
          <div className="text-gray-500">Interval</div>
          <div className="font-mono">{svc?.interval_seconds ?? '-'}s</div>
        </div>
        <div>
          <div className="text-gray-500">Resolution</div>
          <div className="font-mono">{svc?.resolution || '1m'}</div>
        </div>
        <div>
          <div className="text-gray-500">Hot Count</div>
          <div className="font-mono">{hot}</div>
        </div>
        <div>
          <div className="text-gray-500">Last Cycle</div>
          <div className="font-mono">{last}</div>
        </div>
      </div>

      {hotList.length > 0 && (
        <div className="mt-2 text-xs text-gray-700">
          <div className="text-gray-500">Hot Netuids</div>
          <div className="font-mono">{hotList.join(', ')}</div>
        </div>
      )}

      {error && <div className="mt-2 text-xs text-red-600">{error}</div>}

      <div className="mt-3 flex items-center gap-2">
        <button onClick={load} disabled={loading} className={`px-3 py-1 rounded text-white ${loading ? 'bg-gray-400' : 'bg-gray-600 hover:bg-gray-700'}`}>Refresh</button>
        <button onClick={runNow} disabled={loading} className={`px-3 py-1 rounded text-white ${loading ? 'bg-gray-400' : 'bg-amber-600 hover:bg-amber-700'}`}>Run Now</button>
      </div>
    </div>
  );
}

