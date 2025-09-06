import React from 'react';

const StrategyListPanel = ({ payload, onUseInChat }) => {
  if (!payload || payload.output_type !== 'strategy_list') return null;
  const strategies = payload.data?.strategies || [];

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="flex items-center justify-between mb-2">
        <h4 className="text-sm font-semibold text-gray-900">Strategies</h4>
        <span className="text-xs text-gray-500">{strategies.length}</span>
      </div>
      <div className="space-y-2 max-h-64 overflow-auto pr-1">
        {strategies.length === 0 && (
          <div className="text-xs text-gray-500">No strategies found.</div>
        )}
        {strategies.map((s, idx) => (
          <div key={idx} className="border rounded p-2 text-xs flex items-center justify-between">
            <div>
              <div className="font-medium text-gray-900">{s.strategy_type} ({s.risk_tolerance})</div>
              <div className="text-gray-600">{s.strategy_id}</div>
            </div>
            {onUseInChat && s.file_path && (
              <button
                onClick={() => onUseInChat(s.file_path)}
                className="px-2 py-1 bg-indigo-600 text-white rounded hover:bg-indigo-700"
              >Use</button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

export default StrategyListPanel;

