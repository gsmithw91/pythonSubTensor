import React, { useEffect, useState } from 'react';
import { TrendingUp, Play, BarChart3, Target, Download, Plus, Eye, Edit, Trash2 } from 'lucide-react';
import SubnetIcon from '../common/SubnetIcon';
import { getSubnetDisplayName } from '../../utils/subnetAssets';
import { backendRoutesApi } from '../../services';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';

const StrategyDashboard = ({ onUseInChat, onQuickEditInChat }) => {
  const logger = useComponentLogger('StrategyDashboard');
  
  // Strategy management state
  const [strategies, setStrategies] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  
  // Generation state
  const [genLoading, setGenLoading] = useState(false);
  const [genMsg, setGenMsg] = useState('');
  const [genType, setGenType] = useState('balanced');
  
  // Backtest state
  const [backtests, setBacktests] = useState([]);
  const [backtestLoading, setBacktestLoading] = useState(false);
  const [backtestParams, setBacktestParams] = useState({
    netuids: '18,36,62',
    hours: 24,
    resolution: '1h',
    strategy: 'equal_weight'
  });
  
  // Leaderboard state
  const [leaderboard, setLeaderboard] = useState([]);
  const [leaderboardLoading, setLeaderboardLoading] = useState(false);
  
  // Preview modal state
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewData, setPreviewData] = useState(null);
  const [previewTitle, setPreviewTitle] = useState('');
  const [previewLoading, setPreviewLoading] = useState(false);

  const strategyTypes = ['balanced', 'conservative', 'aggressive', 'momentum', 'value', 'growth'];
  const resolutions = ['5m', '15m', '1h', '4h', '1d'];

  // Load strategies
  const loadStrategies = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await orchestratorApi.listStrategies();
      if (res && res.result && res.result.success) {
        setStrategies(res.result.strategies || []);
      } else {
        setError(res?.error || 'Failed to load strategies');
      }
    } catch (e) {
      logger.error('Failed to list strategies', e);
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  // Load backtests
  const loadBacktests = async () => {
    setBacktestLoading(true);
    try {
      const res = await orchestratorApi.getRecentBacktests({ limit: 10 });
      if (res && res.success) {
        setBacktests(res.rows || []);
      }
    } catch (e) {
      logger.error('Failed to load backtests', e);
    } finally {
      setBacktestLoading(false);
    }
  };

  // Load leaderboard
  const loadLeaderboard = async () => {
    setLeaderboardLoading(true);
    try {
      const res = await backendRoutesApi.getTradingAdvice();
      if (res && res.success) {
        setLeaderboard(res.data.leaderboard || []);
      }
    } catch (e) {
      logger.error('Failed to load leaderboard', e);
    } finally {
      setLeaderboardLoading(false);
    }
  };

  useEffect(() => {
    loadStrategies();
    loadBacktests();
    loadLeaderboard();
  }, []);

  // Generate new strategy
  const generateStrategy = async () => {
    setGenLoading(true);
    setGenMsg('');
    try {
      logger.userInteraction('click_generate', 'button', { type: genType });
      const res = await orchestratorApi.generateStrategy({ strategy_type: genType });
      if (res && res.result && res.result.strategy_file) {
        setGenMsg(`Generated: ${res.result.strategy_file}`);
        await loadStrategies();
      } else if (res && res.error) {
        setGenMsg(`Error: ${res.error}`);
      } else {
        setGenMsg('Generation completed');
      }
    } catch (e) {
      logger.error('Failed to generate strategy', e);
      setGenMsg(`Error: ${e.message}`);
    } finally {
      setGenLoading(false);
    }
  };

  // Run backtest
  const runBacktest = async () => {
    setBacktestLoading(true);
    try {
      const ids = backtestParams.netuids.split(',').map(s => parseInt(s.trim(), 10)).filter(x => Number.isFinite(x));
      const res = await orchestratorApi.runBacktest({
        netuids: ids,
        hours_from_end: Number(backtestParams.hours) || 24,
        res: backtestParams.resolution,
        strategy_name: backtestParams.strategy
      });
      if (res && res.success) {
        await loadBacktests();
      }
    } catch (e) {
      logger.error('Failed to run backtest', e);
    } finally {
      setBacktestLoading(false);
    }
  };

  // Preview strategy
  const previewStrategy = async (strategy) => {
    setPreviewOpen(true);
    setPreviewTitle(strategy.name || strategy.file_path);
    setPreviewLoading(true);
    setPreviewData(null);
    
    try {
      const res = await orchestratorApi.previewStrategy({ file_path: strategy.file_path });
      if (res && res.result) {
        setPreviewData(res.result);
      }
    } catch (e) {
      logger.error('Failed to preview strategy', e);
    } finally {
      setPreviewLoading(false);
    }
  };

  // Delete strategy
  const deleteStrategy = async (strategy) => {
    if (!window.confirm(`Delete strategy "${strategy.name || strategy.file_path}"?`)) return;
    
    try {
      const res = await orchestratorApi.deleteStrategy({ file_path: strategy.file_path });
      if (res && res.result && res.result.success) {
        await loadStrategies();
      }
    } catch (e) {
      logger.error('Failed to delete strategy', e);
    }
  };

  const formatPerformance = (value) => {
    if (typeof value !== 'number') return 'N/A';
    const formatted = (value * 100).toFixed(2);
    return `${formatted >= 0 ? '+' : ''}${formatted}%`;
  };

  const getPerformanceColor = (value) => {
    if (typeof value !== 'number') return 'text-gray-500';
    return value >= 0 ? 'text-green-600' : 'text-red-600';
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <TrendingUp className="w-6 h-6 text-blue-600" />
            <h2 className="text-xl font-semibold text-gray-900">Strategy Dashboard</h2>
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
              {strategies.length} strategies
            </span>
          </div>
        </div>
      </div>

      {/* Strategy Generation */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-medium text-gray-900 flex items-center">
            <Plus className="w-5 h-5 mr-2" />
            Generate New Strategy
          </h3>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Strategy Type</label>
            <select
              className="w-full border border-gray-300 rounded px-3 py-2"
              value={genType}
              onChange={e => setGenType(e.target.value)}
            >
              {strategyTypes.map(type => (
                <option key={type} value={type}>{type.charAt(0).toUpperCase() + type.slice(1)}</option>
              ))}
            </select>
          </div>
          <div className="flex items-end">
            <button
              onClick={generateStrategy}
              disabled={genLoading}
              className="w-full px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 disabled:opacity-50"
            >
              {genLoading ? 'Generating...' : 'Generate Strategy'}
            </button>
          </div>
          <div className="flex items-center">
            {genMsg && (
              <span className="text-sm text-gray-600">{genMsg}</span>
            )}
          </div>
        </div>
      </div>

      {/* Strategy List */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-4 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900">Available Strategies</h3>
        </div>
        <div className="max-h-96 overflow-y-auto">
          {loading ? (
            <div className="p-4 text-center text-gray-500">Loading strategies...</div>
          ) : error ? (
            <div className="p-4 text-center text-red-600">{error}</div>
          ) : strategies.length === 0 ? (
            <div className="p-4 text-center text-gray-500">No strategies found</div>
          ) : (
            <div className="divide-y divide-gray-200">
              {strategies.map((strategy, index) => (
                <div key={index} className="p-4 hover:bg-gray-50">
                  <div className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="flex items-center space-x-2 mb-1">
                        <span className="font-medium text-gray-900">
                          {strategy.name || strategy.file_path?.split('/').pop()}
                        </span>
                        {strategy.strategy_type && (
                          <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-800">
                            {strategy.strategy_type}
                          </span>
                        )}
                      </div>
                      <div className="flex items-center space-x-4 text-sm text-gray-600">
                        <span>Created: {new Date(strategy.created_at || Date.now()).toLocaleDateString()}</span>
                        {strategy.performance && (
                          <span className={getPerformanceColor(strategy.performance)}>
                            Performance: {formatPerformance(strategy.performance)}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center space-x-2">
                      <button
                        onClick={() => previewStrategy(strategy)}
                        className="p-1 text-blue-600 hover:bg-blue-50 rounded"
                        title="Preview"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      {onUseInChat && (
                        <button
                          onClick={() => onUseInChat(strategy.file_path)}
                          className="p-1 text-green-600 hover:bg-green-50 rounded"
                          title="Use in Chat"
                        >
                          <Play className="w-4 h-4" />
                        </button>
                      )}
                      {onQuickEditInChat && (
                        <button
                          onClick={() => onQuickEditInChat(strategy.file_path, 'modify this strategy')}
                          className="p-1 text-yellow-600 hover:bg-yellow-50 rounded"
                          title="Quick Edit"
                        >
                          <Edit className="w-4 h-4" />
                        </button>
                      )}
                      <button
                        onClick={() => deleteStrategy(strategy)}
                        className="p-1 text-red-600 hover:bg-red-50 rounded"
                        title="Delete"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Backtest Section */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-4 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900 flex items-center">
            <BarChart3 className="w-5 h-5 mr-2" />
            Backtesting
          </h3>
        </div>
        
        {/* Backtest Controls */}
        <div className="p-4 border-b border-gray-200 bg-gray-50">
          <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Netuids</label>
              <input
                className="w-full border border-gray-300 rounded px-3 py-2"
                value={backtestParams.netuids}
                onChange={e => setBacktestParams({...backtestParams, netuids: e.target.value})}
                placeholder="18,36,62"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Hours</label>
              <input
                type="number"
                className="w-full border border-gray-300 rounded px-3 py-2"
                value={backtestParams.hours}
                onChange={e => setBacktestParams({...backtestParams, hours: Number(e.target.value)})}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Resolution</label>
              <select
                className="w-full border border-gray-300 rounded px-3 py-2"
                value={backtestParams.resolution}
                onChange={e => setBacktestParams({...backtestParams, resolution: e.target.value})}
              >
                {resolutions.map(res => (
                  <option key={res} value={res}>{res}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Strategy</label>
              <input
                className="w-full border border-gray-300 rounded px-3 py-2"
                value={backtestParams.strategy}
                onChange={e => setBacktestParams({...backtestParams, strategy: e.target.value})}
                placeholder="equal_weight"
              />
            </div>
            <div className="flex items-end">
              <button
                onClick={runBacktest}
                disabled={backtestLoading}
                className="w-full px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700 disabled:opacity-50"
              >
                {backtestLoading ? 'Running...' : 'Run Backtest'}
              </button>
            </div>
          </div>
        </div>

        {/* Recent Backtests */}
        <div className="max-h-64 overflow-y-auto">
          {backtests.length === 0 ? (
            <div className="p-4 text-center text-gray-500">No backtests found</div>
          ) : (
            <div className="divide-y divide-gray-200">
              {backtests.map((backtest, index) => (
                <div key={index} className="p-4 hover:bg-gray-50">
                  <div className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="flex items-center space-x-2 mb-1">
                        <span className="font-medium text-gray-900">{backtest.strategy_name}</span>
                        <span className="text-sm text-gray-500">
                          {backtest.netuids?.join(', ')} • {backtest.hours}h • {backtest.resolution}
                        </span>
                      </div>
                      <div className="flex items-center space-x-4 text-sm text-gray-600">
                        <span>Run: {new Date(backtest.created_at).toLocaleString()}</span>
                        {backtest.total_return && (
                          <span className={getPerformanceColor(backtest.total_return)}>
                            Return: {formatPerformance(backtest.total_return)}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Strategy Leaderboard */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-4 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900 flex items-center">
            <Target className="w-5 h-5 mr-2" />
            Strategy Leaderboard
          </h3>
        </div>
        <div className="max-h-64 overflow-y-auto">
          {leaderboardLoading ? (
            <div className="p-4 text-center text-gray-500">Loading leaderboard...</div>
          ) : leaderboard.length === 0 ? (
            <div className="p-4 text-center text-gray-500">No leaderboard data available</div>
          ) : (
            <div className="divide-y divide-gray-200">
              {leaderboard.slice(0, 10).map((entry, index) => (
                <div key={index} className="p-4 hover:bg-gray-50">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center space-x-3">
                      <span className="flex items-center justify-center w-6 h-6 rounded-full bg-gray-100 text-sm font-medium text-gray-600">
                        {index + 1}
                      </span>
                      <div>
                        <div className="font-medium text-gray-900">{entry.strategy_name}</div>
                        <div className="text-sm text-gray-500">{entry.description}</div>
                      </div>
                    </div>
                    <div className="text-right">
                      <div className={`font-medium ${getPerformanceColor(entry.performance)}`}>
                        {formatPerformance(entry.performance)}
                      </div>
                      <div className="text-sm text-gray-500">{entry.period}</div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Preview Modal */}
      {previewOpen && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-lg max-w-4xl max-h-[80vh] w-full mx-4">
            <div className="p-4 border-b border-gray-200 flex items-center justify-between">
              <h3 className="text-lg font-medium text-gray-900">{previewTitle}</h3>
              <button
                onClick={() => setPreviewOpen(false)}
                className="text-gray-400 hover:text-gray-600"
              >
                ×
              </button>
            </div>
            <div className="p-4 overflow-y-auto max-h-96">
              {previewLoading ? (
                <div className="text-center text-gray-500">Loading preview...</div>
              ) : previewData ? (
                <pre className="text-sm text-gray-700 whitespace-pre-wrap">
                  {JSON.stringify(previewData, null, 2)}
                </pre>
              ) : (
                <div className="text-center text-gray-500">No preview data available</div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default StrategyDashboard;
