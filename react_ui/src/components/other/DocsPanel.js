import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';
import SubnetIcon from '../common/SubnetIcon';

export default function DocsPanel() {
  const logger = useComponentLogger('DocsPanel');
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [limit, setLimit] = useState(20);
  const [refreshing, setRefreshing] = useState(false);
  const [discovering, setDiscovering] = useState(false);
  const [svcStatus, setSvcStatus] = useState(null);
  const [netuid, setNetuid] = useState('');
  const [url, setUrl] = useState('');
  const [showMissingOnly, setShowMissingOnly] = useState(false);
  const [contentOpen, setContentOpen] = useState(false);
  const [contentDoc, setContentDoc] = useState(null);

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      logger.apiCall('/api/subnets/docs/recent', 'GET', { limit });
      const res = await orchestratorApi.getRecentSubnetDocs(limit);
      if (res.success) {
        setDocs(res.rows || []);
        logger.apiResponse('/api/subnets/docs/recent', true, res, 0);
      } else {
        setError(res.error || 'Failed to load docs');
        logger.apiResponse('/api/subnets/docs/recent', false, res, 0);
      }
    } catch (e) {
      setError(String(e));
      logger.error('Failed to load docs', e);
    } finally {
      setLoading(false);
    }
  };

  const doDiscover = async () => {
    if (!netuid) return;
    setDiscovering(true);
    setError('');
    try {
      const res = await orchestratorApi.discoverSubnetDoc(parseInt(netuid, 10));
      if (!res || !res.success) setError(res?.error || 'Discovery failed');
      await load();
    } catch (e) {
      setError(String(e));
    } finally {
      setDiscovering(false);
    }
  };

  useEffect(() => { showMissingOnly ? loadMissing() : load(); }, [limit]);
  useEffect(() => { (async () => { try { const s = await orchestratorApi.request('/api/services/subnet-docs/status'); if (s && s.success) setSvcStatus(s.service); } catch(_){} })(); }, []);

  const doRefresh = async () => {
    if (!netuid) return;
    setRefreshing(true);
    try {
      logger.apiCall('/api/subnets/docs/refresh', 'POST', { netuid, url });
      await orchestratorApi.refreshSubnetDoc(parseInt(netuid, 10), url || undefined);
      await load();
    } catch (e) {
      setError(String(e));
    } finally {
      setRefreshing(false);
    }
  };

  const loadMissing = async () => {
    setLoading(true);
    setError('');
    try {
      logger.apiCall('/api/subnets/docs/missing', 'GET', { limit });
      const res = await orchestratorApi.request(`/api/subnets/docs/missing?limit=${encodeURIComponent(limit)}`);
      if (res.success) setDocs(res.rows || []);
      else { setError(res.error || 'Failed to load missing'); logger.apiResponse('/api/subnets/docs/missing', false, res, 0); }
    } catch (e) {
      setError(String(e));
      logger.error('Failed to load missing docs', e);
    } finally {
      setLoading(false);
    }
  };

  const discoverMissing = async () => {
    setDiscovering(true);
    setError('');
    try {
      logger.apiCall('/api/subnets/docs/discover-batch', 'POST', { only_missing: true, limit });
      const res = await orchestratorApi.request('/api/subnets/docs/discover-batch', { method: 'POST', body: JSON.stringify({ only_missing: true, limit }) });
      if (!res || !res.success) setError(res?.error || 'Discover batch failed');
      await (showMissingOnly ? loadMissing() : load());
    } catch (e) {
      setError(String(e));
      logger.error('Discover missing docs failed', e);
    } finally {
      setDiscovering(false);
    }
  };

  const openContent = async (n) => {
    try {
      const res = await orchestratorApi.request(`/api/subnets/docs/content/${encodeURIComponent(n)}`);
      if (res && res.success && res.rows && res.rows[0]) {
        setContentDoc(res.rows[0]);
        setContentOpen(true);
      }
    } catch (_) {}
  };

  return (
    <div className="p-4 space-y-4" data-testid="panel-docs">
      <div className="flex items-center gap-2">
        <h2 className="text-lg font-semibold" data-testid="title-docs">Subnet Docs</h2>
        <div className="ml-auto flex items-center gap-2">
          <label className="text-sm text-gray-600">Limit</label>
          <select value={limit} onChange={e => { const v=parseInt(e.target.value,10); setLimit(v); logger.userInteraction('change','doc_limit',{value:v}); }} className="border rounded px-2 py-1">
            {[10,20,50,100].map(n => <option key={n} value={n}>{n}</option>)}
          </select>
          <button onClick={() => { logger.userInteraction('click','reload'); load(); }} className="px-3 py-1 rounded bg-gray-100 hover:bg-gray-200" data-testid="docs-reload">Reload</button>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <input placeholder="netuid" value={netuid} onChange={e => setNetuid(e.target.value)} className="border rounded px-2 py-1 w-28" />
        <input placeholder="source_url (optional)" value={url} onChange={e => setUrl(e.target.value)} className="border rounded px-2 py-1 flex-1" />
        <button onClick={doRefresh} disabled={refreshing || !netuid} className="px-3 py-1 rounded bg-blue-600 text-white disabled:opacity-50">{refreshing ? 'Refreshing...' : 'Refresh Doc'}</button>
        <button onClick={doDiscover} disabled={discovering || !netuid} className="px-3 py-1 rounded bg-emerald-600 text-white disabled:opacity-50">{discovering ? 'Discovering...' : 'Discover Source'}</button>
      </div>

      <div className="flex items-center gap-2 text-sm text-gray-700">
        <div>Crawler: {svcStatus?.crawler_running ? 'running' : 'stopped'}</div>
        <button onClick={async ()=>{ await orchestratorApi.request('/api/services/subnet-docs/crawler', { method: 'POST', body: JSON.stringify({ action: 'start' }) }); const s=await orchestratorApi.request('/api/services/subnet-docs/status'); if (s&&s.success) setSvcStatus(s.service); }} className="px-2 py-1 rounded bg-gray-100 hover:bg-gray-200">Start</button>
        <button onClick={async ()=>{ await orchestratorApi.request('/api/services/subnet-docs/crawler', { method: 'POST', body: JSON.stringify({ action: 'stop' }) }); const s=await orchestratorApi.request('/api/services/subnet-docs/status'); if (s&&s.success) setSvcStatus(s.service); }} className="px-2 py-1 rounded bg-gray-100 hover:bg-gray-200">Stop</button>
        <label className="ml-4 flex items-center gap-1"><input type="checkbox" checked={showMissingOnly} onChange={e => { setShowMissingOnly(e.target.checked); e.target.checked ? loadMissing() : load(); }} /> Show missing only</label>
        <button onClick={discoverMissing} disabled={discovering} className="px-2 py-1 rounded bg-indigo-600 text-white disabled:opacity-50">{discovering ? 'Discovering…' : 'Discover Missing'}</button>
      </div>

      {loading ? (
        <div className="text-gray-600">Loading…</div>
      ) : error ? (
        <div className="text-red-600">{error}</div>
      ) : (
        <div className="divide-y border rounded">
          {(docs || []).map((row) => {
            const n = row.netuid;
            return (
              <div key={n} className="p-3 flex items-start gap-3">
                <SubnetIcon netuid={n} size={28} />
                <div className="flex-1">
                  <div className="font-medium">{row.title || row.name || `Subnet ${n}`}</div>
                  <div className="text-sm text-gray-700 line-clamp-3">{row.snippet || ''}</div>
                  {row.source_url && (
                    <a className="text-xs text-blue-600 hover:underline" href={row.source_url} target="_blank" rel="noreferrer">{row.source_url}</a>
                  )}
                </div>
                <div className="text-xs text-gray-500 text-right">
                  <div>{row.status || 'missing'} {row.last_fetched ? `· ${row.last_fetched}` : ''}</div>
                  <button onClick={() => openContent(n)} className="text-blue-600 hover:underline">Open</button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {contentOpen && contentDoc && (
        <div className="fixed inset-0 bg-black/30 flex items-center justify-center" onClick={() => setContentOpen(false)}>
          <div className="bg-white rounded shadow-lg max-w-2xl w-full max-h-[80vh] overflow-auto p-4" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-2">
              <div className="font-semibold text-gray-900">{contentDoc.title || `Subnet ${contentDoc.netuid}`}</div>
              <button onClick={() => setContentOpen(false)} className="px-2 py-1 rounded bg-gray-100 hover:bg-gray-200">Close</button>
            </div>
            <div className="text-xs text-gray-600 whitespace-pre-wrap">{contentDoc.content || 'No content'}</div>
            {contentDoc.source_url && <a href={contentDoc.source_url} target="_blank" rel="noreferrer" className="text-xs text-blue-600 hover:underline mt-2 inline-block">Open source</a>}
          </div>
        </div>
      )}
    </div>
  );
}
