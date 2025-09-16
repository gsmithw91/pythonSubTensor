import React from 'react';

const StakeExecutionResultsCard = ({ workflow }) => {
  // Try shared_context first, then last stake_agent result
  const sc = workflow?.shared_context || {};
  const ui = sc.ui_execution_summary || workflow?.stake_agent_results?.data?.ui_execution_summary || null;

  if (!ui) {
    return (
      <div className="border rounded-lg p-4 bg-white">
        <h3 className="text-lg font-semibold text-gray-900">Stake Execution Results</h3>
        <p className="text-sm text-gray-600 mt-2">No execution summary available yet</p>
      </div>
    );
  }

  return (
    <div className="border rounded-lg p-4 bg-white">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">Stake Execution Results</h3>
        <div className="text-sm bg-blue-50 text-blue-800 px-2 py-1 rounded">
          Staked {Number(ui.total_staked_tao || 0).toFixed(6)} TAO • {ui.successful}/{ui.operation_count}
        </div>
      </div>
      <div className="overflow-x-auto mt-3">
        <table className="min-w-full text-sm">
          <thead>
            <tr className="text-left text-gray-600 border-b">
              <th className="py-2 pr-4">Netuid</th>
              <th className="py-2 pr-4">Amount (TAO)</th>
              <th className="py-2 pr-4">Success</th>
              <th className="py-2">Failures</th>
            </tr>
          </thead>
          <tbody>
            {(ui.per_subnet || []).map((row, idx) => (
              <tr key={idx} className="border-b last:border-0">
                <td className="py-2 pr-4">{row.netuid}</td>
                <td className="py-2 pr-4">{Number(row.amount_tao || 0).toFixed(6)}</td>
                <td className="py-2 pr-4">{row.success_count || 0}</td>
                <td className="py-2">{row.failure_count || 0}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default StakeExecutionResultsCard;

