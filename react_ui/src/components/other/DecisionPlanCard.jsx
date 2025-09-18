import React from 'react';
import SubnetIcon from '../common/SubnetIcon';

const DecisionPlanCard = ({ payload }) => {
  if (!payload || payload.output_type !== 'decision_plan') return null;
  const d = payload.data || {};
  const s = d.summary || {};
  const actions = Array.isArray(d.actions) ? d.actions.slice(0, 6) : [];

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="flex items-center justify-between mb-2">
        <h4 className="text-sm font-semibold text-gray-900">Decision Plan</h4>
        <span className="text-xs text-gray-500">{d.decision_id}</span>
      </div>
      <div className="grid grid-cols-3 gap-2 text-xs text-gray-700">
        <div>Immediate: <span className="font-medium">{s.immediate_actions ?? 0}</span></div>
        <div>Scheduled: <span className="font-medium">{s.scheduled_actions ?? 0}</span></div>
        <div>Total TAO: <span className="font-medium">{s.total_tao_to_stake ?? 0}</span></div>
      </div>
      {actions.length > 0 && (
        <div className="mt-2">
          <div className="text-xs font-medium text-gray-800 mb-1">Actions (first {actions.length})</div>
          <div className="space-y-1">
            {actions.map((a, i) => (
              <div key={i} className="flex items-center text-xs text-gray-700">
                <SubnetIcon netuid={a.subnet_id} size={18} className="mr-2" />
                <span>{a.action_type} subnet {a.subnet_id} amount {a.amount_tao}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default DecisionPlanCard;
