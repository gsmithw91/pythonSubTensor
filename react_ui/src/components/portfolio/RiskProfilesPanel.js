import React, { useEffect, useMemo, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';

export default function RiskProfilesPanel() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [profiles, setProfiles] = useState({});
  const [activeProfile, setActiveProfile] = useState('');
  const [form, setForm] = useState({
    max_position_size_pct: 20.0,
    max_total_exposure_pct: 80.0,
    min_cash_reserve_pct: 20.0,
    rebalance_threshold_pct: 5.0,
    stop_loss_pct: 15.0,
    max_daily_trades: 10,
  });
  const [newProfileName, setNewProfileName] = useState('');
  const [toast, setToast] = useState(null); // {type:'success'|'error', text:string}

  function showToast(type, text) {
    setToast({ type, text });
    try { window.dispatchEvent(new Event('risk:profile_changed')); } catch (_) {}
    setTimeout(() => setToast(null), 2500);
  }

  const activeConfig = useMemo(() => {
    try {
      return (profiles && activeProfile && profiles[activeProfile]) || null;
    } catch {
      return null;
    }
  }, [profiles, activeProfile]);

  async function fetchProfiles() {
    setLoading(true);
    setError(null);
    try {
      const json = await orchestratorApi.getRiskProfiles();
      if (!json.success) throw new Error(json.error || 'Failed to load risk profiles');
      setProfiles(json.profiles || {});
      setActiveProfile(json.active_profile || 'default');
      const cfg = (json.profiles || {})[json.active_profile] || null;
      if (cfg) setForm(cfg);
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchProfiles();
  }, []);

  function onFieldChange(e) {
    const { name, value } = e.target;
    const num = name === 'max_daily_trades' ? parseInt(value || '0', 10) : parseFloat(value || '0');
    setForm((prev) => ({ ...prev, [name]: isNaN(num) ? 0 : num }));
  }

  async function activateProfile(name) {
    setLoading(true); setError(null);
    try {
      const json = await orchestratorApi.activateRiskProfile(name);
      if (!json.success) throw new Error(json.error || 'Failed to activate');
      setActiveProfile(name);
      const cfg = (profiles || {})[name] || form;
      setForm(cfg);
      showToast('success', `Activated profile '${name}'`);
    } catch (e) {
      setError(e.message || String(e));
      showToast('error', e.message || 'Action failed');
    } finally {
      setLoading(false);
    }
  }

  async function deleteProfile(name) {
    if (!window.confirm(`Delete profile '${name}'?`)) return;
    setLoading(true); setError(null);
    try {
      const json = await orchestratorApi.deleteRiskProfile(name);
      if (!json.success) throw new Error(json.error || 'Failed to delete');
      await fetchProfiles();
      showToast('success', `Deleted profile '${name}'`);
    } catch (e) {
      setError(e.message || String(e));
      showToast('error', e.message || 'Action failed');
    } finally {
      setLoading(false);
    }
  }

  async function saveOrUpdateProfile(makeActive = false) {
    const name = newProfileName.trim() || activeProfile || 'default';
    if (!name) return setError('Profile name required');
    setLoading(true); setError(null);
    try {
      const json = await orchestratorApi.saveRiskProfile({ name, config: form, make_active: makeActive });
      if (!json.success) throw new Error(json.error || 'Failed to save');
      setNewProfileName('');
      await fetchProfiles();
      showToast('success', makeActive ? `Saved and activated '${name}'` : `Saved profile '${name}'`);
    } catch (e) {
      setError(e.message || String(e));
      showToast('error', e.message || 'Action failed');
    } finally {
      setLoading(false);
    }
  }

  async function updateActiveConfigInline() {
    setLoading(true); setError(null);
    try {
      const json = await orchestratorApi.updateRiskConfig(form);
      if (!json.success) throw new Error(json.error || 'Failed to update config');
      await fetchProfiles();
      showToast('success', 'Active config updated');
    } catch (e) {
      setError(e.message || String(e));
      showToast('error', e.message || 'Action failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="card" style={{ padding: 16 }}>
      <h3>Risk Profiles</h3>
      {loading && <div>Loading…</div>}
      {error && <div style={{ color: 'red' }}>{error}</div>}

      <div style={{ marginTop: 8, marginBottom: 12 }}>
        <strong>Active:</strong> {activeProfile || 'default'}
      </div>

      {toast && (
        <div style={{
          marginTop: 8,
          padding: '8px 12px',
          borderRadius: 8,
          background: toast.type === 'success' ? '#e6ffed' : '#ffe6e6',
          color: toast.type === 'success' ? '#065f46' : '#7f1d1d'
        }}>
          {toast.text}
        </div>
      )}

      <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap' }}>
        <div style={{ minWidth: 280 }}>
          <h4>Profiles</h4>
          <ul>
            {Object.keys(profiles || {}).sort().map((name) => (
              <li key={name} style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                <code>{name}</code>
                <button onClick={() => activateProfile(name)} disabled={loading || name === activeProfile}>Activate</button>
                {name !== 'default' && (
                  <button onClick={() => deleteProfile(name)} disabled={loading}>Delete</button>
                )}
              </li>
            ))}
          </ul>
          <div style={{ marginTop: 8 }}>
            <input
              type="text"
              placeholder="New profile name"
              value={newProfileName}
              onChange={(e) => setNewProfileName(e.target.value)}
            />
            <div style={{ display: 'flex', gap: 8, marginTop: 6 }}>
              <button onClick={() => saveOrUpdateProfile(false)} disabled={loading}>Save/Update</button>
              <button onClick={() => saveOrUpdateProfile(true)} disabled={loading}>Save & Activate</button>
            </div>
          </div>
        </div>
        <div style={{ minWidth: 340 }}>
          <h4>Active Profile Settings</h4>
          <div className="grid" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            {Object.entries(form).map(([k, v]) => (
              <label key={k} style={{ display: 'flex', flexDirection: 'column', fontSize: 12 }}>
                <span style={{ opacity: 0.75 }}>{k}</span>
                <input name={k} type="number" step={k === 'max_daily_trades' ? 1 : 0.1} value={v} onChange={onFieldChange} />
              </label>
            ))}
          </div>
          <div style={{ marginTop: 8, display: 'flex', gap: 8 }}>
            <button onClick={updateActiveConfigInline} disabled={loading}>Update Active Config</button>
            <button onClick={() => saveOrUpdateProfile(true)} disabled={loading}>Save As + Activate</button>
          </div>
        </div>
      </div>
    </div>
  );
}
