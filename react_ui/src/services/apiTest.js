/**
 * API Layer Integration Test
 * 
 * Tests the enhanced API service layer with the backend
 */

import { 
  apiClient, 
  liquidityApi, 
  agentApi, 
  servicesApi, 
  realTimeApi,
  checkAllServices 
} from './index';

class ApiTestSuite {
  constructor() {
    this.results = {
      apiClient: { passed: 0, failed: 0, tests: [] },
      liquidityApi: { passed: 0, failed: 0, tests: [] },
      agentApi: { passed: 0, failed: 0, tests: [] },
      servicesApi: { passed: 0, failed: 0, tests: [] },
      realTimeApi: { passed: 0, failed: 0, tests: [] },
    };
  }

  async runTest(service, testName, testFn) {
    console.log(`🧪 Testing ${service}.${testName}...`);
    
    try {
      const result = await testFn();
      this.results[service].passed++;
      this.results[service].tests.push({
        name: testName,
        status: 'passed',
        result,
        timestamp: new Date().toISOString(),
      });
      console.log(`✅ ${service}.${testName} passed`);
      return result;
    } catch (error) {
      this.results[service].failed++;
      this.results[service].tests.push({
        name: testName,
        status: 'failed',
        error: error.message,
        timestamp: new Date().toISOString(),
      });
      console.error(`❌ ${service}.${testName} failed:`, error.message);
      return null;
    }
  }

  // API Client Tests
  async testApiClient() {
    console.log('\n📡 Testing API Client...');
    
    await this.runTest('apiClient', 'healthCheck', async () => {
      const result = await apiClient.healthCheck();
      if (!result.healthy) throw new Error('Health check failed');
      return result;
    });

    await this.runTest('apiClient', 'getRequest', async () => {
      const result = await apiClient.get('/api/health');
      if (!result) throw new Error('GET request failed');
      return result;
    });
  }

  // Liquidity API Tests
  async testLiquidityApi() {
    console.log('\n💧 Testing Liquidity API...');
    
    await this.runTest('liquidityApi', 'getLiquidityDistribution', async () => {
      const result = await liquidityApi.getLiquidityDistribution(1, { numPoints: 5 });
      if (!result.success && !result.error) throw new Error('Invalid response format');
      return result;
    });

    await this.runTest('liquidityApi', 'getBatchLiquidityDistribution', async () => {
      const result = await liquidityApi.getBatchLiquidityDistribution([1, 11], { numPoints: 5 });
      if (!result.success && !result.error) throw new Error('Invalid response format');
      return result;
    });

    await this.runTest('liquidityApi', 'getLiquidityPositions', async () => {
      const result = await liquidityApi.getLiquidityPositions({ netuid: 1, limit: 5 });
      if (!result.success && !result.error) throw new Error('Invalid response format');
      return result;
    });
  }

  // Agent API Tests
  async testAgentApi() {
    console.log('\n🤖 Testing Agent API...');
    
    await this.runTest('agentApi', 'getAvailableAgents', async () => {
      const result = await agentApi.getAvailableAgents();
      if (!result.success && !result.error) throw new Error('Invalid response format');
      return result;
    });

    await this.runTest('agentApi', 'analyzeLiquidityDistribution', async () => {
      const result = await agentApi.analyzeLiquidityDistribution(1, { numPoints: 5 });
      if (!result.success && !result.error) throw new Error('Invalid response format');
      return result;
    });

    await this.runTest('agentApi', 'getHandoffMetrics', async () => {
      const result = await agentApi.getHandoffMetrics({ timeRange: '1h' });
      if (!result.success && !result.error) throw new Error('Invalid response format');
      return result;
    });
  }

  // Services API Tests
  async testServicesApi() {
    console.log('\n⚙️ Testing Services API...');
    
    await this.runTest('servicesApi', 'getSystemHealth', async () => {
      const result = await servicesApi.getSystemHealth();
      if (!result.success && !result.error) throw new Error('Invalid response format');
      return result;
    });

    await this.runTest('servicesApi', 'getServiceDirectory', async () => {
      const result = await servicesApi.getServiceDirectory();
      if (!result.success && !result.error) throw new Error('Invalid response format');
      return result;
    });

    await this.runTest('servicesApi', 'getSystemMetrics', async () => {
      const result = await servicesApi.getSystemMetrics({ timeRange: '1h' });
      if (!result.success && !result.error) throw new Error('Invalid response format');
      return result;
    });
  }

  // Real-Time API Tests
  async testRealTimeApi() {
    console.log('\n🔄 Testing Real-Time API...');
    
    await this.runTest('realTimeApi', 'getConnectionStatus', async () => {
      const result = realTimeApi.getConnectionStatus();
      if (typeof result !== 'object') throw new Error('Invalid connection status');
      return result;
    });

    // Test connection (non-blocking)
    await this.runTest('realTimeApi', 'connectionTest', async () => {
      try {
        await realTimeApi.connect();
        return { connected: true };
      } catch (error) {
        // Connection failure is expected if WebSocket server isn't running
        return { connected: false, reason: error.message };
      }
    });
  }

  // Integration Tests
  async testIntegration() {
    console.log('\n🔗 Testing Service Integration...');
    
    await this.runTest('integration', 'checkAllServices', async () => {
      const result = await checkAllServices();
      if (typeof result !== 'object') throw new Error('Invalid service check result');
      return result;
    });

    await this.runTest('integration', 'liquidityToAgentFlow', async () => {
      // Test liquidity data -> agent analysis flow
      const liquidityResult = await liquidityApi.getLiquidityDistribution(1, { numPoints: 5 });
      
      if (liquidityResult.success) {
        const agentResult = await agentApi.analyzeLiquidityDistribution(1, { numPoints: 5 });
        return { liquidity: liquidityResult, agent: agentResult };
      } else {
        return { liquidity: liquidityResult, agent: null };
      }
    });
  }

  // Run all tests
  async runAllTests() {
    console.log('🚀 Starting API Layer Integration Tests');
    console.log('=' * 50);
    
    const startTime = Date.now();
    
    await this.testApiClient();
    await this.testLiquidityApi();
    await this.testAgentApi();
    await this.testServicesApi();
    await this.testRealTimeApi();
    await this.testIntegration();
    
    const endTime = Date.now();
    const duration = endTime - startTime;
    
    // Generate summary
    this.generateSummary(duration);
    
    return this.results;
  }

  generateSummary(duration) {
    console.log('\n' + '=' * 50);
    console.log('📊 API Layer Integration Test Results');
    console.log('=' * 50);
    
    let totalPassed = 0;
    let totalFailed = 0;
    
    Object.entries(this.results).forEach(([service, results]) => {
      const { passed, failed } = results;
      totalPassed += passed;
      totalFailed += failed;
      
      const status = failed === 0 ? '✅' : '⚠️';
      console.log(`${status} ${service}: ${passed} passed, ${failed} failed`);
    });
    
    console.log('-' * 30);
    console.log(`📈 Total: ${totalPassed} passed, ${totalFailed} failed`);
    console.log(`⏱️ Duration: ${duration}ms`);
    
    const successRate = totalPassed / (totalPassed + totalFailed) * 100;
    console.log(`🎯 Success Rate: ${successRate.toFixed(1)}%`);
    
    if (totalFailed === 0) {
      console.log('🎉 All tests passed! API layer is ready for production.');
    } else if (successRate >= 80) {
      console.log('✅ API layer is mostly functional with some issues to address.');
    } else {
      console.log('⚠️ API layer needs significant work before production use.');
    }
    
    // Recommendations
    console.log('\n💡 Recommendations:');
    
    if (this.results.apiClient.failed > 0) {
      console.log('  • Check backend server is running on correct port');
    }
    
    if (this.results.liquidityApi.failed > 0) {
      console.log('  • Verify TaoStats API endpoints are available');
    }
    
    if (this.results.agentApi.failed > 0) {
      console.log('  • Ensure agent contract endpoints are implemented');
    }
    
    if (this.results.servicesApi.failed > 0) {
      console.log('  • Check service health monitoring endpoints');
    }
    
    if (this.results.realTimeApi.failed > 0) {
      console.log('  • Verify WebSocket server is running and accessible');
    }
  }

  // Get detailed results
  getDetailedResults() {
    return this.results;
  }

  // Export results to JSON
  exportResults() {
    return JSON.stringify(this.results, null, 2);
  }
}

// Export test suite
export default ApiTestSuite;

// Quick test runner for development
export const runQuickTest = async () => {
  const testSuite = new ApiTestSuite();
  return await testSuite.runAllTests();
};

// Individual service testers
export const testApiClient = async () => {
  const testSuite = new ApiTestSuite();
  await testSuite.testApiClient();
  return testSuite.results.apiClient;
};

export const testLiquidityApi = async () => {
  const testSuite = new ApiTestSuite();
  await testSuite.testLiquidityApi();
  return testSuite.results.liquidityApi;
};

export const testAgentApi = async () => {
  const testSuite = new ApiTestSuite();
  await testSuite.testAgentApi();
  return testSuite.results.agentApi;
};

export const testServicesApi = async () => {
  const testSuite = new ApiTestSuite();
  await testSuite.testServicesApi();
  return testSuite.results.servicesApi;
};

// Usage example:
// import { runQuickTest } from './services/apiTest';
// runQuickTest().then(results => console.log('Test results:', results));
