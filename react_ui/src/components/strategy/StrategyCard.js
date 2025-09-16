import React from 'react';
import SubnetIcon from '../common/SubnetIcon';
import { getSubnetAssetPath, getSubnetDisplayName } from '../../utils/subnetAssets';

const StrategyCard = ({ payload, onUseInChat }) => {
  if (!payload || payload.output_type !== 'strategy_summary') return null;
  const d = payload.data || {};
  const recs = Array.isArray(d.recommendations) ? d.recommendations.slice(0, 5) : [];

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="flex items-center justify-between mb-2">
        <h4 className="text-sm font-semibold text-gray-900">Strategy Summary</h4>
        <span className="text-xs text-gray-500">{d.strategy_id}</span>
      </div>
      <div className="grid grid-cols-3 gap-2 text-xs text-gray-700">
        <div>Type: <span className="font-medium">{d.strategy_type}</span></div>
        <div>Risk: <span className="font-medium">{d.risk_tolerance}</span></div>
        <div>Amount: <span className="font-medium">{d.investment_amount}</span> TAO</div>
      </div>
      {recs.length > 0 && (
        <div className="mt-2">
          <div className="text-xs font-medium text-gray-800 mb-1">Top Recommendations</div>
          <div className="space-y-2">
            {recs.map((r, i) => {
              const subnetId = r.subnet_id || r.netuid;
              return (
                <div key={i} className="flex items-center space-x-2 text-xs text-gray-700 bg-gray-50 p-2 rounded">
                  {subnetId && <SubnetIcon netuid={subnetId} size={16} />}
                  <span className="flex-1">
                    {r.action}: {r.amount ?? ''} 
                    {subnetId && ` → ${getSubnetDisplayName(subnetId)}`}
                    {r.allocation && ` (${r.allocation})`}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
      {onUseInChat && (
        <div className="mt-3">
          <button
            onClick={() => onUseInChat(d.strategy_id)}
            className="px-3 py-1.5 bg-blue-600 text-white rounded text-xs hover:bg-blue-700"
          >
            Use Strategy in Chat
          </button>
        </div>
      )}
    </div>
  );
};

export default StrategyCard;

