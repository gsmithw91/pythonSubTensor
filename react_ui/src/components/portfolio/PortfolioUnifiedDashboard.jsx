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
  RefreshCw,
  Settings,
  Play,
  Pause,
  Eye,
  Edit,
  MessageCircle,
  Send
} from 'lucide-react';
import SubnetIcon from '../common/SubnetIcon';
import { getSubnetDisplayName, getSubnetDescription, refreshSubnetNameMap } from '../../utils/subnetAssets';
import { backendRoutesApi } from '../../services';
import orchestratorApi from '../../services/orchestratorApi';
import useComponentLogger from '../../hooks/useComponentLogger';

const PortfolioUnifiedDashboard = ({ orchestratorApi: propOrchestratorApi }) => {
  const logger = useComponentLogger('PortfolioUnifiedDashboard');
  const api = propOrchestratorApi || orchestratorApi;
  
  // Portfolio state
  const [portfolioData, setPortfolioData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState(null);
  
  // Snapshot state
  const [availableSnapshots, setAvailableSnapshots] = useState([]);
  const [selectedSnapshot, setSelectedSnapshot] = useState('latest');
  const [snapshotInfo, setSnapshotInfo] = useState(null);
  
  // Rebalance state
  const [rebalanceInfo, setRebalanceInfo] = useState(null);
  const [rebalancing, setRebalancing] = useState(false);
  const [rebalanceParams, setRebalanceParams] = useState({
    wallet: '',
    targetCount: 6,
    timeframe: '24h',
    resHint: '5m',
    investAmount: '0',
    riskTol: 'moderate',
    maxWeight: '0.5',
    minStake: '0.1',
    preferDocs: true
  });
  const [rebalancePlan, setRebalancePlan] = useState(null);
  const [rebalanceStatus, setRebalanceStatus] = useState({ targets: {}, alloc: {}, drifts: [] });
  const [planProgress, setPlanProgress] = useState('');
  const [savedPlans, setSavedPlans] = useState([]);
  
  // Risk profiles state
  const [riskProfiles, setRiskProfiles] = useState([]);
  const [selectedRiskProfile, setSelectedRiskProfile] = useState('');
  
  // Planned operations state
  const [plannedOps, setPlannedOps] = useState([]);
  
  // Chat state
  const [chatMessages, setChatMessages] = useState([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [conversationId, setConversationId] = useState('default');
  
  // Active tab state
  const [activeTab, setActiveTab] = useState('overview');

  const tabs = [
    { id: 'overview', label: 'Overview', icon: PieChart },
    { id: 'rebalance', label: 'Rebalance', icon: Target },
    { id: 'chat', label: 'Rebalance Chat', icon: MessageCircle },
    { id: 'risk', label: 'Risk Profiles', icon: AlertTriangle },
    { id: 'operations', label: 'Operations', icon: Activity }
  ];

  // Map backend portfolio data structure to frontend expected format
  const mapPortfolioData = (backendData) => {
    console.log('🗺️ [mapPortfolioData] Input data:', backendData);
    
    if (!backendData) {
      console.log('❌ [mapPortfolioData] No backend data provided');
      return null;
    }
    
    // Handle both snapshot and live data structures
    const snapshot = backendData.snapshot || backendData;
    console.log('📊 [mapPortfolioData] Snapshot data:', {
      hasSnapshot: !!backendData.snapshot,
      snapshotKeys: snapshot ? Object.keys(snapshot) : [],
      total_value: snapshot?.total_value,
      tao_value: snapshot?.tao_value,
      total_stake: snapshot?.total_stake,
      staked_amount: snapshot?.staked_amount,
      available_balance: snapshot?.available_balance,
      free_balance: snapshot?.free_balance
    });
    
    const mappedResult = {
      total_value: snapshot.total_value || snapshot.tao_value || 0,
      total_stake: snapshot.total_stake || snapshot.staked_amount || 0,
      available_balance: snapshot.available_balance || snapshot.free_balance || 0,
      positions: snapshot.positions || [],
      performance: snapshot.performance || {},
      risk_metrics: snapshot.risk_metrics || {},
      daily_change: snapshot.daily_change || snapshot.performance?.daily_change || 0,
      risk_score: snapshot.risk_score || snapshot.risk_metrics?.overall_risk || 0,
      _metadata: snapshot._metadata || {}
    };
    
    console.log('✅ [mapPortfolioData] Mapped result:', {
      total_value: mappedResult.total_value,
      total_stake: mappedResult.total_stake,
      available_balance: mappedResult.available_balance,
      positions_count: mappedResult.positions.length
    });
    
    return mappedResult;
  };

  // Normalize subnet identifier
  const getPositionSubnetId = (position, index) => {
    const cand = position?.subnet_id ?? position?.netuid ?? position?.subnetId ?? (index != null ? index + 1 : undefined);
    if (cand == null) return undefined;
    const n = typeof cand === 'string' ? parseInt(cand, 10) : cand;
    return Number.isFinite(n) ? n : undefined;
  };

  // Load portfolio data
  const fetchPortfolioData = async () => {
    console.log('🔄 [PortfolioUnifiedDashboard] Starting fetchPortfolioData...');
    console.log('📊 [PortfolioUnifiedDashboard] Selected snapshot:', selectedSnapshot);
    
    setIsLoading(true);
    setError(null);
    try {
      logger.apiCall('/api/portfolio/snapshot', 'GET');
      
      let response;
      if (selectedSnapshot === 'latest') {
        console.log('📡 [PortfolioUnifiedDashboard] Calling getLatestPortfolioSnapshot...');
        response = await api.getLatestPortfolioSnapshot();
      } else {
        console.log('📡 [PortfolioUnifiedDashboard] Calling getPortfolioSnapshotByFilename:', selectedSnapshot);
        response = await api.getPortfolioSnapshotByFilename(selectedSnapshot);
      }
      
      console.log('📥 [PortfolioUnifiedDashboard] Raw API response:', {
        success: response?.success,
        hasData: !!response?.data,
        dataKeys: response?.data ? Object.keys(response.data) : [],
        snapshotKeys: response?.snapshot ? Object.keys(response.snapshot) : []
      });
      
      // If no snapshot data, try to get live positions
      if (!response || !response.success || !response.data) {
        console.log('⚠️ [PortfolioUnifiedDashboard] No snapshot data, trying live positions...');
        try {
          // Use the correct wallet name for the API call
          const liveResponse = await api.getActivePositions({ wallet_name: 'STSCryptoVid' });
          console.log('📥 [PortfolioUnifiedDashboard] Live positions response:', {
            success: liveResponse?.success,
            hasData: !!liveResponse?.data,
            wallet_used: 'STSCryptoVid'
          });
          if (liveResponse && liveResponse.success) {
            response = liveResponse;
          }
        } catch (liveErr) {
          console.error('❌ [PortfolioUnifiedDashboard] Live positions failed:', liveErr);
          logger.warn('Failed to get live positions', liveErr);
        }
      }
      
      if (response && response.success) {
        console.log('🔍 [PortfolioUnifiedDashboard] Processing successful response...');
        const rawData = response.data || response;
        console.log('📊 [PortfolioUnifiedDashboard] Raw data before mapping:', {
          total_value: rawData.total_value,
          total_stake: rawData.total_stake,
          available_balance: rawData.available_balance,
          positions_count: rawData.positions?.length || 0,
          snapshot_total_value: rawData.snapshot?.total_value,
          snapshot_total_stake: rawData.snapshot?.total_stake,
          snapshot_available_balance: rawData.snapshot?.available_balance
        });
        
        const mappedData = mapPortfolioData(rawData);
        console.log('🗺️ [PortfolioUnifiedDashboard] Mapped data:', {
          total_value: mappedData?.total_value,
          total_stake: mappedData?.total_stake,
          available_balance: mappedData?.available_balance,
          positions_count: mappedData?.positions?.length || 0
        });
        
        setPortfolioData(mappedData);
        setSnapshotInfo(response.snapshot_info || response.live_info || null);
        setLastUpdated(new Date().toISOString());
        logger.apiResponse('/api/portfolio/snapshot', true, response);
        
        console.log('✅ [PortfolioUnifiedDashboard] Portfolio data set successfully');
      } else {
        console.error('❌ [PortfolioUnifiedDashboard] Response failed:', response?.error);
        throw new Error(response?.error || 'Failed to fetch portfolio data');
      }
    } catch (err) {
      console.error('💥 [PortfolioUnifiedDashboard] Fetch error:', err);
      logger.error('Failed to fetch portfolio data', err);
      setError(err.message);
      logger.apiResponse('/api/portfolio/snapshot', false, { error: err.message });
    } finally {
      setIsLoading(false);
      console.log('🏁 [PortfolioUnifiedDashboard] fetchPortfolioData completed');
    }
  };

  // Load available snapshots
  const fetchAvailableSnapshots = async () => {
    try {
      const response = await api.getPortfolioSnapshots();
      if (response && response.success) {
        setAvailableSnapshots(response.snapshots || []);
      }
    } catch (err) {
      logger.error('Failed to fetch snapshots', err);
    }
  };

  // Load rebalance status
  const loadRebalanceStatus = async () => {
    try {
      const res = await api.getRebalanceStatus();
      if (res && res.success) {
        setRebalanceStatus(res);
      }
    } catch (e) {
      logger.error('Failed to load rebalance status', e);
    }
  };

  // Load risk profiles
  const loadRiskProfiles = async () => {
    try {
      const res = await api.getRiskProfiles();
      if (res && res.success) {
        setRiskProfiles(res.profiles || []);
      }
    } catch (e) {
      logger.error('Failed to load risk profiles', e);
    }
  };

  // Load planned operations
  const loadPlannedOps = async () => {
    try {
      const res = await backendRoutesApi.getRebalanceOperations();
      if (res && res.success) {
        setPlannedOps(res.operations || []);
      }
    } catch (e) {
      logger.error('Failed to load planned operations', e);
    }
  };

  // Send chat message to rebalancing agent
  const sendChatMessage = async () => {
    if (!chatInput.trim() || chatLoading) return;
    
    const userMessage = chatInput.trim();
    setChatInput('');
    setChatLoading(true);
    
    // Add user message to chat
    const newUserMessage = {
      id: Date.now(),
      type: 'user',
      content: userMessage,
      timestamp: new Date().toISOString()
    };
    setChatMessages(prev => [...prev, newUserMessage]);
    
    console.log('🤖 [sendChatMessage] Sending message:', userMessage);
    
    try {
      const response = await api.rebalanceChat({
        message: userMessage,
        wallet_name: rebalanceParams.wallet || 'STSCryptoVid',
        conversation_id: conversationId
      });
      
      console.log('📥 [sendChatMessage] Response:', response);
      
      if (response && response.success) {
        // Add agent response to chat
        const agentMessage = {
          id: Date.now() + 1,
          type: 'agent',
          content: response.response,
          timestamp: response.timestamp || new Date().toISOString(),
          context: response.context,
          suggestions: response.suggestions,
          actions_available: response.actions_available
        };
        setChatMessages(prev => [...prev, agentMessage]);
      } else {
        // Add error message
        const errorMessage = {
          id: Date.now() + 1,
          type: 'error',
          content: `Error: ${response?.error || 'Failed to get response from agent'}`,
          timestamp: new Date().toISOString()
        };
        setChatMessages(prev => [...prev, errorMessage]);
      }
    } catch (error) {
      console.error('❌ [sendChatMessage] Error:', error);
      const errorMessage = {
        id: Date.now() + 1,
        type: 'error',
        content: `Error: ${error.message || 'Failed to communicate with agent'}`,
        timestamp: new Date().toISOString()
      };
      setChatMessages(prev => [...prev, errorMessage]);
    } finally {
      setChatLoading(false);
    }
  };

  // Handle enter key in chat input
  const handleChatKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendChatMessage();
    }
  };

  useEffect(() => {
    logger.componentDidMount('PortfolioUnifiedDashboard');
    refreshSubnetNameMap().catch(() => {});
    fetchPortfolioData();
    loadRebalanceStatus();
    loadRiskProfiles();
    loadPlannedOps();
    loadSavedPlans();
  }, []);

  useEffect(() => {
    if (selectedSnapshot) {
      fetchPortfolioData();
    }
  }, [selectedSnapshot]);

  // Generate rebalance plan using new API with progress tracking
  const generateRebalancePlan = async () => {
    console.log('🚀 [PortfolioUnifiedDashboard] Starting rebalance plan generation...');
    setRebalancing(true);
    setPlanProgress('Initializing plan generation...');
    
    try {
      const payload = {
        wallet_name: rebalanceParams.wallet || 'STSCryptoVid',
        target_count: Number(rebalanceParams.targetCount) || 6,
        timeframe: rebalanceParams.timeframe || '24h',
        invest_amount: parseFloat(rebalanceParams.investAmount || '0') || 0,
        risk_tolerance: rebalanceParams.riskTol || 'moderate',
        max_weight: parseFloat(rebalanceParams.maxWeight || '0.5') || 0.5,
        rebalancing_threshold: 10.0,
        max_rebalance_amount: 1.0
      };

      console.log('📤 [PortfolioUnifiedDashboard] Sending plan request:', payload);
      setPlanProgress('Fetching current portfolio data...');
      
      // Add a small delay to show progress
      await new Promise(resolve => setTimeout(resolve, 500));
      setPlanProgress('Analyzing subnet performance...');
      
      await new Promise(resolve => setTimeout(resolve, 500));
      setPlanProgress('Identifying rebalancing opportunities...');
      
      await new Promise(resolve => setTimeout(resolve, 500));
      setPlanProgress('Generating detailed plan...');
      
      const res = await api.generateRebalancePlan(payload);
      console.log('📥 [PortfolioUnifiedDashboard] Plan response:', res);
      
      if (res && res.success) {
        setPlanProgress('Validating plan...');
        await new Promise(resolve => setTimeout(resolve, 300));
        
        setPlanProgress('Saving plan to database...');
        await new Promise(resolve => setTimeout(resolve, 300));
        
        setRebalancePlan(res);
        setPlanProgress('Plan generated successfully!');
        console.log('✅ [PortfolioUnifiedDashboard] Plan generated successfully');
        console.log('💾 [PortfolioUnifiedDashboard] Plan saved with ID:', res.plan_id);
        
        // Load updated saved plans
        loadSavedPlans();
        
        // Clear progress after a moment
        setTimeout(() => setPlanProgress(''), 2000);
      } else {
        console.error('❌ [PortfolioUnifiedDashboard] Plan generation failed:', res?.error);
        setPlanProgress(`Error: ${res?.error || 'Plan generation failed'}`);
        setTimeout(() => setPlanProgress(''), 3000);
      }
    } catch (e) {
      console.error('💥 [PortfolioUnifiedDashboard] Plan generation error:', e);
      logger.error('Failed to generate rebalance plan', e);
      setPlanProgress(`Error: ${e.message || 'Network error'}`);
      setTimeout(() => setPlanProgress(''), 3000);
    } finally {
      setRebalancing(false);
    }
  };

  // Load saved rebalance plans from database
  const loadSavedPlans = async () => {
    try {
      console.log('📚 [PortfolioUnifiedDashboard] Loading saved rebalance plans...');
      const res = await api.getSavedRebalancePlans({
        wallet_name: rebalanceParams.wallet || 'STSCryptoVid',
        limit: 5
      });
      
      if (res && res.success) {
        setSavedPlans(res.plans || []);
        console.log('✅ [PortfolioUnifiedDashboard] Loaded', res.plans?.length || 0, 'saved plans');
      } else {
        console.warn('⚠️ [PortfolioUnifiedDashboard] Failed to load saved plans:', res?.error);
      }
    } catch (e) {
      console.error('💥 [PortfolioUnifiedDashboard] Error loading saved plans:', e);
    }
  };

  // Load a specific saved plan
  const loadSavedPlan = (plan) => {
    console.log('📋 [PortfolioUnifiedDashboard] Loading saved plan:', plan.plan_id);
    setRebalancePlan(plan);
    
    // Update form parameters to match the saved plan
    if (plan.configuration) {
      setRebalanceParams(prev => ({
        ...prev,
        targetCount: plan.configuration.target_count || prev.targetCount,
        timeframe: plan.configuration.timeframe || prev.timeframe,
        investAmount: plan.configuration.invest_amount?.toString() || prev.investAmount,
        riskTol: plan.configuration.risk_tolerance || prev.riskTol,
        maxWeight: plan.configuration.max_weight?.toString() || prev.maxWeight
      }));
    }
  };

  // Execute rebalance plan using new API
  const executeRebalancePlan = async (dryRun = true) => {
    console.log('🚀 [PortfolioUnifiedDashboard] Executing rebalance plan, dry_run:', dryRun);
    setRebalancing(true);
    try {
      if (!rebalancePlan) {
        console.error('❌ [PortfolioUnifiedDashboard] No plan to execute');
        return;
      }

      const payload = {
        wallet_name: rebalanceParams.wallet || 'STSCryptoVid',
        dry_run: dryRun,
        plan: rebalancePlan.plan,
        performance_analysis: rebalancePlan.performance_analysis || {},
        rebalancing_threshold: 10.0,
        max_rebalance_amount: 1.0
      };

      console.log('📤 [PortfolioUnifiedDashboard] Sending execution request:', { ...payload, plan: '...' });
      
      const res = await api.executeRebalancePlan(payload);
      console.log('📥 [PortfolioUnifiedDashboard] Execution response:', res);
      
      if (res && res.success) {
        // Update the plan with execution results
        setRebalancePlan(prev => ({ ...prev, execution_result: res }));
        
        if (!dryRun) {
          // Refresh portfolio data after live execution
          await fetchPortfolioData();
          await loadRebalanceStatus();
        }
        console.log('✅ [PortfolioUnifiedDashboard] Plan executed successfully');
      } else {
        console.error('❌ [PortfolioUnifiedDashboard] Plan execution failed:', res?.error);
      }
    } catch (e) {
      console.error('💥 [PortfolioUnifiedDashboard] Plan execution error:', e);
      logger.error('Failed to execute rebalance plan', e);
    } finally {
      setRebalancing(false);
    }
  };

  const formatCurrency = (value, currency = 'TAO') => {
    if (typeof value !== 'number') return 'N/A';
    return `${value.toFixed(6)} ${currency}`;
  };

  const formatPercentage = (value) => {
    if (typeof value !== 'number') return 'N/A';
    const formatted = (value * 100).toFixed(2);
    return `${formatted >= 0 ? '+' : ''}${formatted}%`;
  };

  const getPerformanceColor = (value) => {
    if (typeof value !== 'number') return 'text-gray-500';
    return value >= 0 ? 'text-green-600' : 'text-red-600';
  };

  const renderOverviewTab = () => {
    console.log('🎨 [renderOverviewTab] Rendering with portfolio data:', {
      portfolioData: portfolioData,
      total_value: portfolioData?.total_value,
      total_stake: portfolioData?.total_stake,
      available_balance: portfolioData?.available_balance,
      positions_count: portfolioData?.positions?.length
    });
    
    return (
      <div className="space-y-6">
        {/* Portfolio Summary Cards */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div className="bg-white rounded-lg shadow p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-gray-600">Total Value</p>
                <p className="text-2xl font-bold text-gray-900">
                  {(() => {
                    const value = portfolioData?.total_value || 0;
                    const formatted = formatCurrency(value);
                    console.log('💰 [Total Value Display]:', { raw: value, formatted });
                    return formatted;
                  })()}
                </p>
              </div>
              <DollarSign className="w-8 h-8 text-blue-600" />
            </div>
          </div>
        
        <div className="bg-white rounded-lg shadow p-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">24h Change</p>
              <p className={`text-2xl font-bold ${getPerformanceColor(portfolioData?.daily_change)}`}>
                {formatPercentage(portfolioData?.daily_change || 0)}
              </p>
            </div>
            {(portfolioData?.daily_change || 0) >= 0 ? 
              <TrendingUp className="w-8 h-8 text-green-600" /> : 
              <TrendingDown className="w-8 h-8 text-red-600" />
            }
          </div>
        </div>
        
        <div className="bg-white rounded-lg shadow p-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Positions</p>
              <p className="text-2xl font-bold text-gray-900">
                {portfolioData?.positions?.length || 0}
              </p>
            </div>
            <PieChart className="w-8 h-8 text-purple-600" />
          </div>
        </div>
        
        <div className="bg-white rounded-lg shadow p-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-600">Risk Score</p>
              <p className="text-2xl font-bold text-gray-900">
                {portfolioData?.risk_score?.toFixed(1) || 'N/A'}
              </p>
            </div>
            <AlertTriangle className="w-8 h-8 text-yellow-600" />
          </div>
        </div>
      </div>

      {/* Positions Table */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-4 border-b border-gray-200">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-medium text-gray-900">Portfolio Positions</h3>
            <div className="flex items-center space-x-2">
              <select
                className="border border-gray-300 rounded px-3 py-1 text-sm"
                value={selectedSnapshot}
                onChange={e => setSelectedSnapshot(e.target.value)}
              >
                <option value="latest">Latest</option>
                {availableSnapshots.map(snapshot => (
                  <option key={snapshot.id} value={snapshot.id}>
                    {new Date(snapshot.created_at).toLocaleString()}
                  </option>
                ))}
              </select>
              <button
                onClick={fetchPortfolioData}
                disabled={isLoading}
                className="p-1 text-blue-600 hover:bg-blue-50 rounded"
              >
                <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
              </button>
            </div>
          </div>
        </div>
        
        <div className="overflow-x-auto">
          {isLoading ? (
            <div className="p-8 text-center text-gray-500">Loading portfolio data...</div>
          ) : error ? (
            <div className="p-8 text-center text-red-600">{error}</div>
          ) : !portfolioData?.positions?.length ? (
            <div className="p-8 text-center text-gray-500">No positions found</div>
          ) : (
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Subnet</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Amount</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Value</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Weight</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">24h Change</th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {portfolioData.positions.map((position, index) => {
                  const subnetId = getPositionSubnetId(position, index);
                  return (
                    <tr key={index} className="hover:bg-gray-50">
                      <td className="px-6 py-4 whitespace-nowrap">
                        <div className="flex items-center space-x-3">
                          {subnetId && <SubnetIcon netuid={subnetId} size={24} />}
                          <div>
                            <div className="text-sm font-medium text-gray-900">
                              {subnetId ? getSubnetDisplayName(subnetId) : 'Unknown'}
                            </div>
                            <div className="text-sm text-gray-500">Netuid: {subnetId || 'N/A'}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {formatCurrency(position.amount || position.stake || position.tao_value)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {formatCurrency(position.value || position.tao_value)}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                        {(() => {
                          const pct = position.weight || position.allocation || position.allocation_pct;
                          // If allocation_pct is already a percentage (>1), divide by 100
                          const normalizedPct = pct > 1 ? pct / 100 : pct;
                          return formatPercentage(normalizedPct);
                        })()}
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <span className={`text-sm font-medium ${getPerformanceColor(position.daily_change)}`}>
                          {formatPercentage(position.daily_change)}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
    );
  };

  const renderRebalanceTab = () => (
    <div className="space-y-6">
      {/* Rebalance Controls */}
      <div className="bg-white rounded-lg shadow p-4">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Rebalance Configuration</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Wallet Name</label>
            <input
              className="w-full border border-gray-300 rounded px-3 py-2"
              value={rebalanceParams.wallet}
              onChange={e => setRebalanceParams({...rebalanceParams, wallet: e.target.value})}
              placeholder="Optional wallet name"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Target Count</label>
            <input
              type="number"
              className="w-full border border-gray-300 rounded px-3 py-2"
              value={rebalanceParams.targetCount}
              onChange={e => setRebalanceParams({...rebalanceParams, targetCount: Number(e.target.value)})}
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Timeframe</label>
            <select
              className="w-full border border-gray-300 rounded px-3 py-2"
              value={rebalanceParams.timeframe}
              onChange={e => setRebalanceParams({...rebalanceParams, timeframe: e.target.value})}
            >
              <option key="1h" value="1h">1 Hour</option>
              <option key="6h" value="6h">6 Hours</option>
              <option key="24h" value="24h">24 Hours</option>
              <option key="7d" value="7d">7 Days</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Investment Amount</label>
            <input
              type="number"
              step="0.01"
              className="w-full border border-gray-300 rounded px-3 py-2"
              value={rebalanceParams.investAmount}
              onChange={e => setRebalanceParams({...rebalanceParams, investAmount: e.target.value})}
              placeholder="0"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Risk Tolerance</label>
            <select
              className="w-full border border-gray-300 rounded px-3 py-2"
              value={rebalanceParams.riskTol}
              onChange={e => setRebalanceParams({...rebalanceParams, riskTol: e.target.value})}
            >
              <option key="conservative" value="conservative">Conservative</option>
              <option key="moderate" value="moderate">Moderate</option>
              <option key="aggressive" value="aggressive">Aggressive</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Max Weight</label>
            <input
              type="number"
              step="0.01"
              max="1"
              className="w-full border border-gray-300 rounded px-3 py-2"
              value={rebalanceParams.maxWeight}
              onChange={e => setRebalanceParams({...rebalanceParams, maxWeight: e.target.value})}
            />
          </div>
        </div>
        
        <div className="flex items-center space-x-4 mt-4">
          <button
            onClick={generateRebalancePlan}
            disabled={rebalancing}
            className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 flex items-center gap-2"
          >
            {rebalancing && <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>}
            {rebalancing ? 'Generating Plan...' : 'Generate Plan'}
          </button>
          <button
            onClick={() => executeRebalancePlan(true)}
            disabled={rebalancing || !rebalancePlan}
            className="px-6 py-2 bg-yellow-600 text-white rounded-lg hover:bg-yellow-700 disabled:opacity-50"
          >
            Dry Run
          </button>
          <button
            onClick={() => executeRebalancePlan(false)}
            disabled={rebalancing || !rebalancePlan}
            className="px-6 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50"
          >
            Execute Live
          </button>
        </div>

        {/* Progress Indicator */}
        {planProgress && (
          <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg">
            <div className="flex items-center gap-2">
              <div className="w-4 h-4 border-2 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
              <span className="text-blue-800 font-medium">{planProgress}</span>
            </div>
          </div>
        )}

        {/* Saved Plans */}
        {savedPlans.length > 0 && (
          <div className="mt-4">
            <h4 className="text-md font-medium text-gray-900 mb-2">Recent Plans</h4>
            <div className="space-y-2">
              {savedPlans.slice(0, 3).map((plan, index) => (
                <div key={plan.plan_id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                  <div className="flex-1">
                    <div className="text-sm font-medium text-gray-900">
                      Plan {plan.plan_id?.split('_')[1] || index + 1}
                    </div>
                    <div className="text-xs text-gray-500">
                      {new Date(plan.created_at).toLocaleString()} • 
                      {plan.plan?.actions?.length || 0} actions • 
                      Status: {plan.status || 'generated'}
                    </div>
                  </div>
                  <button
                    onClick={() => loadSavedPlan(plan)}
                    className="px-3 py-1 text-xs bg-blue-600 text-white rounded hover:bg-blue-700"
                  >
                    Load
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Rebalance Plan */}
      {rebalancePlan && (
        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-medium text-gray-900">Rebalance Plan</h3>
            <span className={`px-3 py-1 rounded-full text-sm font-medium ${
              rebalancePlan.ready_for_execution 
                ? 'bg-green-100 text-green-800' 
                : 'bg-yellow-100 text-yellow-800'
            }`}>
              {rebalancePlan.ready_for_execution ? 'Ready to Execute' : 'Needs Review'}
            </span>
          </div>

          {/* Plan Summary */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
            <div className="bg-blue-50 p-4 rounded-lg">
              <div className="text-sm text-blue-600 font-medium">Wallet</div>
              <div className="text-lg font-semibold text-blue-900">
                {rebalancePlan.wallet_name || 'STSCryptoVid'}
              </div>
            </div>
            <div className="bg-green-50 p-4 rounded-lg">
              <div className="text-sm text-green-600 font-medium">Target Subnets</div>
              <div className="text-lg font-semibold text-green-900">
                {rebalancePlan.target_count || 'N/A'}
              </div>
            </div>
            <div className="bg-purple-50 p-4 rounded-lg">
              <div className="text-sm text-purple-600 font-medium">Risk Level</div>
              <div className="text-lg font-semibold text-purple-900 capitalize">
                {rebalancePlan.risk_tolerance || 'Moderate'}
              </div>
            </div>
          </div>

          {/* Actions Table */}
          {rebalancePlan.plan && rebalancePlan.plan.actions && rebalancePlan.plan.actions.length > 0 && (
            <div className="mb-6">
              <h4 className="text-md font-medium text-gray-900 mb-3">Planned Actions</h4>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-gray-200">
                  <thead className="bg-gray-50">
                    <tr>
                      <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Action</th>
                      <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Subnet</th>
                      <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Amount</th>
                      <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Reason</th>
                    </tr>
                  </thead>
                  <tbody className="bg-white divide-y divide-gray-200">
                    {rebalancePlan.plan.actions.map((action, index) => (
                      <tr key={index} className="hover:bg-gray-50">
                        <td className="px-4 py-3 text-sm font-medium text-gray-900">
                          <span className={`px-2 py-1 rounded text-xs font-medium ${
                            action.action_type === 'stake' 
                              ? 'bg-green-100 text-green-800'
                              : action.action_type === 'unstake'
                              ? 'bg-red-100 text-red-800'
                              : 'bg-blue-100 text-blue-800'
                          }`}>
                            {action.action_type}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-sm text-gray-900">
                          {action.subnet_id || action.netuid || 'N/A'}
                        </td>
                        <td className="px-4 py-3 text-sm text-gray-900">
                          {action.amount ? `${action.amount} TAO` : 'N/A'}
                        </td>
                        <td className="px-4 py-3 text-sm text-gray-500">
                          {action.reason || 'Rebalancing'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Validation Results */}
          {rebalancePlan.validation && (
            <div className="mb-4">
              <h4 className="text-md font-medium text-gray-900 mb-3">Validation</h4>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {rebalancePlan.validation.warnings && rebalancePlan.validation.warnings.length > 0 && (
                  <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4">
                    <div className="flex items-center mb-2">
                      <AlertTriangle className="w-4 h-4 text-yellow-600 mr-2" />
                      <span className="text-sm font-medium text-yellow-800">Warnings</span>
                    </div>
                    <ul className="text-xs text-yellow-700 space-y-1">
                      {rebalancePlan.validation.warnings.map((warning, i) => (
                        <li key={i}>• {warning}</li>
                      ))}
                    </ul>
                  </div>
                )}
                
                {rebalancePlan.validation.errors && rebalancePlan.validation.errors.length > 0 && (
                  <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                    <div className="flex items-center mb-2">
                      <AlertTriangle className="w-4 h-4 text-red-600 mr-2" />
                      <span className="text-sm font-medium text-red-800">Errors</span>
                    </div>
                    <ul className="text-xs text-red-700 space-y-1">
                      {rebalancePlan.validation.errors.map((error, i) => (
                        <li key={i}>• {error}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Execution Results */}
          {rebalancePlan.execution_result && (
            <div className="mt-4 p-4 bg-gray-50 rounded-lg">
              <h4 className="text-md font-medium text-gray-900 mb-2">Execution Results</h4>
              <div className={`text-sm ${
                rebalancePlan.execution_result.success ? 'text-green-700' : 'text-red-700'
              }`}>
                {rebalancePlan.execution_result.success ? '✅ Execution completed successfully' : '❌ Execution failed'}
              </div>
              {rebalancePlan.execution_result.execution_mode && (
                <div className="text-xs text-gray-600 mt-1">
                  Mode: {rebalancePlan.execution_result.execution_mode}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Current Status */}
      <div className="bg-white rounded-lg shadow p-4">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Current Allocation Status</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <h4 className="font-medium text-gray-800 mb-2">Target Allocations</h4>
            {Object.entries(rebalanceStatus.targets || {}).map(([netuid, target]) => (
              <div key={netuid} className="flex justify-between text-sm">
                <span>Netuid {netuid}:</span>
                <span>{(target * 100).toFixed(1)}%</span>
              </div>
            ))}
          </div>
          <div>
            <h4 className="font-medium text-gray-800 mb-2">Current Allocations</h4>
            {Object.entries(rebalanceStatus.alloc || {}).map(([netuid, current]) => (
              <div key={netuid} className="flex justify-between text-sm">
                <span>Netuid {netuid}:</span>
                <span>{(current * 100).toFixed(1)}%</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );

  const renderRiskTab = () => (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-4">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Risk Profiles</h3>
        {riskProfiles.length === 0 ? (
          <div className="text-center text-gray-500 py-8">No risk profiles configured</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {riskProfiles.map((profile, index) => (
              <div key={index} className="border rounded-lg p-4 hover:bg-gray-50">
                <div className="flex items-center justify-between mb-2">
                  <h4 className="font-medium text-gray-900">{profile.name}</h4>
                  <span className={`px-2 py-1 rounded text-xs font-medium ${
                    profile.risk_level === 'low' ? 'bg-green-100 text-green-800' :
                    profile.risk_level === 'medium' ? 'bg-yellow-100 text-yellow-800' :
                    'bg-red-100 text-red-800'
                  }`}>
                    {profile.risk_level}
                  </span>
                </div>
                <p className="text-sm text-gray-600 mb-3">{profile.description}</p>
                <div className="text-xs text-gray-500">
                  <div>Max Weight: {(profile.max_weight * 100).toFixed(0)}%</div>
                  <div>Min Stake: {profile.min_stake} TAO</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );

  const renderChatTab = () => (
    <div className="space-y-6">
      {/* Chat Interface */}
      <div className="bg-white rounded-lg shadow">
        <div className="p-4 border-b border-gray-200">
          <h3 className="text-lg font-medium text-gray-900 flex items-center">
            <MessageCircle className="h-5 w-5 mr-2 text-blue-500" />
            Rebalancing Strategy Chat
          </h3>
          <p className="text-sm text-gray-600 mt-1">
            Discuss your rebalancing strategy with our AI advisor. Get personalized recommendations and explanations.
          </p>
        </div>
        
        {/* Chat Messages */}
        <div className="p-4 h-96 overflow-y-auto bg-gray-50">
          {chatMessages.length === 0 ? (
            <div className="text-center text-gray-500 mt-8">
              <MessageCircle className="h-12 w-12 mx-auto mb-4 text-gray-300" />
              <p className="text-lg font-medium">Start a conversation</p>
              <p className="text-sm">Ask about your portfolio, rebalancing strategies, or get recommendations.</p>
              <div className="mt-4 space-y-2 text-left max-w-md mx-auto">
                <p className="text-xs text-gray-400">Try asking:</p>
                <div className="space-y-1 text-xs">
                  <p>• "Analyze my current portfolio"</p>
                  <p>• "What's the best rebalancing strategy for me?"</p>
                  <p>• "Should I rebalance now?"</p>
                  <p>• "Explain the risks of my current allocation"</p>
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-4">
              {chatMessages.map((message) => (
                <div key={message.id} className={`flex ${message.type === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-3xl p-3 rounded-lg ${
                    message.type === 'user' 
                      ? 'bg-blue-500 text-white' 
                      : message.type === 'error'
                      ? 'bg-red-100 text-red-800 border border-red-200'
                      : 'bg-white text-gray-800 border border-gray-200'
                  }`}>
                    <div className="whitespace-pre-wrap">{message.content}</div>
                    <div className={`text-xs mt-2 ${
                      message.type === 'user' ? 'text-blue-100' : 'text-gray-500'
                    }`}>
                      {new Date(message.timestamp).toLocaleTimeString()}
                    </div>
                    {message.suggestions && message.suggestions.length > 0 && (
                      <div className="mt-3 space-y-1">
                        <p className="text-xs font-medium text-gray-600">Suggestions:</p>
                        {message.suggestions.map((suggestion, idx) => (
                          <button
                            key={idx}
                            onClick={() => setChatInput(suggestion)}
                            className="block text-xs text-blue-600 hover:text-blue-800 underline"
                          >
                            {suggestion}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              {chatLoading && (
                <div className="flex justify-start">
                  <div className="bg-white text-gray-800 border border-gray-200 p-3 rounded-lg">
                    <div className="flex items-center space-x-2">
                      <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-500"></div>
                      <span className="text-sm">Agent is thinking...</span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
        
        {/* Chat Input */}
        <div className="p-4 border-t border-gray-200">
          <div className="flex space-x-2">
            <textarea
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
              onKeyPress={handleChatKeyPress}
              placeholder="Ask about your portfolio, rebalancing strategies, or get recommendations..."
              className="flex-1 p-3 border border-gray-300 rounded-lg resize-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              rows="2"
              disabled={chatLoading}
            />
            <button
              onClick={sendChatMessage}
              disabled={!chatInput.trim() || chatLoading}
              className="px-4 py-2 bg-blue-500 text-white rounded-lg hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed flex items-center"
            >
              <Send className="h-4 w-4" />
            </button>
          </div>
          <div className="mt-2 text-xs text-gray-500">
            Press Enter to send, Shift+Enter for new line
          </div>
        </div>
      </div>
    </div>
  );

  const renderOperationsTab = () => (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-4">
        <h3 className="text-lg font-medium text-gray-900 mb-4">Planned Operations</h3>
        {plannedOps.length === 0 ? (
          <div className="text-center text-gray-500 py-8">No planned operations</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Netuid</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Operation</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Amount</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {plannedOps.map((op, index) => (
                  <tr key={index} className="hover:bg-gray-50">
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {op.netuid || 'N/A'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {op.operation || op.action}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-900">
                      {formatCurrency(op.amount || op.amount_tao)}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={`inline-flex px-2 py-1 text-xs font-semibold rounded-full ${
                        op.status === 'completed' ? 'bg-green-100 text-green-800' :
                        op.status === 'pending' ? 'bg-yellow-100 text-yellow-800' :
                        'bg-gray-100 text-gray-800'
                      }`}>
                        {op.status || 'planned'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white rounded-lg shadow p-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <PieChart className="w-6 h-6 text-blue-600" />
            <h2 className="text-xl font-semibold text-gray-900">Portfolio Dashboard</h2>
            {lastUpdated && (
              <span className="text-sm text-gray-500">
                Updated: {new Date(lastUpdated).toLocaleTimeString()}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="bg-white rounded-lg shadow">
        <div className="border-b border-gray-200">
          <nav className="-mb-px flex space-x-8 px-4">
            {tabs.map(tab => {
              const Icon = tab.icon;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`py-4 px-1 border-b-2 font-medium text-sm flex items-center space-x-2 ${
                    activeTab === tab.id
                      ? 'border-blue-500 text-blue-600'
                      : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </nav>
        </div>
        
        <div className="p-6">
          {activeTab === 'overview' && renderOverviewTab()}
          {activeTab === 'rebalance' && renderRebalanceTab()}
          {activeTab === 'chat' && renderChatTab()}
          {activeTab === 'risk' && renderRiskTab()}
          {activeTab === 'operations' && renderOperationsTab()}
        </div>
      </div>
    </div>
  );
};

export default PortfolioUnifiedDashboard;
