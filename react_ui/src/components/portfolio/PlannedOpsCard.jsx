import React from 'react';

const PlannedOpsCard = ({ workflow }) => {
  const sc = workflow?.shared_context || {};
  const preview = sc.ui_batch_preview || null;
  const ops = preview?.operations || sc.batch_operations || [];
  const total = preview?.total_tao ?? (ops || []).reduce((s, o) => s + (parseFloat(o.amount || o.amount_tao || 0) || 0), 0);
  const why = preview?.why_chosen || [];

  if (!ops || ops.length === 0) {
    return (
      <div className="border rounded-lg p-4 bg-white">
        <h3 className="text-lg font-semibold text-gray-900">Planned Operations</h3>
        <p className="text-sm text-gray-600 mt-2">No planned operations</p>
      </div>
    );
  }

  return (
    <div className="border rounded-lg p-4 bg-white">
      <h3 className="text-lg font-semibold text-gray-900">Planned Operations</h3>
      <div className="text-sm text-gray-700 mt-1">Total planned: {total?.toFixed(6)} TAO</div>
      <div className="overflow-x-auto mt-3">
        <table className="min-w-full text-sm">
          <thead>
            <tr className="text-left text-gray-600 border-b">
              <th className="py-2 pr-4">Netuid</th>
              <th className="py-2 pr-4">Amount (TAO)</th>
              <th className="py-2">Source</th>
            </tr>
          </thead>
          <tbody>
            {ops.map((o, idx) => (
              <tr key={idx} className="border-b last:border-0">
                <td className="py-2 pr-4">{o.netuid || o.netUid || '-'}</td>
                <td className="py-2 pr-4">{(o.amount_tao ?? o.amount)?.toFixed ? (o.amount_tao ?? o.amount).toFixed(6) : o.amount_tao ?? o.amount}</td>
                <td className="py-2">{o.source || '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {why && why.length > 0 && (
        <div className="mt-3">
          <h4 className="text-sm font-semibold text-gray-800">Why Chosen</h4>
          <ul className="list-disc pl-5 text-sm text-gray-700">
            {why.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};

export default PlannedOpsCard;

