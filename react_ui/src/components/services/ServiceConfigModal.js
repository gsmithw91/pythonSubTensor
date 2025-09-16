import React, { useEffect, useMemo, useState } from 'react';
import { X, Save, Play, RefreshCw } from 'lucide-react';
import orchestratorApi from '../../services/orchestratorApi';

export default function ServiceConfigModal({ service, onClose, onSaved }) {
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState('');
  const [config, setConfig] = useState(null);
  const [draft, setDraft] = useState('');
  const [restartAfterSave, setRestartAfterSave] = useState(false);
  const [storage, setStorage] = useState('db'); // db | env
  const [yamlMode, setYamlMode] = useState(false);
  const [yamlText, setYamlText] = useState('');

  const supports = useMemo(() => service?.supports || {}, [service]);

  const loadConfig = async () => {
    if (!supports.config_get) return;
    setLoading(true);
    setError('');
    try {
      const res = await orchestratorApi.request(`/api/services/${service.name}/config?storage=${encodeURIComponent(storage)}`);
      if (res?.success) {
        const cfg = res.config ?? {};
        setConfig(cfg);
        setDraft(JSON.stringify(cfg, null, 2));
      } else {
        setError(res?.error || 'Failed to load config');
      }
    } catch (e) {
      setError(e.message || 'Failed to load config');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (supports.config_get) loadConfig();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [service?.name, storage]);

  const saveConfig = async () => {
    if (!supports.config_update) return;
    setSaving(true);
    setError('');
    try {
      let body;
      if (yamlMode) {
        body = { yaml: yamlText };
      } else {
        try {
          body = JSON.parse(draft || '{}');
        } catch (e) {
          setError('Config is not valid JSON');
          setSaving(false);
          return;
        }
      }
      // include storage hint in body for backend
      if (typeof body === 'object' && body) {
        body.storage = storage;
      }
      const res = await orchestratorApi.request(`/api/services/${service.name}/config`, {
        method: 'POST',
        body: JSON.stringify(body)
      });
      if (res?.success) {
        // optional restart
        if (restartAfterSave) {
          try { await orchestratorApi.request(`/api/services/${service.name}/restart`, { method: 'POST' }); } catch (_) {}
        }
        if (onSaved) onSaved(service.name);
      } else {
        setError(res?.error || 'Failed to save config');
      }
    } catch (e) {
      setError(e.message || 'Failed to save config');
    } finally {
      setSaving(false);
    }
  };

  const testRunNow = async () => {
    setTesting(true);
    setError('');
    try {
      const res = await orchestratorApi.request(`/api/services/${service.name}/run-now`, { method: 'POST' });
      if (!res?.success) {
        setError(res?.error || 'Run-now not supported');
      }
    } catch (e) {
      setError(e.message || 'Run-now failed');
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/30" onClick={onClose} />
      <div className="relative bg-white w-full max-w-3xl rounded-lg shadow-lg border p-4 sm:p-6">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h3 className="text-lg font-semibold text-gray-900">Configure: {service?.name}</h3>
            <p className="text-xs text-gray-500">Category: {service?.category}</p>
          </div>
          <button onClick={onClose} className="p-2 rounded hover:bg-gray-100" title="Close">
            <X className="w-4 h-4 text-gray-600" />
          </button>
        </div>

        {/* Controls */}
        <div className="flex items-center gap-2 mb-3">
          {/* Storage selector */}
          <label className="text-xs text-gray-600">Storage:</label>
          <select value={storage} onChange={(e)=>setStorage(e.target.value)} className="text-sm border rounded px-2 py-1">
            <option value="db">Database</option>
            <option value="env">Environment</option>
          </select>
          {supports.config_get && (
            <button onClick={loadConfig} disabled={loading} className="inline-flex items-center gap-2 px-3 py-1.5 text-sm rounded border bg-white hover:bg-gray-50">
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} /> Reload
            </button>
          )}
          {supports.config_update && (
            <button onClick={saveConfig} disabled={saving} className="inline-flex items-center gap-2 px-3 py-1.5 text-sm rounded bg-indigo-600 text-white hover:bg-indigo-700">
              <Save className="w-4 h-4" /> Save
            </button>
          )}
          <button onClick={testRunNow} disabled={testing} className="ml-auto inline-flex items-center gap-2 px-3 py-1.5 text-sm rounded bg-teal-600 text-white hover:bg-teal-700">
            <Play className="w-4 h-4" /> Test Run Now
          </button>
        </div>

        {/* Advanced toggles */}
        <div className="flex items-center gap-4 mb-3">
          <label className="inline-flex items-center gap-2 text-sm">
            <input type="checkbox" checked={restartAfterSave} onChange={(e)=>setRestartAfterSave(e.target.checked)} />
            Restart after save
          </label>
          <label className="inline-flex items-center gap-2 text-sm">
            <input type="checkbox" checked={yamlMode} onChange={(e)=>setYamlMode(e.target.checked)} />
            YAML import mode
          </label>
          <button
            onClick={async ()=>{
              try {
                // Fetch YAML and trigger download
                const qs = `?storage=${encodeURIComponent(storage)}&format=yaml`;
                const url = `${orchestratorApi.baseUrl}/api/services/${service.name}/config${qs}`;
                const resp = await fetch(url);
                const text = await resp.text();
                const blob = new Blob([text], { type: 'text/yaml' });
                const a = document.createElement('a');
                a.href = URL.createObjectURL(blob);
                a.download = `${service.name}_config.yaml`;
                a.click();
                URL.revokeObjectURL(a.href);
              } catch (e) {
                setError(e.message || 'YAML export failed');
              }
            }}
            className="inline-flex items-center gap-2 px-3 py-1.5 text-sm rounded border bg-white hover:bg-gray-50"
          >
            Export YAML
          </button>
        </div>

        {error && (
          <div className="text-sm text-red-600 mb-2">{error}</div>
        )}

        {/* Editor */}
        <div className="grid grid-cols-1 gap-3">
          {yamlMode ? (
            <textarea
              className="w-full border rounded p-2 font-mono text-xs h-72"
              value={yamlText}
              onChange={(e) => setYamlText(e.target.value)}
              placeholder="# Paste YAML here to import and Save"
            />
          ) : supports.config_get ? (
            <textarea
              className="w-full border rounded p-2 font-mono text-xs h-72"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder={`{\n  "KEY": "VALUE"\n}`}
            />
          ) : (
            <div className="text-sm text-gray-600">This service does not expose a readable configuration.</div>
          )}
        </div>
      </div>
    </div>
  );
}
