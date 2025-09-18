/**
 * TaoStats Liquidity API Service
 * 
 * Handles all TaoStats liquidity-related API calls with the enhanced backend
 * Provides clean interface for React components to access liquidity data
 */

import apiClient from './apiClient';

class LiquidityApiService {
  constructor() {
    this.baseEndpoint = '/api/liquidity';
  }

  // Liquidity Distribution
  async getLiquidityDistribution(netuid, options = {}) {
    const { numPoints = 200, forceRefresh = false } = options;
    
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/distribution/${netuid}`, {
        num_points: numPoints,
        force_refresh: forceRefresh,
      });
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Batch liquidity distribution for multiple subnets
  async getBatchLiquidityDistribution(subnets, options = {}) {
    const { numPoints = 200, forceRefresh = false } = options;
    
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/distribution/batch`, {
        subnets,
        num_points: numPoints,
        force_refresh: forceRefresh,
      });
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Liquidity Positions
  async getLiquidityPositions(options = {}) {
    const { 
      netuid, 
      status = 'open', 
      limit = 50, 
      offset = 0,
      sortBy = 'created_at',
      sortOrder = 'desc' 
    } = options;
    
    try {
      const params = {
        limit,
        offset,
        sort_by: sortBy,
        sort_order: sortOrder,
      };
      
      if (netuid) params.netuid = netuid;
      if (status) params.status = status;
      
      const data = await apiClient.get(`${this.baseEndpoint}/positions`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Individual position details
  async getPositionDetails(positionId) {
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/positions/${positionId}`);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Position Events
  async getPositionEvents(options = {}) {
    const { 
      netuid, 
      eventType, 
      limit = 50, 
      offset = 0,
      startDate,
      endDate 
    } = options;
    
    try {
      const params = {
        limit,
        offset,
      };
      
      if (netuid) params.netuid = netuid;
      if (eventType) params.event_type = eventType;
      if (startDate) params.start_date = startDate;
      if (endDate) params.end_date = endDate;
      
      const data = await apiClient.get(`${this.baseEndpoint}/events`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // TradingView Data
  async getTradingViewData(symbol, options = {}) {
    const { 
      resolution = '1h', 
      limit = 100,
      startTime,
      endTime 
    } = options;
    
    try {
      const params = {
        resolution,
        limit,
      };
      
      if (startTime) params.start_time = startTime;
      if (endTime) params.end_time = endTime;
      
      const data = await apiClient.get(`${this.baseEndpoint}/tradingview/${symbol}`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Account History
  async getAccountHistory(address, options = {}) {
    const { 
      limit = 50, 
      offset = 0,
      startDate,
      endDate 
    } = options;
    
    try {
      const params = {
        limit,
        offset,
      };
      
      if (startDate) params.start_date = startDate;
      if (endDate) params.end_date = endDate;
      
      const data = await apiClient.get(`${this.baseEndpoint}/account/${address}/history`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Stake Balance History
  async getStakeBalanceHistory(options = {}) {
    const { 
      address,
      netuid,
      limit = 50, 
      offset = 0,
      startDate,
      endDate 
    } = options;
    
    try {
      const params = {
        limit,
        offset,
      };
      
      if (address) params.address = address;
      if (netuid) params.netuid = netuid;
      if (startDate) params.start_date = startDate;
      if (endDate) params.end_date = endDate;
      
      const data = await apiClient.get(`${this.baseEndpoint}/stake/history`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Liquidity Summary
  async getLiquiditySummary(netuid, options = {}) {
    const { includePositions = true, includeEvents = true } = options;
    
    try {
      const data = await apiClient.get(`${this.baseEndpoint}/summary/${netuid}`, {
        include_positions: includePositions,
        include_events: includeEvents,
      });
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Liquidity Alerts
  async getLiquidityAlerts(options = {}) {
    const { 
      netuid,
      alertType,
      severity,
      limit = 50,
      offset = 0 
    } = options;
    
    try {
      const params = {
        limit,
        offset,
      };
      
      if (netuid) params.netuid = netuid;
      if (alertType) params.alert_type = alertType;
      if (severity) params.severity = severity;
      
      const data = await apiClient.get(`${this.baseEndpoint}/alerts`, params);
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Cross-subnet analysis
  async getCrossSubnetAnalysis(subnets, options = {}) {
    const { 
      analysisType = 'liquidity_comparison',
      includeMetrics = true 
    } = options;
    
    try {
      const data = await apiClient.post(`${this.baseEndpoint}/analysis/cross-subnet`, {
        subnets,
        analysis_type: analysisType,
        include_metrics: includeMetrics,
      });
      
      return {
        success: true,
        data,
        timestamp: new Date().toISOString(),
      };
    } catch (error) {
      return {
        success: false,
        error: error.message,
        code: error.code,
      };
    }
  }

  // Real-time subscription helpers
  subscribeToLiquidityUpdates(netuid, callback) {
    // This will be implemented when WebSocket service is ready
    console.log(`Subscribing to liquidity updates for subnet ${netuid}`);
    // Return unsubscribe function
    return () => {
      console.log(`Unsubscribed from liquidity updates for subnet ${netuid}`);
    };
  }

  // Utility methods
  formatLiquidityData(rawData) {
    if (!rawData || !Array.isArray(rawData)) return [];
    
    return rawData.map(item => ({
      price: parseFloat(item.price || 0),
      liquidity: parseFloat(item.activeLiquidity || 0),
      volume: parseFloat(item.volume || 0),
      timestamp: item.timestamp || new Date().toISOString(),
    }));
  }

  calculateLiquidityMetrics(liquidityData) {
    if (!Array.isArray(liquidityData) || liquidityData.length === 0) {
      return {
        totalLiquidity: 0,
        averagePrice: 0,
        priceRange: { min: 0, max: 0 },
        liquidityConcentration: 0,
      };
    }

    const totalLiquidity = liquidityData.reduce((sum, item) => sum + item.liquidity, 0);
    const prices = liquidityData.map(item => item.price).filter(p => p > 0);
    const averagePrice = prices.length > 0 ? prices.reduce((sum, p) => sum + p, 0) / prices.length : 0;
    const priceRange = {
      min: Math.min(...prices),
      max: Math.max(...prices),
    };

    // Calculate Herfindahl-Hirschman Index for liquidity concentration
    const liquidityShares = liquidityData.map(item => item.liquidity / totalLiquidity);
    const liquidityConcentration = liquidityShares.reduce((sum, share) => sum + (share * share), 0);

    return {
      totalLiquidity,
      averagePrice,
      priceRange,
      liquidityConcentration,
      dataPoints: liquidityData.length,
    };
  }
}

// Create singleton instance
const liquidityApi = new LiquidityApiService();

export default liquidityApi;
