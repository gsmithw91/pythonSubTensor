import React, { useMemo } from 'react';

function Chip({ label, state }) {
  const color = state === 'ok' ? 'bg-green-100 text-green-700' : state === 'late' ? 'bg-amber-100 text-amber-700' : 'bg-red-100 text-red-700';
  const dot = state === 'ok' ? 'bg-green-500' : state === 'late' ? 'bg-amber-500' : 'bg-red-500';
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${color} mr-2 mb-2`}>
      <span className={`w-2 h-2 rounded-full ${dot} mr-1`}></span>
      {label}
    </span>
  );
}

export default function ServicesStatusCard({ status = {}, onRefresh }) {
  const { heartbeats = {}, runtime = {}, summary = {} } = status || {};
  const items = useMemo(() => {
    const now = Date.now() / 1000;
    const out = [];
    Object.keys({ ...heartbeats, ...runtime }).forEach((name) => {
      const hb = heartbeats[name] || {};
      const rt = runtime[name] || {};
      const enabled = hb.enabled !== false; // default true
      const running = !!rt.running;
      const interval = typeof hb.interval_seconds === 'number' ? hb.interval_seconds : (typeof rt.interval_seconds === 'number' ? rt.interval_seconds : null);
      const lastHb = typeof hb.last_heartbeat === 'number' ? hb.last_heartbeat : null;
      let state = 'ok';
      if (!enabled) {
        state = 'ok';
      } else if (!running) {
        state = 'down';
      } else if (interval && lastHb) {
        const late = (now - lastHb) > 2 * interval;
        state = late ? 'late' : 'ok';
      }
      out.push({ name, state });
    });
    // Sort by severity then name
    const order = { down: 0, late: 1, ok: 2 };
    out.sort((a, b) => (order[a.state] - order[b.state]) || a.name.localeCompare(b.name));
    return out;
  }, [heartbeats, runtime]);

  return (
    <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-4">
      <div className="flex items-center justify-between mb-2">
        <div>
          <h2 className="text-sm font-semibold text-gray-800">Service Liveness</h2>
          <p className="text-xs text-gray-500">Heartbeat-based status (late if last > 2× interval)</p>
        </div>
        {onRefresh && (
          <button onClick={onRefresh} className="text-xs px-2 py-1 rounded border border-gray-300 hover:bg-gray-50">Refresh</button>
        )}
      </div>
      <div className="flex flex-wrap">
        {items.map(({ name, state }) => (
          <Chip key={name} label={name.replace(/_/g, ' ')} state={state} />
        ))}
        {items.length === 0 && (
          <span className="text-xs text-gray-500">No services reported yet</span>
        )}
      </div>
    </div>
  );
}

