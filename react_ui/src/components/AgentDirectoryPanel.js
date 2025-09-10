import React, { useEffect, useState } from 'react';

export default function AgentDirectoryPanel() {
  const [agents, setAgents] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await fetch('/api/agents');
      const data = await res.json();
      if (data && data.success) setAgents(data.agents || {});
      else setError(data.error || 'Failed to load agents');
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const keys = Object.keys(agents || {}).sort();
  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">Agent Directory</h3>
        <button className="px-3 py-1 rounded bg-gray-100 hover:bg-gray-200" onClick={load} disabled={loading}>{loading ? 'Loading…' : 'Reload'}</button>
      </div>
      {error && <div className="text-sm text-red-600">{error}</div>}
      {!error && (
        <div className="divide-y">
          {keys.length === 0 ? (
            <div className="text-sm text-gray-500">No agents registered.</div>
          ) : keys.map((name) => {
            const a = agents[name] || {};
            const caps = (a.capabilities || []).join(', ');
            return (
              <div key={name} className="py-2">
                <div className="font-medium text-gray-800">{name}</div>
                <div className="text-sm text-gray-600">{a.description || ''}</div>
                <div className="text-xs text-gray-500 mt-1">Capabilities: {caps || '—'}</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

