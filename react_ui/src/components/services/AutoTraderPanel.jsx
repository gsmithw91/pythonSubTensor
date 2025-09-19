import React, { useEffect, useState } from 'react';
import realTimeApi from '../../services/realTimeApi';

export default function AutoTraderPanel() {
  const [instances, setInstances] = useState([]);
  const [selected, setSelected] = useState('');
  const [status, setStatus] = useState(null);
  const [events, setEvents] = useState([]);
  const [returnsSummary, setReturnsSummary] = useState(null);
  const [form, setForm] = useState({ service_id: '', strategies: 'balanced,momentum', dry_run: true, interval_seconds: 300, max_tao_per_cycle: 0.25, live_enabled: false, auto_duration_hours: 24 });

  const refreshInstances = async () => {
    const r = await fetch('/api/auto-trader/instances');
    const j = await r.json();
    setInstances(j.profiles || []);
  };

  const loadStatus = async (id) => {
    if (!id) return;
    const r = await fetch(`/api/auto-trader/instances/${id}/status`);
    const j = await r.json();
    setStatus(j);
  };

  const loadEvents = async (id) => {
    if (!id) return;
    const r = await fetch(`/api/auto-trader/instances/${id}/events?limit=50`);
    const j = await r.json();
    setEvents(j.events || []);
  };

  const loadReturns = async (id) => {
    if (!id) return;
    const r = await fetch(`/api/auto-trader/instances/${id}/returns`);
    const j = await r.json();
    setReturnsSummary(j.summary || null);
  };

  useEffect(() => {
    refreshInstances();
  }, []);

  useEffect(() => {
    loadStatus(selected);
    loadEvents(selected);
    loadReturns(selected);
  }, [selected]);

  // Live updates via WebSocket (subscribe to channel per instance)
  useEffect(() => {
    let unsubscribe = null;
    const setup = async () => {
      try {
        await realTimeApi.connect();
        if (selected) {
          const channel = `auto_trader:${selected}`;
          unsubscribe = realTimeApi.subscribe(channel, (msg) => {
            if (!msg) return;
            if (msg.rows) {
              // receipts
              loadEvents(selected);
              loadReturns(selected);
            } else if (msg.kind) {
              // event update
              loadEvents(selected);
            }
          });
        }
      } catch (e) {
        console.warn('WS connect/subscribe failed', e);
      }
    };
    setup();
    return () => {
      try { if (unsubscribe) unsubscribe(); } catch (_) {}
    };
  }, [selected]);

  const fetchInsight = async () => {
    if (!selected) return;
    const r = await fetch(`/api/auto-trader/instances/${selected}/insight`);
    const j = await r.json();
    alert(j?.insight?.message || j?.insight?.reasoning || 'No insight');
  };

  const createInstance = async (e) => {
    e.preventDefault();
    const payload = {
      service_id: form.service_id,
      name: form.service_id,
      config: {
        strategies: form.strategies.split(',').map(s => s.trim()).filter(Boolean),
        dry_run: !!form.dry_run,
        interval_seconds: Number(form.interval_seconds) || 300,
        max_tao_per_cycle: Number(form.max_tao_per_cycle) || 0.25,
        live_enabled: !!form.live_enabled,
        auto_duration_hours: Number(form.auto_duration_hours) || 24,
      },
    };
    await fetch('/api/auto-trader/instances', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    await refreshInstances();
    setSelected(payload.service_id);
  };

  const start = async () => { await fetch(`/api/auto-trader/instances/${selected}/start`, { method: 'POST' }); await loadStatus(selected); };
  const stop = async () => { await fetch(`/api/auto-trader/instances/${selected}/stop`, { method: 'POST' }); await loadStatus(selected); };
  const runNow = async () => { await fetch(`/api/auto-trader/instances/${selected}/run-now`, { method: 'POST' }); await loadEvents(selected); await loadReturns(selected); };
  const updateConfig = async () => {
    if (!selected) return;
    const payload = {
      strategies: form.strategies,
      dry_run: !!form.dry_run,
      interval_seconds: Number(form.interval_seconds) || 300,
      max_tao_per_cycle: Number(form.max_tao_per_cycle) || 0.25,
      live_enabled: !!form.live_enabled,
      auto_duration_hours: Number(form.auto_duration_hours) || 24,
    };
    await fetch(`/api/auto-trader/instances/${selected}/config`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    await loadStatus(selected);
  };

  return (
    <div style={{ padding: 16 }}>
      <h2>Automated Trader Manager</h2>
      <div style={{ display: 'flex', gap: 24 }}>
        <div style={{ flex: 1 }}>
          <h3>Instances</h3>
          <ul>
            {instances.map((p) => (
              <li key={p.service_id}>
                <button onClick={() => setSelected(p.service_id)} style={{ marginRight: 8 }}>Select</button>
                <strong>{p.service_id}</strong>
              </li>
            ))}
          </ul>

          <h4>Create New</h4>
          <form onSubmit={createInstance}>
            <div>
              <label>Service ID:&nbsp;
                <input value={form.service_id} onChange={e => setForm({ ...form, service_id: e.target.value })} required />
              </label>
            </div>
            <div>
              <label>Strategies:&nbsp;
                <input value={form.strategies} onChange={e => setForm({ ...form, strategies: e.target.value })} />
              </label>
            </div>
            <div>
              <label>Dry Run:&nbsp;
                <input type="checkbox" checked={!!form.dry_run} onChange={e => setForm({ ...form, dry_run: e.target.checked })} />
              </label>
            </div>
            <div>
              <label>Interval (s):&nbsp;
                <input type="number" value={form.interval_seconds} onChange={e => setForm({ ...form, interval_seconds: e.target.value })} />
              </label>
            </div>
          <div>
            <label>Max TAO / cycle:&nbsp;
              <input type="number" step="0.000001" value={form.max_tao_per_cycle} onChange={e => setForm({ ...form, max_tao_per_cycle: e.target.value })} />
            </label>
          </div>
          <div>
            <label>Live Enabled:&nbsp;
              <input type="checkbox" checked={!!form.live_enabled} onChange={e => setForm({ ...form, live_enabled: e.target.checked })} />
            </label>
          </div>
          <div>
            <label>Auto Duration (hours):&nbsp;
              <input type="number" value={form.auto_duration_hours} onChange={e => setForm({ ...form, auto_duration_hours: e.target.value })} />
            </label>
          </div>
            <button type="submit">Create</button>
          </form>
        </div>

        <div style={{ flex: 2 }}>
          <h3>Selected: {selected || '(none)'}</h3>
          {status && status.success && (
            <div style={{ marginBottom: 12 }}>
              <div>Running: {String(((status.status || {}).running))}</div>
              <div>Strategies: {((status.status || {}).strategies || []).join(', ')}</div>
              <div>Dry Run: {String((status.status || {}).dry_run)}</div>
              <div>Interval (s): {(status.status || {}).interval_seconds}</div>
              <div>Cycles: {(status.metrics || {}).cycles || 0}</div>
            </div>
          )}
          <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
            <button onClick={start} disabled={!selected}>Start</button>
            <button onClick={stop} disabled={!selected}>Stop</button>
            <button onClick={runNow} disabled={!selected}>Run Now</button>
            <button onClick={updateConfig} disabled={!selected}>Update Config</button>
            <button onClick={fetchInsight} disabled={!selected}>Insight</button>
          </div>

          <h4>Returns</h4>
          <pre style={{ background: '#111', color: '#0f0', padding: 8 }}>{JSON.stringify(returnsSummary, null, 2)}</pre>

          <h4>Events</h4>
          <div style={{ maxHeight: 280, overflow: 'auto', border: '1px solid #333', padding: 8 }}>
            {(events || []).map((e) => (
              <div key={e.id || `${e.ts}-${e.kind}`}>[{e.ts}] {e.kind} - {e.message}</div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
