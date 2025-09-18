import React, { useEffect, useState } from 'react';
import orchestratorApi from '../services/orchestratorApi';

export default function AlertsSettingsCard() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [cfg, setCfg] = useState({ entry_5m_ret_pct: 3.0, entry_1m_ret_pct: 10.0 });
  const [savedAt, setSavedAt] = useState('');
  // Router config
  const [routerCfg, setRouterCfg] = useState({ cooldown_seconds: 300, per_source_cooldown: {}, quota_limits: {}, channels: {} });
  const [routerErr, setRouterErr] = useState('');

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        setLoading(true);
        const res = await orchestratorApi.getAlertsConfig();
        if (mounted && res && res.success && res.config) {
          setCfg(prev => ({ ...prev, ...res.config }));
        }
        const r = await orchestratorApi.getAlertsRouterConfig();
        if (mounted && r && r.success && r.config) {
          setRouterCfg(r.config);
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

  const saveRouter = async () => {
    try {
      setRouterErr('');
      const payload = {
        cooldown_seconds: Number(routerCfg.cooldown_seconds) || 0,
      };
      // Attempt to parse JSON inputs if strings
      if (typeof routerCfg.per_source_cooldown === 'string') {
        try { payload.per_source_cooldown = JSON.parse(routerCfg.per_source_cooldown); } catch (_) {}
      } else {
        payload.per_source_cooldown = routerCfg.per_source_cooldown;
      }
      if (typeof routerCfg.quota_limits === 'string') {
        try { payload.quota_limits = JSON.parse(routerCfg.quota_limits); } catch (_) {}
      } else {
        payload.quota_limits = routerCfg.quota_limits;
      }
      const r = await orchestratorApi.updateAlertsRouterConfig(payload);
      if (!r || r.success === false) throw new Error(r?.error || 'Router save failed');
      setRouterCfg(r.config);
    } catch (e) {
      setRouterErr(e.message || String(e));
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

      {/* Alerts Router Config */}
      <div className="mt-6 border-t pt-3">
        <div className="flex items-center justify-between mb-2">
          <h4 className="text-md font-semibold text-gray-900">Alerts Router</h4>
          <div className="text-xs text-gray-500">Channels: {Object.entries(routerCfg.channels || {}).map(([k,v]) => `${k}:${v ? 'on' : 'off'}`).join(' • ')}</div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="text-xs text-gray-600">Default cooldown (seconds)</label>
            <input type="number" className="w-full border rounded px-2 py-1" value={routerCfg.cooldown_seconds} onChange={(e)=>setRouterCfg({...routerCfg, cooldown_seconds: Number(e.target.value)})} />
          </div>
          <div>
            <label className="text-xs text-gray-600">Per-source cooldown (JSON)</label>
            <input className="w-full border rounded px-2 py-1" placeholder='{"anomaly_detector": 120, "price_alert": 300}' value={typeof routerCfg.per_source_cooldown === 'string' ? routerCfg.per_source_cooldown : JSON.stringify(routerCfg.per_source_cooldown || {})} onChange={(e)=>setRouterCfg({...routerCfg, per_source_cooldown: e.target.value})} />
          </div>
          <div className="col-span-2">
            <label className="text-xs text-gray-600">Quota limits (JSON)</label>
            <input className="w-full border rounded px-2 py-1" placeholder='{"anomaly_detector": {"period_s": 3600, "max_count": 20}}' value={typeof routerCfg.quota_limits === 'string' ? routerCfg.quota_limits : JSON.stringify(routerCfg.quota_limits || {})} onChange={(e)=>setRouterCfg({...routerCfg, quota_limits: e.target.value})} />
          </div>
        </div>

        <div className="mt-3 flex items-center gap-2">
          <button onClick={saveRouter} className="px-3 py-1 rounded bg-blue-600 text-white">Save Router</button>
          {routerErr && <span className="text-xs text-red-600">{routerErr}</span>}
        </div>
      </div>
    </div>
  );
}
