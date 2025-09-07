import React, { useEffect, useState } from 'react';

export default function DocsViewer() {
  const [listing, setListing] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [query, setQuery] = useState('');
  const [results, setResults] = useState(null);
  const [building, setBuilding] = useState(false);
  const [selectedDocs, setSelectedDocs] = useState({});

  const loadListing = async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch('/api/docs/knowledge/list');
      const data = await resp.json();
      setListing(data);
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadListing();
  }, []);

  const buildIndex = async () => {
    setBuilding(true);
    try {
      // Build multi-doc index from base dir
      const resp = await fetch('/api/docs/knowledge/build', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ base_dir: 'docs/knowledgebase' }) });
      const data = await resp.json();
      if (!data.success) throw new Error(data.error || 'Build failed');
      await loadListing();
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setBuilding(false);
    }
  };

  const runSearch = async () => {
    setResults(null);
    const q = query.trim();
    if (!q) return;
    try {
      const ids = Object.keys(selectedDocs).filter(k => selectedDocs[k]);
      const params = new URLSearchParams({ query: q });
      if (ids.length > 0) params.set('doc_ids', ids.join(','));
      const resp = await fetch('/api/docs/knowledge/search?' + params.toString());
      const data = await resp.json();
      setResults(data);
    } catch (e) {
      setError(e.message || String(e));
    }
  };

  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">Knowledgebase</h3>
        <div className="flex items-center gap-2">
          <button onClick={loadListing} className="px-3 py-1 bg-blue-600 text-white rounded">Refresh</button>
          <button onClick={buildIndex} disabled={building} className={`px-3 py-1 text-white rounded ${building ? 'bg-gray-400' : 'bg-indigo-600 hover:bg-indigo-700'}`}>{building ? 'Building…' : 'Build Index'}</button>
        </div>
      </div>
      {loading && <div className="text-gray-500">Loading…</div>}
      {error && <div className="text-red-600 text-sm">{error}</div>}
      {listing && (
        <div className="space-y-3">
          <div className="text-sm text-gray-700">
            <div>Base: {listing.base_dir}</div>
            <div>Index: {listing.index_exists ? listing.index_path : '—'}</div>
          </div>
          {listing.documents && listing.documents.length > 0 && (
            <div>
              <h4 className="font-medium text-gray-900 mb-2">Documents</h4>
              <div className="space-y-1">
                {listing.documents.map((d) => (
                  <label key={d.doc_id} className="flex items-center gap-2 text-sm text-gray-700">
                    <input type="checkbox" checked={!!selectedDocs[d.doc_id]} onChange={(e)=>setSelectedDocs(prev=>({ ...prev, [d.doc_id]: e.target.checked }))} />
                    <span>{d.doc_name} <span className="text-gray-400">({d.entries} entries)</span></span>
                  </label>
                ))}
              </div>
            </div>
          )}
          <div>
            <h4 className="font-medium text-gray-900 mb-2">PDFs</h4>
            <ul className="list-disc list-inside text-sm text-gray-700">
              {(listing.pdfs || []).map((p) => <li key={p.path}>{p.name}</li>)}
            </ul>
          </div>
          <div>
            <h4 className="font-medium text-gray-900 mb-2">Images</h4>
            {listing.images && listing.images.length > 0 ? (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                {listing.images.slice(0,16).map((img) => (
                  <div key={img} className="border rounded overflow-hidden">
                    <img src={img.replace(/^docs\//, '/docs/')} alt="page" className="w-full object-cover" />
                  </div>
                ))}
              </div>
            ) : <div className="text-sm text-gray-500">No images found. Try Build Index.</div>}
          </div>
          <div className="pt-2">
            <div className="flex gap-2">
              <input value={query} onChange={(e)=>setQuery(e.target.value)} placeholder="Search docs (query)" className="flex-1 border rounded px-2 py-1" />
              <button onClick={runSearch} className="px-3 py-1 bg-green-600 text-white rounded">Search</button>
            </div>
            {results && (
              <div className="mt-3">
                <h4 className="font-medium text-gray-900 mb-2">Results</h4>
                {(results.results || []).map((r,idx) => (
                  <div key={idx} className="border rounded p-2 mb-2">
                    <div className="text-xs text-gray-500">Pages {r.page_start}-{r.page_end} • score {r.score?.toFixed ? r.score.toFixed(3) : r.score}</div>
                    <div className="text-sm text-gray-800">{r.text}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
