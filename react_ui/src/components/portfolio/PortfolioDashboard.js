import React, { useState, useEffect } from 'react';
import { 
  TrendingUp, 
  TrendingDown, 
  DollarSign, 
  PieChart, 
  Activity,
  AlertTriangle,
  Target,
  Zap,
  BarChart3,
  RefreshCw
} from 'lucide-react';
import './PortfolioDashboard.css';
import RebalancePanel from './RebalancePanel';
import logger from '../../utils/logger';
import SubnetIcon from '../common/SubnetIcon';
import SubnetGrid from '../subnets/SubnetGrid';
import { getSubnetDisplayName, getSubnetDescription, refreshSubnetNameMap, getSubnetAssetPath } from '../../utils/subnetAssets';

const Logger = new logger('PortfolioDashboard');

const PortfolioDashboard = ({ orchestratorApi }) => {
  const [portfolioData, setPortfolioData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [availableSnapshots, setAvailableSnapshots] = useState([]);
  const [selectedSnapshot, setSelectedSnapshot] = useState('latest');
  const [snapshotInfo, setSnapshotInfo] = useState(null);
  const [rebalanceInfo, setRebalanceInfo] = useState(null);
  const [usingLiveData, setUsingLiveData] = useState(false);
  const [rebalancing, setRebalancing] = useState(false);
  const [missingAssets, setMissingAssets] = useState([]);

  // Normalize a subnet identifier from various possible payload shapes
  const getPositionSubnetId = (position, index) => {
    const cand = position?.subnet_id ?? position?.netuid ?? position?.subnetId ?? (index != null ? index + 1 : undefined);
    if (cand == null) return undefined;
    const n = typeof cand === 'string' ? parseInt(cand, 10) : cand;
    return Number.isFinite(n) ? n : undefined;
  };

  useEffect(() => {
    Logger.componentDidMount('PortfolioDashboard');
    // Attempt to refresh subnet names from backend registry (best-effort)
    refreshSubnetNameMap().catch(() => {});
    fetchAvailableSnapshots();
    fetchPortfolioData();
  }, []);

  const fetchAvailableSnapshots = async () => {
    try {
      Logger.apiCall('/api/portfolio/snapshots', 'GET', { timestamp: Date.now() });
      const res = await orchestratorApi.getPortfolioSnapshots();
      if (res && res.success) {
        setAvailableSnapshots(res.snapshots || []);
        Logger.apiResponse('/api/portfolio/snapshots', true, {
          count: res.snapshots?.length || 0,
          latest: res.latest?.filename
        }, 0);
      } else {
        throw new Error(res?.error || 'Failed to fetch snapshots');
      }
    } catch (err) {
      Logger.apiResponse('/api/portfolio/snapshots', false, { error: err.message }, 0);
      Logger.warn('Could not fetch available snapshots', { error: err.message });
    }
  };

  const fetchPortfolioData = async (snapshotFilename = null) => {
    setIsLoading(true);
    setError(null);
    setUsingLiveData(false);
    
    Logger.userInteraction('portfolio_fetch_started', 'portfolio_dashboard', {
      timestamp: Date.now(),
      snapshot: snapshotFilename || 'latest'
    });

    const endpoint = snapshotFilename && snapshotFilename !== 'latest'
      ? `/api/portfolio/snapshot/${snapshotFilename}`
      : '/api/portfolio/snapshot/latest';

    try {
      // First, force-refresh positions via btcli stake list so we have fresh data
      try {
        const fresh = await orchestratorApi.getActivePositionsFresh();
        if (fresh && fresh.success && fresh.data && Array.isArray(fresh.data.positions) && fresh.data.positions.length > 0) {
          setPortfolioData(fresh.data);
          setSnapshotInfo({ timestamp: fresh.data?._metadata?.timestamp, wallet_name: fresh.data?._metadata?.wallet_name });
          setLastUpdated(new Date());
          setUsingLiveData(true);
          // We continue to fetch snapshot below; fresh data is already visible
        }
      } catch (e) {
        // Non-fatal: proceed with normal flow
      }
      
      Logger.apiCall(endpoint, 'GET', {
        snapshot: snapshotFilename || 'latest'
      });
      
      let result;
      const t0 = performance.now();
      if (snapshotFilename && snapshotFilename !== 'latest') {
        result = await orchestratorApi.getPortfolioSnapshotByFilename(snapshotFilename);
      } else {
        result = await orchestratorApi.getLatestPortfolioSnapshot();
      }

      // If no snapshots or empty data, fall back to live status
      if (!result || result.success === false || !result.data || (Array.isArray(result.data.positions) && result.data.positions.length === 0)) {
        const liveRes = await orchestratorApi.getLivePortfolioStatus();
        if (liveRes && liveRes.success && liveRes.data) {
          setUsingLiveData(true);
          result = liveRes;
        } else {
          // Final fallback: read active positions from DB if available
          const dbRes = await orchestratorApi.getActivePositions();
          if (dbRes && dbRes.success && dbRes.data) {
            result = dbRes;
          }
        }
      }

      if (result && result.success && result.data) {
        Logger.apiResponse(endpoint, true, {
          dataKeys: Object.keys(result.data || {}),
          snapshotInfo: result.snapshot_info || result.live_info || null,
          timestamp: Date.now()
        }, Math.round(performance.now() - t0));

        // Prefer standardized frontend payload if present
        const frontend = result.frontend || (result.data && result.data.frontend);
        if (frontend && frontend.output_type === 'portfolio_status') {
          // Frontend payload contains normalized summary/positions/metrics
          setPortfolioData(frontend.data);
        } else {
          setPortfolioData(result.data);
        }
        setSnapshotInfo(result.snapshot_info || result.live_info || null);
        setLastUpdated(new Date());

        // Check assets for current netuids (best-effort)
        try {
          const nets = (result.data?.positions || [])
            .map((p, i) => getPositionSubnetId(p, i))
            .filter((v) => v !== undefined && v !== null);
          if (nets.length) {
            const check = await orchestratorApi.checkSubnetAssets(nets);
            if (check && check.success && check.assets) {
              const missing = Object.entries(check.assets)
                .filter(([, v]) => !v.exists)
                .map(([k]) => parseInt(k, 10));
              setMissingAssets(missing);
            }
          } else {
            setMissingAssets([]);
          }
        } catch (e) {
          // ignore
        }
      } else {
        throw new Error(result.error || 'No portfolio data received');
      }
    } catch (err) {
      const errorMsg = err.message || 'Failed to fetch portfolio data';
      setError(errorMsg);
      
      Logger.apiResponse(endpoint, false, {
        error: errorMsg,
        timestamp: Date.now()
      }, 0);
    } finally {
      setIsLoading(false);
    }
  };

  // Handle snapshot selection change
  const handleSnapshotChange = async (event) => {
    const newSnapshot = event.target.value;
    setSelectedSnapshot(newSnapshot);
    
    Logger.userInteraction('snapshot_selection_changed', 'snapshot-select', {
      previousSnapshot: selectedSnapshot,
      newSnapshot,
      timestamp: Date.now()
    });
    
    await fetchPortfolioData(newSnapshot === 'latest' ? null : newSnapshot);
  };

  const handleRefresh = () => {
    Logger.userInteraction('refresh_clicked', 'refresh-button', { snapshot: selectedSnapshot });
    fetchPortfolioData(selectedSnapshot === 'latest' ? null : selectedSnapshot);
  };

  if (isLoading) {
    return (
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="animate-pulse space-y-4">
          <div className="h-4 bg-gray-300 rounded w-1/4"></div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map(i => (
              <div key={i} className="h-24 bg-gray-300 rounded"></div>
            ))}
          </div>
          <div className="h-64 bg-gray-300 rounded"></div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="flex items-center justify-center h-64">
          <div className="text-center">
            <AlertTriangle className="w-12 h-12 text-red-500 mx-auto mb-4" />
            <h3 className="text-lg font-medium text-gray-900 mb-2">Error Loading Portfolio</h3>
            <p className="text-gray-600 mb-4">{error}</p>
            <button
              onClick={handleRefresh}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
            >
              Retry
            </button>
          </div>
        </div>
      </div>
    );
  }

  const portfolio = portfolioData || {
    total_stake: 0,
    available_balance: 0,
    total_value: 0,
    positions: [],
    performance: {},
    risk_metrics: {}
  };

  const getPerformanceColor = (value) => {
    if (typeof value === 'string' && value.includes('+')) return 'text-green-600';
    if (typeof value === 'string' && value.includes('-')) return 'text-red-600';
    if (typeof value === 'number' && value > 0) return 'text-green-600';
    if (typeof value === 'number' && value < 0) return 'text-red-600';
    return 'text-gray-600';
  };

  const getRiskColor = (score) => {
    if (typeof score === 'number') {
      if (score <= 0.3) return 'text-green-600 bg-green-50';
      if (score <= 0.6) return 'text-yellow-600 bg-yellow-50';
      return 'text-red-600 bg-red-50';
    }
    return 'text-gray-600 bg-gray-50';
  };

  const requestRebalanceSuggestions = async () => {
    try {
      setRebalancing(true);
      setRebalanceInfo(null);
      const resp = await fetch('/api/portfolio/rebalance_suggestions');
      const data = await resp.json();
      if (data && data.success !== false) {
        setRebalanceInfo({
          actions: data.actions || [],
          needs_rebalancing: data.needs_rebalancing,
          total_trades: data.total_trades,
        });
      } else {
        setRebalanceInfo({ error: data.error || 'Failed to compute suggestions' });
      }
    } catch (e) {
      setRebalanceInfo({ error: e.message || String(e) });
    } finally {
      setRebalancing(false);
    }
  };

  return (
    <div className="portfolio-dashboard-container mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900" data-testid="title-dashboard">Portfolio Dashboard</h2>
          <div className="flex items-center space-x-4">
            <p className="text-gray-600">Real-time Bittensor investment overview</p>
            {snapshotInfo && (
              <div className="text-xs text-gray-500 bg-gray-100 px-2 py-1 rounded">
                <span className="font-medium">{snapshotInfo.wallet_name}</span> | 
                <span>{snapshotInfo.timestamp ? new Date(snapshotInfo.timestamp).toLocaleString() : 'N/A'}</span>
              </div>
            )}
          </div>
        </div>
        <div className="flex items-center space-x-4">
          {/* Snapshot Selection */}
          <div className="flex items-center space-x-2">
            <label htmlFor="snapshot-select" className="text-sm font-medium text-gray-700">
              Snapshot:
            </label>
            <select
              id="snapshot-select"
              value={selectedSnapshot}
              onChange={(e)=>{ Logger.userInteraction('change','snapshot',{value:e.target.value}); handleSnapshotChange(e); }}
              className="px-3 py-1 border border-gray-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="latest">Latest</option>
              {availableSnapshots.map((snapshot) => (
                <option key={snapshot.filename} value={snapshot.filename}>
                  {snapshot.timestamp_display}
                </option>
              ))}
            </select>
            {usingLiveData && (
              <span className="text-xs px-2 py-1 rounded-full bg-green-100 text-green-700">Live</span>
            )}
          </div>
          
          <button
            data-testid="dashboard-refresh"
            onClick={handleRefresh}
            disabled={isLoading}
            className="flex items-center space-x-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <div className="bg-white rounded-lg shadow-lg p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Total Value</p>
              <p className="text-2xl font-bold text-gray-900">{Number(portfolio.total_value || 0).toFixed(2)} TAO</p>
              <p className={`text-sm ${getPerformanceColor(portfolio.performance?.daily_return)}`}>
                {portfolio.performance?.daily_return || 'N/A'} today
              </p>
            </div>
            <DollarSign className="w-8 h-8 text-blue-600" />
          </div>
        </div>

        <div className="bg-white rounded-lg shadow-lg p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Active Stake</p>
              <p className="text-2xl font-bold text-gray-900">{Number(portfolio.total_stake || 0).toFixed(2)} TAO</p>
              <p className="text-sm text-gray-500">
                {portfolio.positions?.length || 0} positions
              </p>
            </div>
            <Target className="w-8 h-8 text-green-600" />
          </div>
        </div>

        <div className="bg-white rounded-lg shadow-lg p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Available</p>
              <p className="text-2xl font-bold text-gray-900">{Number(portfolio.available_balance || 0).toFixed(2)} TAO</p>
              <p className="text-sm text-gray-500">Ready to stake</p>
            </div>
            <Zap className="w-8 h-8 text-yellow-600" />
          </div>
        </div>

        <div className="bg-white rounded-lg shadow-lg p-6">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">30D Performance</p>
              <p className={`text-2xl font-bold ${getPerformanceColor(portfolio.performance?.monthly_return)}`}>
                {portfolio.performance?.monthly_return || 'N/A'}
              </p>
              <p className="text-sm text-gray-500">
                Sharpe: {portfolio.risk_metrics?.sharpe_ratio || 'N/A'}
              </p>
            </div>
            <TrendingUp className="w-8 h-8 text-purple-600" />
          </div>
        </div>
      </div>

      {/* Positions Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Active Positions */}
        <div className="bg-white rounded-lg shadow-lg p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-gray-900">Active Positions</h3>
            <PieChart className="w-5 h-5 text-blue-600" />
          </div>

          {missingAssets.length > 0 && (
            <div className="mb-3 p-3 rounded border border-yellow-300 bg-yellow-50 text-yellow-800 text-sm">
              Missing images for subnets: {missingAssets.join(', ')}. Add files to <code>/assets/subnets/&lt;id&gt;.png</code>.
            </div>
          )}
          
          <div className="space-y-4">
            {portfolio.positions?.length ? (
              portfolio.positions.slice(0, 5).map((position, index) => {
                const netId = getPositionSubnetId(position, index);
                return (
                <div key={netId ?? index} className="flex items-center justify-between p-4 bg-gradient-to-r from-gray-50 to-gray-100 rounded-lg border border-gray-200 hover:shadow-sm transition-all duration-200">
                  <div className="flex items-center space-x-4">
                    <div className="relative">
                      <SubnetIcon netuid={netId} size={48} />
                      {position.percentage > 20 && (
                        <div className="absolute -top-1 -right-1 w-3 h-3 bg-blue-500 rounded-full border-2 border-white"></div>
                      )}
                    </div>
                    <div>
                      <p className="font-semibold text-gray-900 text-base">
                        {getSubnetDisplayName(netId)}
                      </p>
                      <p className="text-xs text-gray-500 mb-1">
                        {getSubnetDescription(netId)}
                      </p>
                      <div className="flex items-center space-x-3">
                        <p className="text-sm font-medium text-gray-700">
                          {position.stake_amount?.toFixed(2) || '0.00'} TAO
                        </p>
                        <span className="text-xs text-gray-400">•</span>
                        <p className="text-sm text-blue-600 font-medium">
                          {position.percentage?.toFixed(1) || '0.0'}%
                        </p>
                      </div>
                    </div>
                  </div>
                  <div className="text-right space-y-1">
                    <p className={`font-semibold text-sm ${getPerformanceColor(position.performance_24h)}`}>
                      {position.performance_24h || 'N/A'}
                    </p>
                    <div className={`inline-flex items-center px-2 py-1 rounded-full text-xs font-medium ${getRiskColor(position.risk_score)}`}>
                      Risk: {position.risk_score?.toFixed(2) || 'N/A'}
                    </div>
                  </div>
                </div>
              );
            })
            ) : (
              <div className="text-center py-8 text-gray-500">
                <PieChart className="w-8 h-8 mx-auto mb-2 opacity-50" />
                <p>No active positions</p>
              </div>
            )}
          </div>
        </div>

        {/* Risk & Performance Metrics */}
        <div className="bg-white rounded-lg shadow-lg p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-gray-900">Risk & Performance</h3>
            <BarChart3 className="w-5 h-5 text-red-600" />
          </div>

          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="text-center p-3 bg-green-50 rounded-lg">
                <p className="text-xs text-gray-600">Weekly Return</p>
                <p className={`text-lg font-bold ${getPerformanceColor(portfolio.performance?.weekly_return)}`}>
                  {portfolio.performance?.weekly_return || 'N/A'}
                </p>
              </div>
              <div className="text-center p-3 bg-blue-50 rounded-lg">
                <p className="text-xs text-gray-600">YTD Return</p>
                <p className={`text-lg font-bold ${getPerformanceColor(portfolio.performance?.ytd_return)}`}>
                  {portfolio.performance?.ytd_return || 'N/A'}
                </p>
              </div>
            </div>

            <div className="border-t pt-4 space-y-3">
              <div className="flex justify-between items-center">
                <span className="text-sm text-gray-600">Concentration Risk</span>
                <span className="text-sm font-medium text-gray-900">
                  {portfolio.risk_metrics?.concentration_risk || 'N/A'}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-sm text-gray-600">Diversification Score</span>
                <span className="text-sm font-medium text-gray-900">
                  {portfolio.risk_metrics?.diversification_score?.toFixed(2) || 'N/A'}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-sm text-gray-600">Max Drawdown</span>
                <span className={`text-sm font-medium ${getPerformanceColor(portfolio.risk_metrics?.max_drawdown)}`}>
                  {portfolio.risk_metrics?.max_drawdown || 'N/A'}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-sm text-gray-600">Volatility</span>
                <span className="text-sm font-medium text-gray-900">
                  {portfolio.risk_metrics?.volatility || 'N/A'}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Portfolio Risk Card */}
        <div className="bg-white rounded-lg shadow-lg p-6">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-lg font-semibold text-gray-900">Portfolio Risk</h3>
            <BarChart3 className="w-5 h-5 text-indigo-600" />
          </div>
          <div className="grid grid-cols-3 gap-4">
            <div className="text-center p-3 bg-gray-50 rounded">
              <p className="text-xs text-gray-600">VaR(95%)</p>
              <p className="text-lg font-bold text-gray-900">{portfolio.risk_metrics?.portfolio?.var_95?.toFixed ? portfolio.risk_metrics.portfolio.var_95.toFixed(3) : (portfolio.risk_metrics?.portfolio?.var_95 ?? 'N/A')}</p>
            </div>
            <div className="text-center p-3 bg-gray-50 rounded">
              <p className="text-xs text-gray-600">Volatility</p>
              <p className="text-lg font-bold text-gray-900">{portfolio.risk_metrics?.portfolio?.portfolio_vol?.toFixed ? portfolio.risk_metrics.portfolio.portfolio_vol.toFixed(3) : (portfolio.risk_metrics?.portfolio?.portfolio_vol ?? 'N/A')}</p>
            </div>
            <div className="text-center p-3 bg-gray-50 rounded">
              <p className="text-xs text-gray-600">Max Weight</p>
              <p className="text-lg font-bold text-gray-900">{portfolio.risk_metrics?.portfolio?.max_weight?.toFixed ? (portfolio.risk_metrics.portfolio.max_weight * 100).toFixed(1) + '%' : (portfolio.risk_metrics?.portfolio?.max_weight ?? 'N/A')}</p>
            </div>
          </div>
          <div className="pt-4">
            <button
              onClick={requestRebalanceSuggestions}
              disabled={rebalancing}
              className={`px-4 py-2 rounded text-white ${rebalancing ? 'bg-gray-400' : 'bg-indigo-600 hover:bg-indigo-700'}`}
              data-testid="rebalance-suggestions"
            >
              {rebalancing ? 'Computing…' : 'Rebalance Suggestions'}
            </button>
            {rebalanceInfo && (
              <div className="mt-3 text-sm text-gray-700">
                {rebalanceInfo.error ? (
                  <span className="text-red-600">{rebalanceInfo.error}</span>
                ) : (
                  <span>
                    {rebalanceInfo.needs_rebalancing ? (
                      <>
                        Suggested trades: <span className="font-semibold">{rebalanceInfo.total_trades || rebalanceInfo.actions?.length || 0}</span>
                      </>
                    ) : (
                      'No rebalancing needed'
                    )}
                  </span>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Available Subnets */}
      <div className="bg-white rounded-lg shadow-lg p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900">Available Subnets</h3>
          <div className="text-sm text-gray-500">
            Subnets with visual assets
          </div>
        </div>
        <SubnetGrid 
          onSubnetClick={(subnet) => {
            Logger.userInteraction('subnet_clicked', 'SubnetGrid', { netuid: subnet?.netuid, name: subnet?.name });
            // You can add navigation or modal logic here
          }}
          size={56}
          showDescription={true}
        />
      </div>

      {/* Quick Actions */}
      <div className="bg-white rounded-lg shadow-lg p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Quick Actions</h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <button className="flex flex-col items-center p-4 bg-blue-50 rounded-lg hover:bg-blue-100 transition-colors">
            <Activity className="w-6 h-6 text-blue-600 mb-2" />
            <span className="text-sm text-blue-900">Analyze Portfolio</span>
          </button>
          <button className="flex flex-col items-center p-4 bg-green-50 rounded-lg hover:bg-green-100 transition-colors">
            <TrendingUp className="w-6 h-6 text-green-600 mb-2" />
            <span className="text-sm text-green-900">Create Strategy</span>
          </button>
          <button className="flex flex-col items-center p-4 bg-purple-50 rounded-lg hover:bg-purple-100 transition-colors">
            <Target className="w-6 h-6 text-purple-600 mb-2" />
            <span className="text-sm text-purple-900">Rebalance</span>
          </button>
          <button className="flex flex-col items-center p-4 bg-yellow-50 rounded-lg hover:bg-yellow-100 transition-colors">
            <Zap className="w-6 h-6 text-yellow-600 mb-2" />
            <span className="text-sm text-yellow-900">Execute Trade</span>
          </button>
        </div>
      </div>

      {/* Rebalance Panel */}
      <div className="mt-6">
        <RebalancePanel />
      </div>
    </div>
  );
};

export default PortfolioDashboard;
