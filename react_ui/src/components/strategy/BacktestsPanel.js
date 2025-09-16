import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';

export default function BacktestsPanel() {
  const [rows, setRows] = useState([]);
  const [jobId, setJobId] = useState('');
  const [jobInfo, setJobInfo] = useState(null);
  const [pollId, setPollId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [netuids, setNetuids] = useState('18,36,62');
  const [hours, setHours] = useState(24);
  const [res, setRes] = useState('1h');
  const [strategy, setStrategy] = useState('equal_weight');

  const load = async () => {
    setLoading(true);
    try {
      const res = await orchestratorApi.getRecentBacktests({ limit: 20 });
      if (res && res.success) setRows(res.rows || []);
    } catch (_) {}
    setLoading(false);
  };

  useEffect(() => { load(); }, []);

  const run = async () => {
    setLoading(true);
    try {
      const ids = netuids.split(',').map(s => parseInt(s.trim(), 10)).filter(x => Number.isFinite(x));
      const resp = await orchestratorApi.runBacktest({ netuids: ids, hours_from_end: Number(hours) || 24, res, strategy_name: strategy });
      if (resp && resp.success) {
        await load();
      }
    } catch (_) {}
    setLoading(false);
  };

  const runAsync = async () => {
    setLoading(true);
    try {
      const ids = netuids.split(',').map(s => parseInt(s.trim(), 10)).filter(x => Number.isFinite(x));
      const resp = await orchestratorApi.runBacktestAsync({ netuids: ids, hours_from_end: Number(hours) || 24, res, strategy_name: strategy });
      if (resp && resp.success) {
        setJobId(resp.job_id);
        setJobInfo({ status: 'queued' });
        if (pollId) clearInterval(pollId);
        const id = setInterval(async () => {
          try {
            const j = await orchestratorApi.getBacktestJobStatus({ job_id: resp.job_id });
            if (j && j.success) {
              setJobInfo(j.job);
              if (j.job.status === 'completed' || j.job.status === 'failed') {
                clearInterval(id);
                setPollId(null);
                await load();
              }
            }
          } catch (_) {}
        }, 1500);
        setPollId(id);
      }
    } catch (_) {}
    setLoading(false);
  };

  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-2">
        <h4 className="font-semibold text-gray-900">Backtests</h4>
        <div className="flex items-center space-x-2">
          <input value={netuids} onChange={e => setNetuids(e.target.value)} className="text-xs border rounded px-1 py-0.5 w-28" placeholder="netuids" />
          <input value={hours} onChange={e => setHours(e.target.value)} className="text-xs border rounded px-1 py-0.5 w-16" placeholder="hours" />
          <select value={res} onChange={e => setRes(e.target.value)} className="text-xs border rounded px-1 py-0.5">
            {['1m','5m','15m','30m','1h'].map(r => <option key={r} value={r}>{r}</option>)}
          </select>
          <select value={strategy} onChange={e => setStrategy(e.target.value)} className="text-xs border rounded px-1 py-0.5">
            {[['equal_weight','Equal Weight'],['momentum_topk','Momentum'],['risk_parity_inv_vol','Risk Parity']].map(([v,l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <button onClick={run} className="text-xs px-2 py-1 rounded bg-blue-600 text-white hover:bg-blue-700" disabled={loading}>{loading ? 'Running…' : 'Run'}</button>
          <button onClick={runAsync} className="text-xs px-2 py-1 rounded bg-emerald-600 text-white hover:bg-emerald-700" disabled={loading}>{loading ? 'Starting…' : 'Run Async'}</button>
        </div>
      </div>
      <div className="space-y-2 max-h-64 overflow-auto">
        {rows && rows.length > 0 ? rows.map((r, i) => {
          let metrics = {}; try { metrics = JSON.parse(r.metrics_json || '{}'); } catch (_) {}
          let arts = []; try { arts = JSON.parse(r.artifacts_paths || '[]'); } catch (_) {}
          return (
            <div key={i} className="text-xs p-2 rounded border border-gray-200 bg-gray-50">
              <div className="flex justify-between">
                <span className="font-medium text-gray-800">{r.strategy_name} • {r.ts?.replace('T',' ').split('.')[0]}</span>
                <span className="text-gray-500">SR: {metrics.sharpe_ratio?.toFixed ? metrics.sharpe_ratio.toFixed(2) : metrics.sharpe_ratio}</span>
              </div>
              <div className="text-gray-700 mt-1">Return: {metrics.total_return?.toFixed ? (metrics.total_return*100).toFixed(1) + '%' : metrics.total_return}</div>
              {arts && arts[0] && (
                <a href={`/api/data/download/${arts[0].replace('data/','')}`} className="text-blue-600 hover:underline" target="_blank" rel="noreferrer">Chart</a>
              )}
            </div>
          );
        }) : (
          <p className="text-xs text-gray-500">No backtests yet.</p>
        )}
      </div>
      {jobId && (
        <div className="mt-3 p-2 border rounded bg-white">
          <div className="text-xs">Job: {jobId}</div>
          <div className="text-xs">Status: {jobInfo?.status}</div>
          {jobInfo?.error && <div className="text-xs text-red-600">{jobInfo.error}</div>}
        </div>
      )}
    </div>
  );
}
