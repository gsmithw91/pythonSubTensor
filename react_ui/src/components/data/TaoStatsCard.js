import React, { useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';
import { buildBackendUrl } from '../../utils/backendBase';

export default function TaoStatsCard() {
  const [crawlAll, setCrawlAll] = useState(true);
  const [subnetIds, setSubnetIds] = useState('');
  const [outCsvPath, setOutCsvPath] = useState('data/taostats/sidebar_snapshot.csv');
  const [headless, setHeadless] = useState(true);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  const runScrape = async (asWorkflow = true) => {
    if (running) return;
    setRunning(true);
    setError('');
    setResult(null);
    try {
      const ids = (subnetIds || '')
        .split(',')
        .map(s => s.trim())
        .filter(Boolean)
        .map(s => parseInt(s, 10))
        .filter(n => !Number.isNaN(n));

      const params = {
        crawl_all: crawlAll,
        subnet_ids: ids,
        out_csv_path: outCsvPath,
        headless,
      };

      let res;
      if (asWorkflow) {
        res = await orchestratorApi.executeWorkflow({
          workflow_name: 'taostats_scrape_to_csv',
          parameters: params,
          output_format: 'json',
          enable_real_time_updates: true,
        });
      } else {
        res = await orchestratorApi.executeAgentCommand({
          agent_name: 'taostats_agent',
          command: 'taostats_scrape_subnets',
          parameters: params,
        });
      }

      if (!res || res.success === false) {
        throw new Error(res?.error || 'Scrape failed');
      }
      setResult(res);
    } catch (e) {
      setError(e.message || String(e));
    } finally {
      setRunning(false);
    }
  };

  const csvRelPath = (() => {
    try {
      if (!result) return '';
      const data = result.data || result.result || {};
      const p = data.csv_path || result.csv_path;
      if (!p) return '';
      const rel = String(p).replace(/^.*\/data\//, '');
      return rel;
    } catch {
      return '';
    }
  })();

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-lg font-semibold text-gray-900">Scrape TaoStats</h3>
        <div className="text-xs text-gray-500">Sidebar metrics → CSV</div>
      </div>

      <div className="space-y-2">
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={crawlAll} onChange={(e)=>setCrawlAll(e.target.checked)} />
          Crawl all subnets
        </label>
        <div>
          <label className="text-xs text-gray-600">Subnet IDs (CSV, optional)</label>
          <input className="w-full border rounded px-2 py-1" placeholder="e.g., 18,36,62,83,93" value={subnetIds} onChange={(e)=>setSubnetIds(e.target.value)} />
        </div>
        <div>
          <label className="text-xs text-gray-600">Output CSV Path</label>
          <input className="w-full border rounded px-2 py-1" value={outCsvPath} onChange={(e)=>setOutCsvPath(e.target.value)} />
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={headless} onChange={(e)=>setHeadless(e.target.checked)} />
          Headless Chromium
        </label>
      </div>

      <div className="flex items-center gap-2 mt-3">
        <button onClick={()=>runScrape(true)} disabled={running} className={`px-3 py-1 rounded text-white ${running ? 'bg-gray-400' : 'bg-blue-600 hover:bg-blue-700'}`}>Run Workflow</button>
        <button onClick={()=>runScrape(false)} disabled={running} className={`px-3 py-1 rounded text-white ${running ? 'bg-gray-400' : 'bg-indigo-600 hover:bg-indigo-700'}`}>Run Direct</button>
        {csvRelPath && (
          <a href={buildBackendUrl(`/api/data/download/${encodeURIComponent(csvRelPath)}`)} className="ml-auto px-3 py-1 rounded bg-emerald-600 text-white hover:bg-emerald-700" target="_blank" rel="noreferrer">Download CSV</a>
        )}
      </div>

      {error && <div className="mt-2 text-sm text-red-600">{error}</div>}
      {result && !error && (
        <div className="mt-2 text-xs text-gray-600">
          {result.workflow_id && <div>Workflow: {result.workflow_id}</div>}
          {csvRelPath && <div>Saved: {csvRelPath}</div>}
        </div>
      )}
    </div>
  );
}
