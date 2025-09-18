import React from 'react';

const AutomationForm = ({ onRun }) => {
  const [amount, setAmount] = React.useState('1.4');
  const [timeframe, setTimeframe] = React.useState('24h');
  const [res, setRes] = React.useState('5m');
  const [topN, setTopN] = React.useState('5');
  const [netuids, setNetuids] = React.useState('');
  const [strategyType, setStrategyType] = React.useState('balanced');
  const [riskTolerance, setRiskTolerance] = React.useState('moderate');
  const [running, setRunning] = React.useState(false);

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <div>
          <label className="text-xs text-gray-600">Amount (TAO)</label>
          <input 
            className="w-full border rounded px-2 py-1" 
            value={amount} 
            onChange={(e) => setAmount(e.target.value)} 
          />
        </div>
        <div>
          <label className="text-xs text-gray-600">Timeframe</label>
          <input 
            className="w-full border rounded px-2 py-1" 
            value={timeframe} 
            onChange={(e) => setTimeframe(e.target.value)} 
            placeholder="e.g., 24h or 7d" 
          />
        </div>
        <div>
          <label className="text-xs text-gray-600">Resolution</label>
          <select 
            className="w-full border rounded px-2 py-1" 
            value={res} 
            onChange={(e) => setRes(e.target.value)}
          >
            <option>1m</option>
            <option>5m</option>
            <option>15m</option>
          </select>
        </div>
        <div>
          <label className="text-xs text-gray-600">Top N</label>
          <input 
            className="w-full border rounded px-2 py-1" 
            value={topN} 
            onChange={(e) => setTopN(e.target.value)} 
          />
        </div>
        <div className="md:col-span-2">
          <label className="text-xs text-gray-600">Netuids (optional CSV)</label>
          <input 
            className="w-full border rounded px-2 py-1" 
            value={netuids} 
            onChange={(e) => setNetuids(e.target.value)} 
            placeholder="e.g., 18,36,62,83,93" 
          />
        </div>
        <div>
          <label className="text-xs text-gray-600">Strategy Type</label>
          <select 
            className="w-full border rounded px-2 py-1" 
            value={strategyType} 
            onChange={(e) => setStrategyType(e.target.value)}
          >
            <option>balanced</option>
            <option>conservative</option>
            <option>aggressive</option>
            <option>momentum</option>
          </select>
        </div>
        <div>
          <label className="text-xs text-gray-600">Risk Tolerance</label>
          <select 
            className="w-full border rounded px-2 py-1" 
            value={riskTolerance} 
            onChange={(e) => setRiskTolerance(e.target.value)}
          >
            <option>low</option>
            <option>moderate</option>
            <option>high</option>
          </select>
        </div>
      </div>
      <div className="pt-2">
        <button
          onClick={async () => { 
            if (running) return; 
            setRunning(true); 
            try { 
              await onRun({ 
                amount, 
                timeframe, 
                res, 
                top_n: topN, 
                netuids, 
                strategy_type: strategyType, 
                risk_tolerance: riskTolerance 
              }); 
            } finally { 
              setRunning(false); 
            } 
          }}
          className={`px-4 py-2 rounded text-white ${
            running ? 'bg-gray-400' : 'bg-blue-600 hover:bg-blue-700'
          }`}
          disabled={running}
        >
          {running ? 'Running…' : 'Run Automation'}
        </button>
      </div>
    </div>
  );
};

export default AutomationForm;
