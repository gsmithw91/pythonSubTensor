import React from 'react';

const StrategyTrackingCard = ({ payload }) => {
  if (!payload || payload.output_type !== 'strategy_tracking') return null;
  const rep = payload.data || {};
  const cm = rep.current_metrics || {};

  const fmt = (v) => typeof v === 'number' ? v.toFixed(2) : v ?? '—';

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="flex items-center justify-between mb-2">
        <h4 className="text-sm font-semibold text-gray-900">Strategy Tracking</h4>
        <span className="text-xs text-gray-500">{rep.strategy_id}</span>
      </div>
      <div className="grid grid-cols-2 gap-2 text-xs text-gray-700">
        <div>Total Return: <span className="font-medium">{fmt(cm.total_return)}</span></div>
        <div>Current Value: <span className="font-medium">{fmt(cm.current_value)}</span></div>
        <div>Risk Score: <span className="font-medium">{fmt(cm.risk_score)}</span></div>
      </div>
      {rep.recommendations && rep.recommendations.length > 0 && (
        <div className="mt-2 text-xs text-gray-700">
          <div className="font-medium text-gray-800 mb-1">Recommendations</div>
          <ul className="list-disc pl-5 space-y-1">
            {rep.recommendations.slice(0,3).map((r, i) => (
              <li key={i}>{typeof r === 'string' ? r : JSON.stringify(r)}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};

export default StrategyTrackingCard;

