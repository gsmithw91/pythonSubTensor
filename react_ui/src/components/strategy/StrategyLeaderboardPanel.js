import React, { useEffect, useState } from 'react';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';

export default function StrategyLeaderboardPanel() {
  const logger = useComponentLogger('StrategyLeaderboardPanel');
  const [rows, setRows] = useState([]);
  const [sortBy, setSortBy] = useState('sharpe_ratio');
  const [topN, setTopN] = useState(20);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const load = async () => {
    setLoading(true);
    setError('');
    try {
      logger.apiCall('/api/leaderboard/latest', 'GET', { sort_by: sortBy, top_n: topN });
      const res = await orchestratorApi.getLeaderboard({ sort_by: sortBy, top_n: topN });
      if (res && res.success) {
        const lb = res.leaderboard || res;
        setRows((lb.rows || lb.data?.rows || []));
        logger.apiResponse('/api/leaderboard/latest', true, res, 0);
      } else {
        setError(res.error || 'Failed to load leaderboard');
        logger.apiResponse('/api/leaderboard/latest', false, res, 0);
      }
    } catch (e) {
      setError(String(e));
      logger.error('Failed to load leaderboard', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [sortBy, topN]);

  return (
    <div className="bg-white rounded-lg shadow p-4 space-y-3" data-testid="panel-leaderboard">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900" data-testid="title-leaderboard">Strategy Leaderboard</h3>
        <div className="flex items-center gap-2">
          <label className="text-sm text-gray-600">Sort by</label>
          <select className="border rounded px-2 py-1" value={sortBy} onChange={e => { setSortBy(e.target.value); logger.userInteraction('change','sort_by',{value:e.target.value}); }}>
            <option value="sharpe_ratio">Sharpe</option>
            <option value="total_return">Total Return</option>
            <option value="max_drawdown">Max Drawdown</option>
          </select>
          <label className="text-sm text-gray-600">Top</label>
          <select className="border rounded px-2 py-1" value={topN} onChange={e => { const v=parseInt(e.target.value,10); setTopN(v); logger.userInteraction('change','top_n',{value:v}); }}>
            {[10,20,50,100].map(n => <option key={n} value={n}>{n}</option>)}
          </select>
          <button onClick={() => { logger.userInteraction('click','reload'); load(); }} className="px-3 py-1 rounded bg-gray-100 hover:bg-gray-200" data-testid="leaderboard-reload">Reload</button>
        </div>
      </div>

      {loading ? (
        <div className="space-y-2" data-testid="leaderboard-skeleton">
          <div className="h-5 bg-gray-200 rounded w-1/3 animate-pulse" />
          <div className="h-40 bg-gray-100 rounded animate-pulse" />
        </div>
      ) : error ? (
        <div className="text-red-600">{error}</div>
      ) : (
        <div className="max-h-96 overflow-auto border rounded" data-testid="leaderboard-table">
          <table className="min-w-full text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="text-left px-2 py-1">Strategy</th>
                <th className="text-left px-2 py-1">Sharpe</th>
                <th className="text-left px-2 py-1">Return</th>
                <th className="text-left px-2 py-1">Drawdown</th>
                <th className="text-left px-2 py-1">Win Rate</th>
                <th className="text-left px-2 py-1">Trades</th>
                <th className="text-left px-2 py-1">Last Run</th>
              </tr>
            </thead>
            <tbody>
              {(rows || []).length === 0 ? (
                <tr>
                  <td className="px-2 py-6 text-center text-gray-500" colSpan={7}>No strategies found.</td>
                </tr>
              ) : (rows || []).map((r, i) => (
                <tr key={i} className="odd:bg-white even:bg-gray-50">
                  <td className="px-2 py-1">{r.strategy_id || r.backtest_id || '-'}</td>
                  <td className="px-2 py-1">{r.sharpe_ratio?.toFixed ? r.sharpe_ratio.toFixed(2) : r.sharpe_ratio}</td>
                  <td className="px-2 py-1">{r.total_return?.toFixed ? (r.total_return*100).toFixed(1)+'%' : r.total_return}</td>
                  <td className="px-2 py-1">{r.max_drawdown?.toFixed ? (r.max_drawdown*100).toFixed(1)+'%' : r.max_drawdown}</td>
                  <td className="px-2 py-1">{r.win_rate?.toFixed ? r.win_rate.toFixed(1)+'%' : r.win_rate}</td>
                  <td className="px-2 py-1">{r.total_trades ?? '-'}</td>
                  <td className="px-2 py-1">{(r.timestamp || '').toString().replace('T',' ').split('.')[0]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
