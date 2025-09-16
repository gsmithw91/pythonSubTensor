import React, { useEffect, useState } from 'react';
import { TrendingUp, TrendingDown, Activity, RefreshCw } from 'lucide-react';
import SubnetIcon from '../common/SubnetIcon';
import { getSubnetAsset } from '../../utils/subnetAssets';
import { buildBackendUrl } from '../../utils/backendBase';

const Section = ({ title, items = [], icon: Icon, color = 'text-gray-700' }) => (
  <div>
    <div className="flex items-center mb-2">
      {Icon && <Icon className={`w-4 h-4 mr-2 ${color}`} />}
      <h4 className="text-sm font-semibold text-gray-800">{title}</h4>
    </div>
    {items.length === 0 ? (
      <p className="text-xs text-gray-500">No data</p>
    ) : (
      <div className="space-y-2">
        {items.slice(0, 10).map((r) => (
          <div key={`${title}-${r.netuid}`} className="flex items-center justify-between p-2 bg-gray-50 rounded">
            <div className="flex items-center space-x-2">
              <SubnetIcon netuid={r.netuid} size={20} />
              <div>
                <span className="text-sm font-medium text-gray-900">Subnet {r.netuid}</span>
                <div className="text-xs text-gray-500">Subnet {r.netuid}</div>
              </div>
            </div>
            <span className={`text-sm font-semibold ${r.return_pct >= 0 ? 'text-green-600' : 'text-red-600'}`}>
              {r.return_pct >= 0 ? '+' : ''}{r.return_pct?.toFixed(2)}%
            </span>
          </div>
        ))}
      </div>
    )}
  </div>
);

export default function ReturnsSummaryCard({ orchestratorApi }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [data, setData] = useState(null);
  const [params, setParams] = useState(() => {
    try {
      const saved = localStorage.getItem('returns_params');
      if (saved) return JSON.parse(saved);
    } catch {}
    return { scope: 'staked', timeframe: '1h', res_hint: '1m', mode: 'all', top_n: 10 };
  });

  const fetchData = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await orchestratorApi.getReturnsSummary(params);
      if (!res.success) throw new Error(res.error || 'Failed');
      setData(res.result?.summary || res.result || res);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); // eslint-disable-next-line
  }, []);

  // Persist preferences when params change
  useEffect(() => {
    try { localStorage.setItem('returns_params', JSON.stringify(params)); } catch {}
  }, [params]);

  const sections = data?.summary?.sections || data?.sections || {};
  return (
    <div className="bg-white rounded-lg shadow-lg p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold text-gray-900">Returns Summary (1h)</h3>
        <button onClick={fetchData} className="p-1 rounded hover:bg-gray-100" title="Refresh">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>
      {/* Quick controls */}
      <div className="flex flex-wrap gap-2 mb-3 text-sm">
        <select value={params.scope} onChange={e => setParams(p => ({...p, scope: e.target.value}))} className="border px-2 py-1 rounded">
          <option value="staked">staked</option>
          <option value="all">all</option>
        </select>
        <select value={params.timeframe} onChange={e => setParams(p => ({...p, timeframe: e.target.value}))} className="border px-2 py-1 rounded">
          <option value="30m">30m</option>
          <option value="1h">1h</option>
          <option value="4h">4h</option>
          <option value="1d">1d</option>
        </select>
        <select value={params.res_hint} onChange={e => setParams(p => ({...p, res_hint: e.target.value}))} className="border px-2 py-1 rounded">
          <option value="1m">1m</option>
          <option value="5m">5m</option>
          <option value="15m">15m</option>
          <option value="1h">1h</option>
        </select>
        <select value={params.mode} onChange={e => setParams(p => ({...p, mode: e.target.value}))} className="border px-2 py-1 rounded">
          <option value="all">all</option>
          <option value="gainers">gainers</option>
          <option value="decliners">decliners</option>
          <option value="volatility">volatility</option>
        </select>
        <button
          onClick={fetchData}
          className="px-2 py-1 bg-blue-600 text-white rounded hover:bg-blue-700"
        >Apply</button>
      </div>
      {error && <p className="text-sm text-red-600 mb-2">{error}</p>}
      {loading && !data ? (
        <div className="text-sm text-gray-500">Loading...</div>
      ) : (
        <div className="grid grid-cols-1 gap-4">
          <Section title="Top Gainers" icon={TrendingUp} color="text-green-600" items={sections.top_gainers || []} />
          <Section title="Top Decliners" icon={TrendingDown} color="text-red-600" items={sections.top_decliners || []} />
          <Section title="Most Volatile" icon={Activity} color="text-purple-600" items={sections.most_volatile || []} />
        </div>
      )}
      <div className="mt-3 text-right">
        <a
          className="text-xs text-blue-600 hover:underline"
          href={buildBackendUrl('/returns')}
          target="_blank" rel="noreferrer"
        >
          Open returns explorer
        </a>
      </div>
    </div>
  );
}
