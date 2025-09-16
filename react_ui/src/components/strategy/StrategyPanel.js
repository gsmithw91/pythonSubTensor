import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';

const StrategyPanel = ({ onUseInChat = null, onQuickEditInChat = null }) => {
  const logger = useComponentLogger('StrategyPanel');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [strategies, setStrategies] = useState([]);
  const [genLoading, setGenLoading] = useState(false);
  const [genMsg, setGenMsg] = useState('');
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState('');
  const [previewData, setPreviewData] = useState(null);
  const [previewTitle, setPreviewTitle] = useState('');

  const refresh = async () => {
    try {
      setLoading(true);
      setError('');
      const t0 = performance.now();
      logger.apiCall('/api/strategies/list', 'GET');
      const res = await orchestratorApi.listStrategies();
      logger.apiResponse('/api/strategies/list', !!(res && res.result && res.result.success), res || {}, Math.round(performance.now() - t0));
      if (res && res.result && res.result.success) {
        setStrategies(res.result.strategies || []);
      } else {
        setError(res?.error || 'Failed to load strategies');
      }
    } catch (e) {
      logger.error('Failed to list strategies', e);
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { refresh(); }, []);

  const generate = async (type) => {
    try {
      setGenLoading(true);
      setGenMsg('');
      logger.userInteraction('click_generate', 'button', { type });
      const res = await orchestratorApi.generateStrategy({ strategy_type: type });
      if (res && res.result && res.result.strategy_file) {
        setGenMsg(`Generated: ${res.result.strategy_file}`);
        await refresh();
      } else if (res && res.error) {
        setGenMsg('Failed: ' + res.error);
      } else {
        setGenMsg('Done');
      }
    } catch (e) {
      logger.error('Generate strategy failed', e);
      setGenMsg('Error: ' + e.message);
    } finally {
      setGenLoading(false);
    }
  };

  const openPreview = async (filePath) => {
    try {
      setPreviewOpen(true);
      setPreviewLoading(true);
      setPreviewError('');
      setPreviewData(null);
      setPreviewTitle(filePath);
      logger.userInteraction('open_preview', 'link', { filePath });
      const res = await orchestratorApi.loadStrategy({ file_path: filePath });
      if (res && res.result && res.result.success && res.result.strategy) {
        setPreviewData(res.result.strategy);
      } else if (res && res.error) {
        setPreviewError(res.error);
      } else {
        setPreviewError('Failed to load strategy');
      }
    } catch (e) {
      logger.error('Preview load failed', e);
      setPreviewError(e.message);
    } finally {
      setPreviewLoading(false);
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <h4 className="font-semibold text-gray-900">Strategies</h4>
        <button onClick={refresh} className="px-2 py-1 text-xs bg-gray-100 rounded hover:bg-gray-200">Refresh</button>
      </div>
      <p className="text-xs text-gray-500 mb-2">Generate or browse saved strategies</p>

      <div className="flex gap-2 mb-3">
        <button disabled={genLoading} onClick={() => generate('conservative')} className={`px-3 py-1 text-xs rounded ${genLoading ? 'bg-gray-200 text-gray-500' : 'bg-emerald-100 text-emerald-700 hover:bg-emerald-200'}`}>Conservative</button>
        <button disabled={genLoading} onClick={() => generate('balanced')} className={`px-3 py-1 text-xs rounded ${genLoading ? 'bg-gray-200 text-gray-500' : 'bg-blue-100 text-blue-700 hover:bg-blue-200'}`}>Balanced</button>
        <button disabled={genLoading} onClick={() => generate('aggressive')} className={`px-3 py-1 text-xs rounded ${genLoading ? 'bg-gray-200 text-gray-500' : 'bg-rose-100 text-rose-700 hover:bg-rose-200'}`}>Aggressive</button>
      </div>
      {genMsg && <div className="text-xs text-gray-600 mb-2">{genMsg}</div>}

      <div className="max-h-48 overflow-auto border rounded">
        {loading ? (
          <div className="p-2 text-sm text-gray-500">Loading…</div>
        ) : error ? (
          <div className="p-2 text-sm text-red-600">{error}</div>
        ) : strategies.length === 0 ? (
          <div className="p-2 text-sm text-gray-500">No strategies found</div>
        ) : (
          <ul className="divide-y">
            {strategies.map((s, idx) => (
              <li key={idx} className="p-2 text-sm flex items-center justify-between">
                <div>
                  <div className="font-medium text-gray-800">{s.strategy_type || 'unknown'}</div>
                  <div className="text-xs text-gray-500">{s.strategy_id} • {new Date(s.modified || s.created_at || '').toLocaleString()}</div>
                </div>
                <div className="flex gap-3 items-center">
                  {s.file_path && (
                    <button className="text-xs text-indigo-700 hover:underline" onClick={() => openPreview(s.file_path)}>Preview</button>
                  )}
                  {onUseInChat && s.file_path && (
                    <button className="text-xs text-blue-700 hover:underline" onClick={() => onUseInChat(s.file_path)}>Use in Chat</button>
                  )}
                  {onQuickEditInChat && s.file_path && (
                    <button className="text-xs text-emerald-700 hover:underline" onClick={() => onQuickEditInChat(s.file_path, 'make it more conservative')}>Make Conservative</button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {previewOpen && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl w-[90vw] max-w-3xl max-h-[80vh] overflow-hidden flex flex-col">
            <div className="px-4 py-3 border-b flex items-center justify-between">
              <div>
                <div className="text-sm text-gray-500">Strategy Preview</div>
                <div className="text-sm font-medium text-gray-800 truncate" title={previewTitle}>{previewTitle}</div>
              </div>
              <button className="px-2 py-1 text-sm bg-gray-100 rounded hover:bg-gray-200" onClick={() => setPreviewOpen(false)}>Close</button>
            </div>
            <div className="p-4 overflow-auto text-sm">
              {previewLoading ? (
                <div className="text-gray-500">Loading…</div>
              ) : previewError ? (
                <div className="text-red-600">{previewError}</div>
              ) : previewData ? (
                <pre className="text-xs whitespace-pre-wrap">{JSON.stringify(previewData, null, 2)}</pre>
              ) : (
                <div className="text-gray-500">No data</div>
              )}
            </div>
            <div className="px-4 py-3 border-t flex items-center gap-2">
              {onUseInChat && previewTitle && (
                <button className="px-3 py-1 text-sm bg-blue-600 text-white rounded hover:bg-blue-700" onClick={() => { onUseInChat(previewTitle); setPreviewOpen(false); }}>Use in Chat</button>
              )}
              {onQuickEditInChat && previewTitle && (
                <button className="px-3 py-1 text-sm bg-emerald-600 text-white rounded hover:bg-emerald-700" onClick={() => { onQuickEditInChat(previewTitle, 'make it more conservative'); setPreviewOpen(false); }}>Make Conservative</button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default StrategyPanel;
