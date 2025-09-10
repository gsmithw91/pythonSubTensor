import React, { useEffect, useState } from 'react';

export default function AlertRulesPanel() {
  const [rules, setRules] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [activeOnly, setActiveOnly] = useState(true);

  // Create form
  const [preset, setPreset] = useState('price_change');
  const [name, setName] = useState('');
  const [channels, setChannels] = useState('discord');
  const [thresholdPercent, setThresholdPercent] = useState(5);
  const [timeframeMinutes, setTimeframeMinutes] = useState(60);
  const [direction, setDirection] = useState('both');
  const [multiplierThreshold, setMultiplierThreshold] = useState(2.0);
  const [baselineHours, setBaselineHours] = useState(24);
  const [cooldownMinutes, setCooldownMinutes] = useState(60);

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await fetch(`/api/alerts/rules?active_only=${activeOnly ? '1' : '0'}`);
      const data = await res.json();
      if (data && data.success !== false) {
        setRules(data.rules || data.rows || []);
      } else {
        setError(data.error || 'Failed to load rules');
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [activeOnly]);

  const createRule = async () => {
    try {
      const payload = { preset };
      if (preset === 'price_change') {
        Object.assign(payload, {
          name: name || `Price change ${thresholdPercent}%/${timeframeMinutes}m`,
          threshold_percent: Number(thresholdPercent),
          timeframe_minutes: Number(timeframeMinutes),
          direction,
          notification_channels: channels.split(',').map(s => s.trim()).filter(Boolean),
          cooldown_minutes: Number(cooldownMinutes)
        });
      } else {
        Object.assign(payload, {
          name: name || `Volume x${multiplierThreshold} base ${baselineHours}h`,
          multiplier_threshold: Number(multiplierThreshold),
          baseline_hours: Number(baselineHours),
          notification_channels: channels.split(',').map(s => s.trim()).filter(Boolean),
          cooldown_minutes: Number(cooldownMinutes)
        });
      }
      const res = await fetch('/api/alerts/rules', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
      const data = await res.json();
      if (data && data.success) {
        setName('');
        await load();
      } else {
        setError(data.error || 'Failed to create rule');
      }
    } catch (e) {
      setError(String(e));
    }
  };

  const toggleActive = async (ruleId, isActive) => {
    try {
      const res = await fetch(`/api/alerts/rules/${encodeURIComponent(ruleId)}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ is_active: !isActive }) });
      const data = await res.json();
      if (data && data.success) await load();
    } catch (_) {}
  };

  const deleteRule = async (ruleId) => {
    try {
      const res = await fetch(`/api/alerts/rules/${encodeURIComponent(ruleId)}`, { method: 'DELETE' });
      const data = await res.json();
      if (data && data.success) await load();
    } catch (_) {}
  };

  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">Alert Rules</h3>
        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-700 flex items-center gap-1">
            <input type="checkbox" checked={activeOnly} onChange={e => setActiveOnly(e.target.checked)} /> Active only
          </label>
          <button onClick={load} disabled={loading} className="px-3 py-1 rounded bg-gray-100 hover:bg-gray-200">{loading ? 'Loading…' : 'Reload'}</button>
        </div>
      </div>

      {error && <div className="text-sm text-red-600">{error}</div>}

      {/* Create form */}
      <div className="border rounded p-3">
        <div className="flex items-center gap-2 mb-2">
          <select value={preset} onChange={e => setPreset(e.target.value)} className="border rounded px-2 py-1">
            <option value="price_change">Price Change</option>
            <option value="volume_spike">Volume Spike</option>
          </select>
          <input value={name} onChange={e => setName(e.target.value)} placeholder="Rule name (optional)" className="border rounded px-2 py-1 flex-1" />
          <input value={channels} onChange={e => setChannels(e.target.value)} placeholder="channels (comma)" className="border rounded px-2 py-1 w-48" />
          <input value={cooldownMinutes} onChange={e => setCooldownMinutes(e.target.value)} placeholder="cooldown (min)" className="border rounded px-2 py-1 w-36" />
          <button onClick={createRule} className="px-3 py-1 rounded bg-blue-600 text-white">Create</button>
        </div>
        {preset === 'price_change' ? (
          <div className="flex items-center gap-2">
            <input value={thresholdPercent} onChange={e => setThresholdPercent(e.target.value)} placeholder="threshold %" className="border rounded px-2 py-1 w-36" />
            <input value={timeframeMinutes} onChange={e => setTimeframeMinutes(e.target.value)} placeholder="timeframe (min)" className="border rounded px-2 py-1 w-40" />
            <select value={direction} onChange={e => setDirection(e.target.value)} className="border rounded px-2 py-1 w-36">
              <option>both</option>
              <option>up</option>
              <option>down</option>
            </select>
          </div>
        ) : (
          <div className="flex items-center gap-2">
            <input value={multiplierThreshold} onChange={e => setMultiplierThreshold(e.target.value)} placeholder="multiplier" className="border rounded px-2 py-1 w-36" />
            <input value={baselineHours} onChange={e => setBaselineHours(e.target.value)} placeholder="baseline (h)" className="border rounded px-2 py-1 w-40" />
          </div>
        )}
      </div>

      {/* Rules table */}
      <div className="max-h-96 overflow-auto border rounded">
        <table className="min-w-full text-sm">
          <thead className="bg-gray-50">
            <tr>
              <th className="text-left px-2 py-1">Name</th>
              <th className="text-left px-2 py-1">Type</th>
              <th className="text-left px-2 py-1">Conditions</th>
              <th className="text-left px-2 py-1">Channels</th>
              <th className="text-left px-2 py-1">Cooldown</th>
              <th className="text-left px-2 py-1">Active</th>
              <th className="text-left px-2 py-1">Actions</th>
            </tr>
          </thead>
          <tbody>
            {rules && rules.length > 0 ? rules.map((r) => {
              let ch = [];
              try { ch = Array.isArray(r.notification_channels) ? r.notification_channels : JSON.parse(r.notification_channels || '[]'); } catch(_) {}
              return (
                <tr key={r.id} className="odd:bg-white even:bg-gray-50">
                  <td className="px-2 py-1">{r.name}</td>
                  <td className="px-2 py-1">{r.rule_type}</td>
                  <td className="px-2 py-1"><code className="text-xs">{typeof r.conditions === 'string' ? r.conditions : JSON.stringify(r.conditions)}</code></td>
                  <td className="px-2 py-1">{Array.isArray(ch) ? ch.join(', ') : String(ch)}</td>
                  <td className="px-2 py-1">{r.cooldown_minutes}m</td>
                  <td className="px-2 py-1">{r.is_active ? 'Yes' : 'No'}</td>
                  <td className="px-2 py-1 flex items-center gap-2">
                    <button onClick={() => toggleActive(r.id, r.is_active)} className="px-2 py-0.5 text-xs rounded bg-gray-100 hover:bg-gray-200">{r.is_active ? 'Disable' : 'Enable'}</button>
                    <button onClick={() => deleteRule(r.id)} className="px-2 py-0.5 text-xs rounded bg-red-600 text-white">Delete</button>
                  </td>
                </tr>
              );
            }) : (
              <tr><td className="px-2 py-2 text-gray-500" colSpan={7}>No rules.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

