import React, { useEffect, useMemo, useState } from 'react';
import { Download, RefreshCw } from 'lucide-react';
import useComponentLogger from '../../hooks/useComponentLogger';

export default function ReturnsSummaryPage({ orchestratorApi }) {
  const logger = useComponentLogger('ReturnsSummaryPage');
  const [params, setParams] = useState(() => {
    try { const saved = localStorage.getItem('returns_params_full'); if (saved) return JSON.parse(saved); } catch {}
    return { scope: 'staked', timeframe: '1h', res_hint: '1m', mode: 'all', top_n: 10, netuids: '' };
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  const parsedNetuids = useMemo(() => {
    const s = (params.netuids || '').trim();
    if (!s) return [];
    return s.split(',').map(x => parseInt(x.trim(), 10)).filter(x => !isNaN(x));
  }, [params.netuids]);

  const fetchData = async () => {
    try {
      setLoading(true); setError(null);
      logger.apiCall('/api/returns/summary', 'GET', params);
      const res = await orchestratorApi.getReturnsSummary({
        scope: params.scope,
        timeframe: params.timeframe,
        res_hint: params.res_hint,
        mode: params.mode,
        top_n: params.top_n,
        netuids: parsedNetuids,
        include_series: true,
        series_points: 24,
      });
      if (!res.success) {
        logger.apiResponse('/api/returns/summary', false, res, 0);
        throw new Error(res.error || 'Failed');
      }
      logger.apiResponse('/api/returns/summary', true, res, 0);
      setResult(res.result || res);
      try { localStorage.setItem('returns_params_full', JSON.stringify(params)); } catch {}
    } catch (e) {
      logger.error('Failed to fetch returns summary', e);
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); // eslint-disable-next-line
  }, []);

  const sections = result?.summary?.sections || result?.sections || {};
  const rows = result?.summary?.rows || result?.rows || [];

  const exportCSV = () => {
    const header = ['netuid','return_pct','rows_used','file_count','stdev_pct','range_pct'];
    const csv = [header.join(',')]
      .concat(rows.map(r => header.map(k => r[k] ?? '').join(',')))
      .join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `returns_summary_${params.timeframe}_${params.res_hint}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="bg-white rounded-lg shadow-lg p-4 space-y-4" data-testid="panel-returns">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold text-gray-900" data-testid="title-returns">Returns Summary</h2>
        <div className="flex gap-2">
          <button onClick={() => { logger.userInteraction('click','export_csv'); exportCSV(); }} className="px-3 py-1 text-sm bg-green-600 text-white rounded hover:bg-green-700 flex items-center gap-1">
            <Download className="w-4 h-4" /> Export CSV
          </button>
          <button onClick={() => { logger.userInteraction('click','refresh'); fetchData(); }} className="px-3 py-1 text-sm bg-blue-600 text-white rounded hover:bg-blue-700 flex items-center gap-1" data-testid="returns-refresh">
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
          </button>
        </div>
      </div>

      {/* Controls */}
      <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-2 text-sm">
        <div>
          <label className="block text-xs text-gray-600">Scope</label>
          <select value={params.scope} onChange={e=>setParams(p=>({...p, scope:e.target.value}))} className="w-full border px-2 py-1 rounded">
            <option value="staked">staked</option>
            <option value="all">all</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-600">Timeframe</label>
          <select value={params.timeframe} onChange={e=>setParams(p=>({...p, timeframe:e.target.value}))} className="w-full border px-2 py-1 rounded">
            <option value="30m">30m</option>
            <option value="1h">1h</option>
            <option value="4h">4h</option>
            <option value="1d">1d</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-600">Res Hint</label>
          <select value={params.res_hint} onChange={e=>setParams(p=>({...p, res_hint:e.target.value}))} className="w-full border px-2 py-1 rounded">
            <option value="1m">1m</option>
            <option value="5m">5m</option>
            <option value="15m">15m</option>
            <option value="1h">1h</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-600">Mode</label>
          <select value={params.mode} onChange={e=>setParams(p=>({...p, mode:e.target.value}))} className="w-full border px-2 py-1 rounded">
            <option value="all">all</option>
            <option value="gainers">gainers</option>
            <option value="decliners">decliners</option>
            <option value="volatility">volatility</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-gray-600">Top N</label>
          <input type="number" min="1" max="100" value={params.top_n}
                 onChange={e=>setParams(p=>({...p, top_n: parseInt(e.target.value || '10',10)}))}
                 className="w-full border px-2 py-1 rounded" />
        </div>
        <div>
          <label className="block text-xs text-gray-600">Netuids (comma)</label>
          <input value={params.netuids} onChange={e=>setParams(p=>({...p, netuids:e.target.value}))} placeholder="62,83,93" className="w-full border px-2 py-1 rounded" />
        </div>
      </div>

      {error && <div className="text-sm text-red-600">{error}</div>}

      {/* Sections tables */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <TableSection title="Top Gainers" rows={sections.top_gainers || []} includeSpark />
        <TableSection title="Top Decliners" rows={sections.top_decliners || []} negative includeSpark />
        <TableSection title="Most Volatile" rows={sections.most_volatile || []} showVolatility includeSpark />
      </div>

      {/* Raw rows preview */}
      <div data-testid="returns-table">
        <h4 className="text-sm font-semibold text-gray-800 mb-2">Evaluated Rows</h4>
        <div className="overflow-auto border rounded">
          {loading && (
            <div className="p-4 space-y-2" data-testid="returns-skeleton">
              <div className="h-5 bg-gray-200 rounded w-1/4 animate-pulse" />
              <div className="h-32 bg-gray-100 rounded animate-pulse" />
            </div>
          )}
          <table className="min-w-full text-sm">
            <thead className="bg-gray-50">
              <tr>
                <Th>Netuid</Th>
                <Th>Return %</Th>
                <Th>Rows</Th>
                <Th>Files</Th>
                <Th>Stdev %</Th>
                <Th>Range %</Th>
              </tr>
            </thead>
            <tbody>
              {rows.length === 0 ? (
                <tr>
                  <Td colSpan={6} className="text-center text-gray-500 py-6">No results.</Td>
                </tr>
              ) : rows.map((r) => (
                <tr key={`row-${r.netuid}`} className="border-t">
                  <Td>{r.netuid}</Td>
                  <Td className={r.return_pct >= 0 ? 'text-green-600' : 'text-red-600'}>{r.return_pct?.toFixed(2)}</Td>
                  <Td>{r.rows_used}</Td>
                  <Td>{r.file_count}</Td>
                  <Td>{r.stdev_pct?.toFixed?.(2) ?? ''}</Td>
                  <Td>{r.range_pct?.toFixed?.(2) ?? ''}</Td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

const Th = ({ children }) => (
  <th className="px-3 py-2 text-left font-medium text-gray-700">{children}</th>
);
const Td = ({ children, className='' }) => (
  <td className={`px-3 py-2 text-gray-800 ${className}`}>{children}</td>
);

function Sparkline({ series = [] }) {
  // series expected 0..100
  if (!series || series.length < 2) return null;
  const w = 80, h = 24;
  const step = w / (series.length - 1);
  const path = series.map((v, i) => `${i===0?'M':'L'} ${i*step} ${h - (v/100)*h}`).join(' ');
  return (
    <svg width={w} height={h} className="ml-2">
      <path d={path} stroke="#4f46e5" strokeWidth="1.5" fill="none" />
    </svg>
  );
}

function TableSection({ title, rows, negative=false, showVolatility=false, includeSpark=false }) {
  return (
    <div className="border rounded">
      <div className="px-3 py-2 bg-gray-50 font-semibold text-gray-800 text-sm">{title}</div>
      <div className="overflow-auto">
        <table className="min-w-full text-sm">
          <thead>
            <tr>
              <Th>Netuid</Th>
              <Th>{negative ? 'Return % (asc)' : 'Return % (desc)'}</Th>
              {showVolatility && (<Th>Volatility (stdev %)</Th>)}
              {includeSpark && (<Th>Trend</Th>)}
              <Th>Rows</Th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr><Td colSpan={showVolatility ? (includeSpark?5:4) : (includeSpark?4:3)}>No data</Td></tr>
            ) : (
              rows.map(r => (
                <tr key={`${title}-${r.netuid}`} className="border-t">
                  <Td>{r.netuid}</Td>
                  <Td className={r.return_pct >= 0 ? 'text-green-600' : 'text-red-600'}>{r.return_pct?.toFixed?.(2)}</Td>
                  {showVolatility && (<Td>{r.stdev_pct?.toFixed?.(2) ?? ''}</Td>)}
                  {includeSpark && (<Td>{r.series ? <Sparkline series={r.series} /> : ''}</Td>)}
                  <Td>{r.rows_used}</Td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
