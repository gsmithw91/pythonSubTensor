import React from 'react';
import SubnetIcon from '../common/SubnetIcon';
import { getSubnetAssetPath, getSubnetDisplayName } from '../../utils/subnetAssets';

const StrategyBacktestCard = ({ payload }) => {
  if (!payload || payload.output_type !== 'strategy_backtest') return null;
  const perf = payload.data?.performance || {};
  const trades = Array.isArray(payload.data?.trades) ? payload.data.trades.slice(0, 5) : [];
  const chart = payload.data?.chart;

  const fmt = (v) => typeof v === 'number' ? v.toFixed(2) : v ?? '—';

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="flex items-center justify-between mb-2">
        <h4 className="text-sm font-semibold text-gray-900">Backtest Summary</h4>
      </div>
      <div className="grid grid-cols-2 gap-2 text-xs text-gray-700">
        <div>Total Return: <span className="font-medium">{fmt(perf.total_return)}</span></div>
        <div>Sharpe: <span className="font-medium">{fmt(perf.sharpe_ratio)}</span></div>
        <div>Max Drawdown: <span className="font-medium">{fmt(perf.max_drawdown)}</span></div>
        <div>Trades: <span className="font-medium">{trades.length}</span></div>
      </div>
      {chart && (
        <div className="mt-2 text-xs">
          <a href={chart} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline">View Equity Curve</a>
        </div>
      )}
      {trades.length > 0 && (
        <div className="mt-2">
          <div className="text-xs font-medium text-gray-800 mb-1">Recent Trades</div>
          <div className="space-y-1">
            {trades.map((t, i) => {
              const subnetId = t.subnet_id || t.netuid;
              return (
                <div key={i} className="flex items-center space-x-2 text-xs text-gray-700 bg-gray-50 p-2 rounded">
                  {subnetId && <SubnetIcon netuid={subnetId} size={16} />}
                  <span className="flex-1">
                    {t.timestamp || t.date || ''}: {t.action || t.side} @ {t.price ?? t.fill_price}
                    {subnetId && ` (${getSubnetDisplayName(subnetId)})`}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};

export default StrategyBacktestCard;

