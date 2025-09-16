import React from 'react';

export default function ConnectivityBadge({ state = 'offline', attempt = 0 }) {
  const colorMap = {
    online: 'bg-green-100 text-green-700',
    reconnecting: 'bg-amber-100 text-amber-700',
    offline: 'bg-red-100 text-red-700'
  };
  const dotMap = {
    online: 'bg-green-500',
    reconnecting: 'bg-amber-500',
    offline: 'bg-red-500'
  };
  const labelMap = {
    online: 'Live',
    reconnecting: `Reconnecting${attempt ? ` (${attempt})` : ''}`,
    offline: 'Offline'
  };

  const cls = colorMap[state] || colorMap.offline;
  const dot = dotMap[state] || dotMap.offline;
  const label = labelMap[state] || labelMap.offline;

  return (
    <div className={`flex items-center space-x-2 px-3 py-1 rounded-full text-sm ${cls}`} data-testid="connectivity-badge">
      <div className={`w-2 h-2 rounded-full ${dot}`}></div>
      <span>{label}</span>
    </div>
  );
}

