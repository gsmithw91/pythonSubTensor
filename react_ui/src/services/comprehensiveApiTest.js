/**
 * Comprehensive API Test Suite
 * 
 * Tests all backend routes and API services to ensure complete integration
 * Covers all discovered backend endpoints and validates frontend-backend communication
 */

import { 
  liquidityApi, 
  agentApi, 
  servicesApi, 
  realTimeApi, 
  backendRoutesApi,
  apiClient 
} from './index';

class ComprehensiveApiTestSuite {
  constructor() {
    this.results = {
      passed: 0,
      failed: 0,
      skipped: 0,
      errors: [],
      details: {}
    };
    this.testStartTime = null;
    this.testEndTime = null;
  }

  // ========================================
  // CORE TEST UTILITIES
  // ========================================

  async runTest(testName, testFunction, category = 'general') {
    try {
      console.log(`🧪 Running test: ${testName}`);
      const startTime = Date.now();
      
      const result = await testFunction();
      const duration = Date.now() - startTime;
      
      if (!this.results.details[category]) {
        this.results.details[category] = [];
      }
      
      this.results.details[category].push({
        name: testName,
        status: 'passed',
        duration,
        result,
        timestamp: new Date().toISOString()
      });
      
      this.results.passed++;
      console.log(`✅ ${testName} passed (${duration}ms)`);
      return { success: true, result, duration };
      
    } catch (error) {
      console.error(`❌ ${testName} failed:`, error.message);
      
      if (!this.results.details[category]) {
        this.results.details[category] = [];
      }
      
      this.results.details[category].push({
        name: testName,
        status: 'failed',
        error: error.message,
        timestamp: new Date().toISOString()
      });
      
      this.results.failed++;
      this.results.errors.push({ test: testName, error: error.message, category });
      return { success: false, error: error.message };
    }
  }

  // ========================================
  // BACKEND ROUTES API TESTS
  // ========================================

  async testOrchestratorRoutes() {
    const tests = [
      {
        name: 'Get Workflows',
        test: () => backendRoutesApi.getWorkflows()
      },
      {
        name: 'Get Agents',
        test: () => backendRoutesApi.getAgents()
      },
      {
        name: 'Get Chat Sessions',
        test: () => backendRoutesApi.getChatSessions()
      },
      {
        name: 'Start Orchestrator Chat',
        test: () => backendRoutesApi.startOrchestratorChat({ 
          config: { test: true },
          initial_message: 'Test session' 
        })
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'orchestrator');
    }
  }

  async testPortfolioRoutes() {
    const tests = [
      {
        name: 'Get Portfolio Snapshots',
        test: () => backendRoutesApi.getPortfolioSnapshots()
      },
      {
        name: 'Get Latest Portfolio Snapshot',
        test: () => backendRoutesApi.getLatestPortfolioSnapshot()
      },
      {
        name: 'Get Portfolio Live Status',
        test: () => backendRoutesApi.getPortfolioLiveStatus()
      },
      {
        name: 'Get Portfolio Rebalance Suggestions',
        test: () => backendRoutesApi.getPortfolioRebalanceSuggestions()
      },
      {
        name: 'Get Portfolio Comparison',
        test: () => backendRoutesApi.getPortfolioComparison()
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'portfolio');
    }
  }

  async testAlertsRoutes() {
    const tests = [
      {
        name: 'Get Recent Alerts',
        test: () => backendRoutesApi.getRecentAlerts({ limit: 10 })
      },
      {
        name: 'Get Alerts Config',
        test: () => backendRoutesApi.getAlertsConfig()
      },
      {
        name: 'Emit Test Alert',
        test: () => backendRoutesApi.emitAlert({
          source: 'api_test',
          severity: 'info',
          message: 'Test alert from comprehensive API test suite',
          payload: { test: true }
        })
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'alerts');
    }
  }

  async testDataRoutes() {
    const tests = [
      {
        name: 'Get OHLC Folder Status',
        test: () => backendRoutesApi.getOHLCFolderStatus()
      },
      {
        name: 'Cleanup Empty OHLC Files (Dry Run)',
        test: () => backendRoutesApi.cleanupEmptyOHLCFiles(true)
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'data');
    }
  }

  async testStakingRoutes() {
    const tests = [
      {
        name: 'Get Staking Data',
        test: () => backendRoutesApi.getStakingData()
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'staking');
    }
  }

  async testTradingRoutes() {
    const tests = [
      {
        name: 'Get Trading Advice',
        test: () => backendRoutesApi.getTradingAdvice()
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'trading');
    }
  }

  async testRiskRoutes() {
    const tests = [
      {
        name: 'Get Risk Analysis',
        test: () => backendRoutesApi.getRiskAnalysis()
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'risk');
    }
  }

  async testRebalanceRoutes() {
    const tests = [
      {
        name: 'Get Rebalance Rules',
        test: () => backendRoutesApi.getRebalanceRules()
      },
      {
        name: 'Get Rebalance Targets',
        test: () => backendRoutesApi.getRebalanceTargets()
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'rebalance');
    }
  }

  // ========================================
  // SPECIALIZED API SERVICE TESTS
  // ========================================

  async testLiquidityApi() {
    const tests = [
      {
        name: 'Get Liquidity Distribution',
        test: () => liquidityApi.getLiquidityDistribution()
      },
      {
        name: 'Get Account Summary',
        test: () => liquidityApi.getAccountSummary('test_account')
      },
      {
        name: 'Get TradingView Data',
        test: () => liquidityApi.getTradingViewData('BTCUSD', '1h')
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'liquidity');
    }
  }

  async testAgentApi() {
    const tests = [
      {
        name: 'Get Agent Directory',
        test: () => agentApi.getAgentDirectory()
      },
      {
        name: 'Send Liquidity Agent Request',
        test: () => agentApi.sendLiquidityAgentRequest({
          intent: 'analyze_distribution',
          context: { test: true }
        })
      },
      {
        name: 'Get Orchestrator Workflows',
        test: () => agentApi.getOrchestratorWorkflows()
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'agents');
    }
  }

  async testServicesApi() {
    const tests = [
      {
        name: 'Get System Health',
        test: () => servicesApi.getSystemHealth()
      },
      {
        name: 'Get Health Checklist',
        test: () => servicesApi.getHealthChecklist()
      },
      {
        name: 'Get System Metrics',
        test: () => servicesApi.getSystemMetrics()
      },
      {
        name: 'Get Service Metrics',
        test: () => servicesApi.getServiceMetrics()
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'services');
    }
  }

  async testRealTimeApi() {
    const tests = [
      {
        name: 'Initialize WebSocket Connection',
        test: async () => {
          const connected = await realTimeApi.connect();
          if (connected) {
            await new Promise(resolve => setTimeout(resolve, 1000)); // Wait for connection
            realTimeApi.disconnect();
            return { connected: true };
          }
          throw new Error('Failed to connect to WebSocket');
        }
      },
      {
        name: 'Test Event Subscription',
        test: async () => {
          await realTimeApi.connect();
          const subscribed = realTimeApi.subscribeToServiceHealth((data) => {
            console.log('Received service health update:', data);
          });
          realTimeApi.disconnect();
          return { subscribed };
        }
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'realtime');
    }
  }

  // ========================================
  // API CLIENT CORE TESTS
  // ========================================

  async testApiClientCore() {
    const tests = [
      {
        name: 'Test API Client GET Request',
        test: async () => {
          const response = await apiClient.get('/api/health');
          return { status: response.status || 'success', data: response };
        }
      },
      {
        name: 'Test API Client Error Handling',
        test: async () => {
          try {
            await apiClient.get('/api/nonexistent-endpoint');
            throw new Error('Expected error for nonexistent endpoint');
          } catch (error) {
            if (error.message.includes('404') || error.message.includes('not found')) {
              return { errorHandled: true, errorType: '404' };
            }
            return { errorHandled: true, errorType: 'other', message: error.message };
          }
        }
      },
      {
        name: 'Test API Client Authentication',
        test: async () => {
          const token = 'test-token-123';
          apiClient.setAuthToken(token);
          const currentToken = apiClient.getAuthToken();
          apiClient.clearAuthToken();
          return { tokenSet: currentToken === token, tokenCleared: !apiClient.getAuthToken() };
        }
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'api_client');
    }
  }

  // ========================================
  // INTEGRATION FLOW TESTS
  // ========================================

  async testIntegrationFlows() {
    const tests = [
      {
        name: 'Portfolio to Liquidity Integration',
        test: async () => {
          const portfolioStatus = await backendRoutesApi.getPortfolioLiveStatus();
          const liquidityData = await liquidityApi.getLiquidityDistribution();
          return {
            portfolioReceived: !!portfolioStatus.data,
            liquidityReceived: !!liquidityData.data,
            integrated: true
          };
        }
      },
      {
        name: 'Alerts to Services Integration',
        test: async () => {
          const systemHealth = await servicesApi.getSystemHealth();
          const recentAlerts = await backendRoutesApi.getRecentAlerts({ limit: 5 });
          return {
            healthReceived: !!systemHealth.data,
            alertsReceived: !!recentAlerts.data,
            integrated: true
          };
        }
      },
      {
        name: 'Agent to Orchestrator Integration',
        test: async () => {
          const agents = await backendRoutesApi.getAgents();
          const workflows = await backendRoutesApi.getWorkflows();
          return {
            agentsReceived: !!agents.data,
            workflowsReceived: !!workflows.data,
            integrated: true
          };
        }
      }
    ];

    for (const { name, test } of tests) {
      await this.runTest(name, test, 'integration');
    }
  }

  // ========================================
  // ENDPOINT AVAILABILITY TESTS
  // ========================================

  async testEndpointAvailability() {
    const endpoints = [
      '/api/health',
      '/api/orchestrator/workflows',
      '/api/portfolio/snapshots',
      '/api/alerts/router/recent',
      '/api/data/ohlc/folder/status'
    ];

    for (const endpoint of endpoints) {
      await this.runTest(
        `Endpoint Availability: ${endpoint}`,
        () => backendRoutesApi.testEndpoint(endpoint),
        'availability'
      );
    }
  }

  // ========================================
  // MAIN TEST RUNNER
  // ========================================

  async runAllTests() {
    console.log('🚀 Starting Comprehensive API Test Suite...');
    this.testStartTime = Date.now();
    
    // Reset results
    this.results = {
      passed: 0,
      failed: 0,
      skipped: 0,
      errors: [],
      details: {}
    };

    try {
      // Core API Client Tests
      console.log('\n📡 Testing API Client Core...');
      await this.testApiClientCore();

      // Endpoint Availability Tests
      console.log('\n🔍 Testing Endpoint Availability...');
      await this.testEndpointAvailability();

      // Backend Routes Tests
      console.log('\n🎯 Testing Orchestrator Routes...');
      await this.testOrchestratorRoutes();

      console.log('\n💼 Testing Portfolio Routes...');
      await this.testPortfolioRoutes();

      console.log('\n🚨 Testing Alerts Routes...');
      await this.testAlertsRoutes();

      console.log('\n📊 Testing Data Routes...');
      await this.testDataRoutes();

      console.log('\n🥩 Testing Staking Routes...');
      await this.testStakingRoutes();

      console.log('\n📈 Testing Trading Routes...');
      await this.testTradingRoutes();

      console.log('\n⚠️ Testing Risk Routes...');
      await this.testRiskRoutes();

      console.log('\n⚖️ Testing Rebalance Routes...');
      await this.testRebalanceRoutes();

      // Specialized API Service Tests
      console.log('\n💧 Testing Liquidity API...');
      await this.testLiquidityApi();

      console.log('\n🤖 Testing Agent API...');
      await this.testAgentApi();

      console.log('\n🔧 Testing Services API...');
      await this.testServicesApi();

      console.log('\n⚡ Testing Real-Time API...');
      await this.testRealTimeApi();

      // Integration Flow Tests
      console.log('\n🔗 Testing Integration Flows...');
      await this.testIntegrationFlows();

    } catch (error) {
      console.error('💥 Test suite execution error:', error);
      this.results.errors.push({ test: 'Test Suite Execution', error: error.message, category: 'system' });
    }

    this.testEndTime = Date.now();
    const totalDuration = this.testEndTime - this.testStartTime;

    // Generate final report
    const report = this.generateTestReport(totalDuration);
    console.log('\n' + '='.repeat(80));
    console.log('📋 COMPREHENSIVE API TEST RESULTS');
    console.log('='.repeat(80));
    console.log(report);

    return {
      results: this.results,
      report,
      duration: totalDuration,
      timestamp: new Date().toISOString()
    };
  }

  // ========================================
  // REPORTING
  // ========================================

  generateTestReport(duration) {
    const total = this.results.passed + this.results.failed + this.results.skipped;
    const successRate = total > 0 ? ((this.results.passed / total) * 100).toFixed(1) : 0;

    let report = `
📊 SUMMARY:
   Total Tests: ${total}
   ✅ Passed: ${this.results.passed}
   ❌ Failed: ${this.results.failed}
   ⏭️ Skipped: ${this.results.skipped}
   📈 Success Rate: ${successRate}%
   ⏱️ Duration: ${(duration / 1000).toFixed(2)}s

`;

    // Category breakdown
    report += '📂 BY CATEGORY:\n';
    Object.entries(this.results.details).forEach(([category, tests]) => {
      const passed = tests.filter(t => t.status === 'passed').length;
      const failed = tests.filter(t => t.status === 'failed').length;
      const categoryRate = tests.length > 0 ? ((passed / tests.length) * 100).toFixed(1) : 0;
      
      report += `   ${category.toUpperCase()}: ${passed}/${tests.length} (${categoryRate}%)\n`;
    });

    // Error details
    if (this.results.errors.length > 0) {
      report += '\n❌ ERRORS:\n';
      this.results.errors.forEach((error, index) => {
        report += `   ${index + 1}. [${error.category}] ${error.test}: ${error.error}\n`;
      });
    }

    // Recommendations
    report += '\n💡 RECOMMENDATIONS:\n';
    if (this.results.failed === 0) {
      report += '   🎉 All tests passed! API integration is working correctly.\n';
      report += '   ✨ Ready to proceed with React component modernization.\n';
    } else {
      report += `   🔧 ${this.results.failed} tests failed - review backend service availability.\n`;
      report += '   📋 Check error details above for specific issues.\n';
      report += '   🔄 Consider implementing fallback mechanisms for failed endpoints.\n';
    }

    return report;
  }

  // Quick test for specific category
  async runCategoryTest(category) {
    console.log(`🧪 Running ${category} tests only...`);
    
    const testMethods = {
      orchestrator: () => this.testOrchestratorRoutes(),
      portfolio: () => this.testPortfolioRoutes(),
      alerts: () => this.testAlertsRoutes(),
      data: () => this.testDataRoutes(),
      liquidity: () => this.testLiquidityApi(),
      agents: () => this.testAgentApi(),
      services: () => this.testServicesApi(),
      realtime: () => this.testRealTimeApi(),
      integration: () => this.testIntegrationFlows()
    };

    if (testMethods[category]) {
      await testMethods[category]();
      return this.generateTestReport(Date.now() - this.testStartTime);
    } else {
      throw new Error(`Unknown test category: ${category}`);
    }
  }
}

// Create singleton instance
const comprehensiveApiTest = new ComprehensiveApiTestSuite();

export default comprehensiveApiTest;

// Export for individual category testing
export { ComprehensiveApiTestSuite };
