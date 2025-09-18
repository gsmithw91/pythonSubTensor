import React, { useState, useEffect } from 'react';
import { 
  Brain, 
  TrendingUp, 
  AlertTriangle, 
  Play, 
  Pause, 
  RefreshCw, 
  Target,
  Shield,
  Zap,
  BarChart3
} from 'lucide-react';

const TradingAdvisorPanel = () => {
  const [tradingMode, setTradingMode] = useState('manual');
  const [advice, setAdvice] = useState(null);
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState('');
  const [riskLevel, setRiskLevel] = useState('MEDIUM');
  const [confidence, setConfidence] = useState(0);
  const [autoRefresh, setAutoRefresh] = useState(false);

  const predefinedQueries = [
    "What should I trade today based on current market conditions?",
    "Should I rebalance my portfolio now?", 
    "Which subnets show the best opportunities?",
    "Is now a good time to increase my TAO position?",
    "What are the current market risks I should be aware of?"
  ];

  const getTradingAdvice = async (tradingQuery = null) => {
    const queryToUse = tradingQuery || query || predefinedQueries[0];
    setLoading(true);
    
    try {
      const response = await fetch('/api/trading-advisor', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: queryToUse,
          mode: tradingMode
        })
      });
      
      if (response.ok) {
        const result = await response.json();
        setAdvice(result);
        setConfidence(result.confidence_score || 0);
        setRiskLevel(result.risk_assessment?.risk_level || 'MEDIUM');
      } else {
        console.error('Failed to get trading advice');
      }
    } catch (error) {
      console.error('Error getting trading advice:', error);
    } finally {
      setLoading(false);
    }
  };

  const toggleTradingMode = () => {
    const newMode = tradingMode === 'manual' ? 'automated' : 'manual';
    setTradingMode(newMode);
  };

  const toggleAutoRefresh = () => {
    setAutoRefresh(!autoRefresh);
  };

  const getRiskLevelColor = (level) => {
    switch (level) {
      case 'LOW': return 'text-green-600';
      case 'MEDIUM': return 'text-yellow-600';
      case 'HIGH': return 'text-red-600';
      default: return 'text-gray-600';
    }
  };

  const getConfidenceColor = (score) => {
    if (score >= 80) return 'text-green-600';
    if (score >= 60) return 'text-yellow-600';
    return 'text-red-600';
  };

  useEffect(() => {
    if (autoRefresh) {
      const interval = setInterval(() => {
        getTradingAdvice();
      }, 300000); // Refresh every 5 minutes
      return () => clearInterval(interval);
    }
  }, [autoRefresh, query, tradingMode]);

  return (
    <div className="bg-white rounded-lg shadow-sm border p-6">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center space-x-3">
          <Brain className="w-6 h-6 text-blue-600" />
          <h2 className="text-xl font-semibold text-gray-900">AI Trading Advisor</h2>
        </div>
        
        <div className="flex items-center space-x-3">
          {/* Trading Mode Toggle */}
          <div className="flex items-center space-x-2">
            <span className="text-sm text-gray-600">Mode:</span>
            <button
              onClick={toggleTradingMode}
              className={`px-3 py-1 rounded-full text-sm font-medium transition-colors ${
                tradingMode === 'manual' 
                  ? 'bg-blue-100 text-blue-800 border border-blue-200' 
                  : 'bg-green-100 text-green-800 border border-green-200'
              }`}
            >
              {tradingMode === 'manual' ? (
                <span className="flex items-center space-x-1">
                  <Pause className="w-3 h-3" />
                  <span>Manual</span>
                </span>
              ) : (
                <span className="flex items-center space-x-1">
                  <Play className="w-3 h-3" />
                  <span>Auto</span>
                </span>
              )}
            </button>
          </div>

          {/* Auto Refresh Toggle */}
          <button
            onClick={toggleAutoRefresh}
            className={`p-2 rounded-lg transition-colors ${
              autoRefresh 
                ? 'bg-green-100 text-green-600 border border-green-200' 
                : 'bg-gray-100 text-gray-600 border border-gray-200'
            }`}
          >
            <RefreshCw className={`w-4 h-4 ${autoRefresh ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Query Input */}
      <div className="mb-6">
        <label className="block text-sm font-medium text-gray-700 mb-2">
          Ask your trading question:
        </label>
        <div className="flex space-x-2">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="What should I trade today?"
            className="flex-1 px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            onClick={() => getTradingAdvice()}
            disabled={loading}
            className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center space-x-2"
          >
            {loading ? (
              <RefreshCw className="w-4 h-4 animate-spin" />
            ) : (
              <Brain className="w-4 h-4" />
            )}
            <span>{loading ? 'Thinking...' : 'Get Advice'}</span>
          </button>
        </div>

        {/* Quick Query Buttons */}
        <div className="mt-3 flex flex-wrap gap-2">
          {predefinedQueries.map((q, index) => (
            <button
              key={index}
              onClick={() => getTradingAdvice(q)}
              className="text-xs px-2 py-1 bg-gray-100 text-gray-700 rounded-full hover:bg-gray-200 transition-colors"
            >
              {q.length > 40 ? `${q.substring(0, 40)}...` : q}
            </button>
          ))}
        </div>
      </div>

      {/* Advice Display */}
      {advice && (
        <div className="space-y-6">
          {/* Status Bar */}
          <div className="flex items-center justify-between p-4 bg-gray-50 rounded-lg">
            <div className="flex items-center space-x-6">
              <div className="flex items-center space-x-2">
                <Target className="w-4 h-4 text-blue-600" />
                <span className="text-sm font-medium">Confidence:</span>
                <span className={`text-sm font-bold ${getConfidenceColor(confidence)}`}>
                  {confidence.toFixed(1)}%
                </span>
              </div>
              
              <div className="flex items-center space-x-2">
                <Shield className="w-4 h-4 text-orange-600" />
                <span className="text-sm font-medium">Risk:</span>
                <span className={`text-sm font-bold ${getRiskLevelColor(riskLevel)}`}>
                  {riskLevel}
                </span>
              </div>
              
              <div className="flex items-center space-x-2">
                <Zap className="w-4 h-4 text-green-600" />
                <span className="text-sm font-medium">Mode:</span>
                <span className="text-sm font-bold text-gray-900 uppercase">
                  {tradingMode}
                </span>
              </div>
            </div>
            
            <div className="text-xs text-gray-500">
              {new Date(advice.timestamp).toLocaleString()}
            </div>
          </div>

          {/* Market Analysis */}
          <div className="border rounded-lg p-4">
            <div className="flex items-center space-x-2 mb-3">
              <BarChart3 className="w-5 h-5 text-blue-600" />
              <h3 className="font-semibold text-gray-900">Market Analysis</h3>
            </div>
            <div className="text-sm text-gray-700 whitespace-pre-wrap">
              {typeof advice.market_analysis === 'string' 
                ? advice.market_analysis 
                : advice.market_analysis?.raw_advice || 'No analysis available'}
            </div>
          </div>

          {/* Recommended Actions */}
          {advice.recommended_actions && advice.recommended_actions.length > 0 && (
            <div className="border rounded-lg p-4">
              <div className="flex items-center space-x-2 mb-3">
                <TrendingUp className="w-5 h-5 text-green-600" />
                <h3 className="font-semibold text-gray-900">Recommended Actions</h3>
              </div>
              <div className="space-y-3">
                {advice.recommended_actions.map((action, index) => (
                  <div key={index} className="flex items-start space-x-3 p-3 bg-gray-50 rounded-md">
                    <div className={`px-2 py-1 rounded text-xs font-medium ${
                      action.action === 'BUY' ? 'bg-green-100 text-green-800' :
                      action.action === 'SELL' ? 'bg-red-100 text-red-800' :
                      'bg-gray-100 text-gray-800'
                    }`}>
                      {action.action}
                    </div>
                    <div className="flex-1">
                      <div className="text-sm font-medium text-gray-900">
                        {action.subnet ? `Subnet ${action.subnet}` : 'General Action'}
                      </div>
                      <div className="text-xs text-gray-600">
                        {action.reasoning}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Risk Assessment */}
          {advice.risk_assessment && (
            <div className="border rounded-lg p-4">
              <div className="flex items-center space-x-2 mb-3">
                <AlertTriangle className="w-5 h-5 text-orange-600" />
                <h3 className="font-semibold text-gray-900">Risk Assessment</h3>
              </div>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-gray-600">Overall Risk Score:</span>
                  <span className={`font-medium ${getRiskLevelColor(riskLevel)}`}>
                    {advice.risk_assessment.overall_risk_score?.toFixed(1) || 'N/A'}/100
                  </span>
                </div>
                {advice.risk_assessment.warnings && advice.risk_assessment.warnings.length > 0 && (
                  <div>
                    <span className="text-gray-600">Warnings:</span>
                    <ul className="mt-1 space-y-1">
                      {advice.risk_assessment.warnings.map((warning, index) => (
                        <li key={index} className="text-orange-600 text-xs">• {warning}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Execution Plan */}
          {advice.execution_plan && (
            <div className="border rounded-lg p-4">
              <div className="flex items-center justify-between mb-3">
                <div className="flex items-center space-x-2">
                  <Play className="w-5 h-5 text-purple-600" />
                  <h3 className="font-semibold text-gray-900">Execution Plan</h3>
                </div>
                {tradingMode === 'automated' && (
                  <button className="px-3 py-1 bg-green-600 text-white rounded text-sm hover:bg-green-700">
                    Execute Automatically
                  </button>
                )}
              </div>
              <div className="space-y-2">
                {advice.execution_plan.steps?.map((step, index) => (
                  <div key={index} className="flex items-start space-x-2 text-sm">
                    <span className="text-gray-400">{index + 1}.</span>
                    <span className="text-gray-700">{step}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Next Steps */}
          {advice.next_steps && advice.next_steps.length > 0 && (
            <div className="border rounded-lg p-4">
              <h3 className="font-semibold text-gray-900 mb-3">Next Steps</h3>
              <div className="space-y-2">
                {advice.next_steps.map((step, index) => (
                  <div key={index} className="flex items-start space-x-2 text-sm">
                    <span className="text-blue-600">•</span>
                    <span className="text-gray-700">{step}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {!advice && !loading && (
        <div className="text-center py-8 text-gray-500">
          <Brain className="w-12 h-12 mx-auto mb-3 opacity-50" />
          <p>Ask a trading question to get AI-powered advice</p>
          <p className="text-sm mt-1">Choose manual mode for guidance or auto mode for execution</p>
        </div>
      )}
    </div>
  );
};

export default TradingAdvisorPanel;
