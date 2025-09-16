import React from 'react';

// state: 'online' | 'reconnecting' | 'offline'
// attempt: number (only relevant when reconnecting)
const ConnectivityBadge = ({ state = 'offline', attempt = 0 }) => {
  const classesByState = {
    online: {
      wrap: 'bg-green-100 text-green-700',
      dot: 'bg-green-500',
      label: 'Live'
    },
    reconnecting: {
      wrap: 'bg-yellow-100 text-yellow-700',
      dot: 'bg-yellow-500 animate-pulse',
      label: `Reconnecting${attempt ? ` (try ${attempt})` : ''}`
    },
    offline: {
      wrap: 'bg-red-100 text-red-700',
      dot: 'bg-red-500',
      label: 'Offline'
    }
  };

  const cfg = classesByState[state] || classesByState.offline;

  return (
    <div className={`flex items-center space-x-2 px-3 py-1 rounded-full text-sm ${cfg.wrap}`} data-testid="status-badge">
      <div className={`w-2 h-2 rounded-full ${cfg.dot}`}></div>
      <span>{cfg.label}</span>
    </div>
  );
};

export default ConnectivityBadge;
