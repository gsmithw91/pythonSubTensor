import React, { useEffect, useState } from 'react';
import orchestratorApi from '../services/orchestratorApi';

export default function AlertsSettingsCard() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [cfg, setCfg] = useState({ entry_5m_ret_pct: 3.0, entry_1m_ret_pct: 10.0 });
  const [savedAt, setSavedAt] = useState('');

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        setLoading(true);
        const res = await orchestratorApi.getAlertsConfig();
        if (mounted && res && res.success && res.config) {
          setCfg(prev => ({ ...prev, ...res.config }));
        }
      } catch (e) {
        setError(e.message || String(e));
      } finally {
        setLoading(false);
      }
    })();
    return () => { mounted = false; };
  }, []);

  const save = async () => {
    try {
      setLoading(true);
      setError('');
      const res = await orchestratorApi.updateAlertsConfig(cfg);
      if (!res || res.success === false) throw new Error(res?.error || 'Save failed');
      setSavedAt(new Date().toLocaleTimeString());
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-lg font-semibold text-gray-900">Alert Settings</h3>
        {savedAt && <div className="text-xs text-gray-500">Saved {savedAt}</div>}
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="text-xs text-gray-600">Promote to 5m at ≥ %</label>
          <input
            type="number"
            step="0.1"
            className="w-full border rounded px-2 py-1"
            value={cfg.entry_5m_ret_pct}
            onChange={(e)=>setCfg({...cfg, entry_5m_ret_pct: parseFloat(e.target.value)})}
          />
        </div>
        <div>
          <label className="text-xs text-gray-600">Promote to 1m at ≥ %</label>
          <input
            type="number"
            step="0.1"
            className="w-full border rounded px-2 py-1"
            value={cfg.entry_1m_ret_pct}
            onChange={(e)=>setCfg({...cfg, entry_1m_ret_pct: parseFloat(e.target.value)})}
          />
        </div>
      </div>

      <div className="mt-3 flex items-center gap-2">
        <button onClick={save} disabled={loading} className={`px-3 py-1 rounded text-white ${loading ? 'bg-gray-400' : 'bg-indigo-600 hover:bg-indigo-700'}`}>Save</button>
        {error && <span className="text-xs text-red-600">{error}</span>}
      </div>
    </div>
  );
}

