/**
 * Modernized App Component
 * Integrates the new service architecture with ServiceProvider and consolidated components
 */

import React, { useState, useEffect } from 'react';
// Routing primitives are currently unused; kept minimal imports only when needed
import { Server, Bell, Bot, BarChart3 } from 'lucide-react';

// Core Components
import ServiceProvider from './components/core/ServiceProvider';
import ErrorBoundary from './components/common/ErrorBoundary';

// Dashboard Components
import SystemDashboard from './components/dashboard/SystemDashboard';
import AgentDashboard from './components/dashboard/AgentDashboard';

// Feature Components
import AlertsDashboard from './components/features/alerts/AlertsDashboard';

// Existing Components (to be gradually migrated)
import PortfolioUnifiedDashboard from './components/portfolio/PortfolioUnifiedDashboard';
import StrategyDashboard from './components/strategy/StrategyDashboard';
import ReturnsSummaryPage from './components/data/ReturnsSummaryPage';
import ServicesDashboard from './components/services/ServicesDashboard';

// Utils and Context
import { AppContext } from './context/AppContext';
import { appLogger } from './utils/logger';

const App = () => {
  appLogger.info('Modernized App initializing');

  // Core app state
  const [activeTab, setActiveTab] = useState('system'); // Default to system dashboard
  const [isSidebarOpen, setIsSidebarOpen] = useState(() => {
    try { 
      const v = localStorage.getItem('sidebar_open'); 
      if (v != null) return v === '1'; 
    } catch {}
    return true;
  });

  // Legacy state (to be migrated)
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [selectedFilePath, setSelectedFilePath] = useState(null);
  const [selectedWorkflow, setSelectedWorkflow] = useState(null);
  const [lastFrontendPayload, setLastFrontendPayload] = useState(null);
  const [alertsCount, setAlertsCount] = useState(0);

  // Persist sidebar state
  useEffect(() => {
    try {
      localStorage.setItem('sidebar_open', isSidebarOpen ? '1' : '0');
    } catch (e) {
      appLogger.warn('Failed to persist sidebar state:', e);
    }
  }, [isSidebarOpen]);

  // Navigation items for the new architecture
  const navigationItems = [
    {
      id: 'system',
      name: 'System Health',
      icon: Server,
      component: SystemDashboard,
      description: 'Service health and system overview'
    },
    {
      id: 'agents',
      name: 'Agent Control',
      icon: Bot,
      component: AgentDashboard,
      description: 'Agent orchestration and management'
    },
    {
      id: 'alerts',
      name: 'Alerts',
      icon: Bell,
      component: AlertsDashboard,
      description: 'Alert management and monitoring'
    },
    {
      id: 'portfolio',
      name: 'Portfolio',
      icon: BarChart3,
      component: PortfolioUnifiedDashboard,
      description: 'Portfolio management and rebalancing'
    },
    {
      id: 'strategy',
      name: 'Strategy',
      icon: BarChart3,
      component: StrategyDashboard,
      description: 'Strategy development and backtesting'
    },
    {
      id: 'returns',
      name: 'Returns',
      icon: BarChart3,
      component: ReturnsSummaryPage,
      description: 'Returns analysis and performance'
    },
    {
      id: 'services',
      name: 'Legacy Services',
      icon: Server,
      component: ServicesDashboard,
      description: 'Legacy services dashboard'
    }
  ];

  const activeNavItem = navigationItems.find(item => item.id === activeTab);
  const ActiveComponent = activeNavItem?.component || SystemDashboard;

  // Legacy context value (for backward compatibility)
  const legacyContextValue = {
    // State
    messages,
    setMessages,
    inputMessage,
    setInputMessage,
    selectedFilePath,
    setSelectedFilePath,
    selectedWorkflow,
    setSelectedWorkflow,
    activeTab,
    setActiveTab,
    lastFrontendPayload,
    setLastFrontendPayload,
    alertsCount,
    setAlertsCount,

    // Legacy functions (stubs for compatibility)
    addMessage: (message) => setMessages(prev => [...prev, message]),
    handleKeyPress: () => {},
    sendMessage: () => {},
    executeCommand: () => {},
    copyCommand: () => {},
    quickActions: [],
    messagesEndRef: { current: null },
    genSummaryLoading: false,
    genSummaryMsg: '',
    setGenSummaryLoading: () => {},
    setGenSummaryMsg: () => {},
    isConnected: false,
    orchestratorApi: null
  };

  return (
    <ErrorBoundary>
      <ServiceProvider>
        <AppContext.Provider value={legacyContextValue}>
          <div className="flex h-screen bg-gray-50">
            {/* Sidebar */}
            <div className={`${isSidebarOpen ? 'w-64' : 'w-16'} transition-all duration-300 bg-white shadow-lg`}>
              <div className="p-4">
                <div className="flex items-center space-x-3">
                  <Server className="w-8 h-8 text-blue-600" />
                  {isSidebarOpen && (
                    <h1 className="text-xl font-bold text-gray-900">Bittensor</h1>
                  )}
                </div>
              </div>

              {/* Navigation */}
              <nav className="mt-8">
                <div className="px-4 space-y-2">
                  {navigationItems.map((item) => (
                    <button
                      key={item.id}
                      onClick={() => setActiveTab(item.id)}
                      className={`w-full flex items-center space-x-3 px-3 py-2 rounded-lg transition-colors ${
                        activeTab === item.id
                          ? 'bg-blue-100 text-blue-700'
                          : 'text-gray-600 hover:bg-gray-100 hover:text-gray-900'
                      }`}
                      title={!isSidebarOpen ? item.name : ''}
                    >
                      <item.icon className="w-5 h-5" />
                      {isSidebarOpen && (
                        <div className="flex-1 text-left">
                          <p className="font-medium">{item.name}</p>
                          <p className="text-xs text-gray-500">{item.description}</p>
                        </div>
                      )}
                    </button>
                  ))}
                </div>
              </nav>

              {/* Sidebar Toggle */}
              <div className="absolute bottom-4 left-4">
                <button
                  onClick={() => setIsSidebarOpen(!isSidebarOpen)}
                  className="p-2 rounded-lg bg-gray-100 hover:bg-gray-200 transition-colors"
                >
                  <Server className="w-4 h-4" />
                </button>
              </div>
            </div>

            {/* Main Content */}
            <div className="flex-1 flex flex-col overflow-hidden">
              {/* Header */}
              <header className="bg-white shadow-sm border-b border-gray-200 px-6 py-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h1 className="text-2xl font-bold text-gray-900">
                      {activeNavItem?.name || 'Dashboard'}
                    </h1>
                    <p className="text-sm text-gray-600">
                      {activeNavItem?.description || 'System overview and management'}
                    </p>
                  </div>
                  
                  {/* Header Actions */}
                  <div className="flex items-center space-x-4">
                    {/* Service Status Indicator */}
                    <div className="flex items-center space-x-2">
                      <div className="w-2 h-2 bg-green-500 rounded-full"></div>
                      <span className="text-sm text-gray-600">Services Online</span>
                    </div>
                    
                    {/* Alerts Badge */}
                    <div className="relative">
                      <Bell className="w-5 h-5 text-gray-600" />
                      {alertsCount > 0 && (
                        <span className="absolute -top-1 -right-1 w-4 h-4 bg-red-500 text-white text-xs rounded-full flex items-center justify-center">
                          {alertsCount > 9 ? '9+' : alertsCount}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              </header>

              {/* Page Content */}
              <main className="flex-1 overflow-auto p-6">
                <ErrorBoundary>
                  <ActiveComponent />
                </ErrorBoundary>
              </main>
            </div>
          </div>
        </AppContext.Provider>
      </ServiceProvider>
    </ErrorBoundary>
  );
};

export default App;
