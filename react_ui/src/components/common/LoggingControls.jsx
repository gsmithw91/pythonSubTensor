import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';

const PRESETS = [
  { id: 'quiet', label: 'Quiet' },
  { id: 'normal', label: 'Normal' },
  { id: 'debug', label: 'Debug' },
];

export default function LoggingControls() {
  const [current, setCurrent] = useState({ root_level: 'INFO', format: 'console', module_levels: {} });
  const [loading, setLoading] = useState(false);
  const [includeDiscordDebug, setIncludeDiscordDebug] = useState(false);
  const [message, setMessage] = useState('');

  const load = async () => {
    try {
      const res = await orchestratorApi.getLoggingConfig();
      if (res?.success) setCurrent(res);
    } catch (_) {}
  };

  useEffect(() => { load(); }, []);

  const applyPreset = async (preset) => {
    setLoading(true);
    setMessage('');
    try {
      const res = await orchestratorApi.applyLoggingPreset({ preset, include_discord_debug: includeDiscordDebug });
      if (res?.success) {
        setCurrent(res);
        setMessage(`Applied preset: ${preset}`);
      } else {
        setMessage(res?.error || 'Failed to apply preset');
      }
    } catch (e) {
      setMessage(String(e?.message || e));
    } finally {
      setLoading(false);
    }
  };

  const setRootLevel = async (level) => {
    setLoading(true);
    setMessage('');
    try {
      const res = await orchestratorApi.setLoggingLevel(level);
      if (res?.success) {
        setCurrent(res);
        setMessage(`Root level set to ${level}`);
      } else {
        setMessage(res?.error || 'Failed to set level');
      }
    } catch (e) {
      setMessage(String(e?.message || e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-3 mb-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-gray-900">Logging Controls</h3>
          <div className="text-xs text-gray-600">Root: {current.root_level} • Format: {current.format}</div>
        </div>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-1 text-xs text-gray-600">
            <input type="checkbox" className="accent-indigo-600" checked={includeDiscordDebug} onChange={e=>setIncludeDiscordDebug(e.target.checked)} />
            Include Discord debug (Debug preset)
          </label>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        {PRESETS.map(p => (
          <button key={p.id} disabled={loading}
            onClick={() => applyPreset(p.id)}
            className={`px-3 py-1.5 text-xs rounded border ${p.id==='quiet' ? 'border-amber-600 text-amber-700 hover:bg-amber-50' : p.id==='debug' ? 'border-rose-600 text-rose-700 hover:bg-rose-50' : 'border-slate-300 text-slate-700 hover:bg-slate-50'}`}
          >{p.label}</button>
        ))}
        <div className="ml-auto flex items-center gap-2 text-xs">
          <span className="text-gray-500">Root Level:</span>
          {['ERROR','WARNING','INFO','DEBUG'].map(l => (
            <button key={l} disabled={loading}
              onClick={() => setRootLevel(l)}
              className={`px-2 py-1 rounded border ${current.root_level===l ? 'bg-indigo-600 text-white border-indigo-600' : 'border-slate-300 text-slate-700 hover:bg-slate-50'}`}
            >{l}</button>
          ))}
        </div>
      </div>

      {message && (
        <div className="mt-2 text-xs text-gray-600">{message}</div>
      )}
    </div>
  );
}

