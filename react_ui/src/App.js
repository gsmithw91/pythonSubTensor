import React, { useState, useEffect, useRef } from 'react';
import { Server, Bell } from 'lucide-react';
import Sidebar from './components/common/Sidebar';
import TabRouter from './components/common/TabRouter';
import orchestratorApi from './services/orchestratorApi';
import { extractFrontendPayload, routeFromOutputType, summarizePayloadMessage } from './utils/frontendPayload';
import { buildBackendUrl, getBackendBase } from './utils/backendBase';
import { refreshSubnetNameMap } from './utils/subnetAssets';
import { appLogger, socketLogger, apiLogger } from './utils/logger';
import ErrorBoundary from './components/common/ErrorBoundary';
import { AppContext } from './context/AppContext';

const App = () => {
  appLogger.info('Component initializing');
  
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [selectedFilePath, setSelectedFilePath] = useState(null);
  const [genSummaryLoading, setGenSummaryLoading] = useState(false);
  const [genSummaryMsg, setGenSummaryMsg] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isConnected, setIsConnected] = useState(false);
  const [connectionState, setConnectionState] = useState('offline'); // 'online' | 'reconnecting' | 'offline'
  const [reconnectAttempt, setReconnectAttempt] = useState(0);
  // Track activity count without exposing unused state
  const agentActivityCountRef = useRef(0);
  const [activeTab, setActiveTab] = useState('services'); // Default to services dashboard
  const [selectedWorkflow, setSelectedWorkflow] = useState(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(() => {
    try { const v = localStorage.getItem('sidebar_open'); if (v != null) return v === '1'; } catch {}
    return true;
  });
  const [lastFrontendPayload, setLastFrontendPayload] = useState(null);
  const [alertsCount, setAlertsCount] = useState(0);
  const [activeRiskProfile, setActiveRiskProfile] = useState('');
  const messagesEndRef = useRef(null);
  const socketRef = useRef(null);
  
  appLogger.debug('Initial state', {
    messagesCount: messages.length,
    activeTab,
    isConnected,
    isLoading,
    isSidebarOpen
  });

  const DISABLE_SOCKET = String(process.env.REACT_APP_DISABLE_SOCKET || '').toLowerCase() === '1' || String(process.env.REACT_APP_DISABLE_SOCKET || '').toLowerCase() === 'true';

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => {
    // Preload dynamic subnet names (best-effort, non-blocking)
    try { refreshSubnetNameMap(); } catch (e) {}

    // Initialize socket connection if not disabled
    const initializeSocket = async () => {
      if (DISABLE_SOCKET) {
        appLogger.warn('Socket disabled by REACT_APP_DISABLE_SOCKET');
        return;
      }

      try {
        appLogger.info('Setting up Socket.IO');
        socketRef.current = orchestratorApi.initializeSocket();
        
        if (socketRef.current) {
          setupSocketListeners();
          socketLogger.debug('Socket initialized successfully');
        } else {
          throw new Error('Socket initialization returned null');
        }
      } catch (error) {
        socketLogger.warn('Primary socket init failed, trying fallback', error);
        
        // Fallback to direct socket.io-client import
        try {
          const io = await import('socket.io-client');
          socketRef.current = io.default(getBackendBase(), {
            transports: ['polling', 'websocket'], // Try polling first for better compatibility
            reconnection: true,
            reconnectionAttempts: 5,
            reconnectionDelay: 1000,
            reconnectionDelayMax: 5000,
            timeout: 60000, // Increased timeout to match backend
            randomizationFactor: 0.5,
            upgrade: true,
            rememberUpgrade: false,
            withCredentials: false,
          });
          setupSocketListeners();
          socketLogger.info('Fallback socket connection established');
        } catch (fallbackError) {
          socketLogger.error('All socket initialization methods failed', fallbackError);
        }
      }
    };

    // Initialize services
    initializeSocket();
    fetchOrchestratorStatus();
    fetchActiveRiskProfile();

    // Cleanup function
    return () => {
      if (socketRef.current && !DISABLE_SOCKET) {
        appLogger.info('Cleanup: disconnecting socket');
        socketRef.current.disconnect();
        socketLogger.info('Disconnected during cleanup');
      }
    };
  }, [DISABLE_SOCKET]);

  // Listen for risk profile updates from UI panels
  useEffect(() => {
    const handler = () => fetchActiveRiskProfile();
    window.addEventListener('risk:profile_changed', handler);
    return () => window.removeEventListener('risk:profile_changed', handler);
  }, []);

  // Sync activeTab with URL hash (#/tab/<id>) for deep-linking and persistence
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => {
    // On mount, hydrate tab from URL if present
    const hash = window.location.hash || '';
    const match = hash.match(/#\/?tab\/(\w+)/i);
    if (match && match[1]) {
      setActiveTab(match[1]);
    }

    const onHashChange = () => {
      const h = window.location.hash || '';
      const m = h.match(/#\/?tab\/(\w+)/i);
      if (m && m[1]) {
        setActiveTab(m[1]);
      }
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  useEffect(() => {
    // When tab changes, update hash if different
    const desired = `#/tab/${activeTab}`;
    if (window.location.hash !== desired) {
      window.location.hash = desired;
    }
  }, [activeTab]);

  // Poll recent alerts count
  useEffect(() => {
    let cancelled = false;
    const fetchAlertsCount = async () => {
      try {
        const res = await orchestratorApi.getRecentAlerts({ limit: 20 });
        if (!cancelled && res && res.success) setAlertsCount((res.rows || []).length);
      } catch (_) {}
    };
    fetchAlertsCount();
    const id = setInterval(fetchAlertsCount, 30000);
    return () => { cancelled = true; clearInterval(id); };
  }, []);

  // Setup socket event listeners
  const setupSocketListeners = () => {
    if (!socketRef.current) {
      socketLogger.error('Cannot setup listeners - socket is null');
      return;
    }

    socketRef.current.on('connect', () => {
      socketLogger.info('Connected', { id: socketRef.current.id });
      setIsConnected(true);
      setConnectionState('online');
      setReconnectAttempt(0);
    });

    socketRef.current.on('disconnect', (reason) => {
      socketLogger.warn('Disconnected', { reason });
      setIsConnected(false);
      setConnectionState('offline');
    });

    socketRef.current.on('connect_error', (error) => {
      socketLogger.error('Connection error', error, { type: error?.type, message: error?.message });
      setConnectionState('reconnecting');
    });

    // Reconnect lifecycle
    socketRef.current.io.on('reconnect_attempt', (attempt) => {
      socketLogger.warn('Reconnect attempt', { attempt });
      setReconnectAttempt(attempt || 0);
      setConnectionState('reconnecting');
    });
    socketRef.current.io.on('reconnect', (attempt) => {
      socketLogger.info('Reconnected', { attempt });
      setConnectionState('online');
      setReconnectAttempt(0);
    });
    socketRef.current.io.on('reconnect_error', (err) => {
      socketLogger.error('Reconnect error', err);
      setConnectionState('reconnecting');
    });
    socketRef.current.io.on('reconnect_failed', () => {
      socketLogger.error('Reconnect failed');
      setConnectionState('offline');
    });

    socketRef.current.on('agent_activity', (data) => {
      socketLogger.debug('Agent activity', { keys: Object.keys(data || {}) });
      agentActivityCountRef.current += 1;
    });

    socketRef.current.on('error', (error) => {
      socketLogger.error('Socket error', error);
    });

    // Log all events for debugging
    if (socketRef.current.onAny) {
      socketRef.current.onAny((eventName, ...args) => {
        socketLogger.debug('Event received', { eventName, argCount: args.length });
      });
    }
  };

  useEffect(() => {
    appLogger.debug('Messages changed, scrolling to bottom', { count: messages.length });
    scrollToBottom();
  }, [messages]);

  // Log route changes
  useEffect(() => {
    appLogger.info('Route change', { activeTab });
  }, [activeTab]);

  const scrollToBottom = () => {
    appLogger.debug('Scroll to bottom');
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  const fetchOrchestratorStatus = async () => {
    apiLogger.info('Fetching system status');
    try {
      apiLogger.debug('Call: getSystemStatus');
      const result = await orchestratorApi.getSystemStatus();
      apiLogger.debug('Status response', { success: result?.success, keys: Object.keys(result || {}) });
      
      if (result.success) {
        appLogger.info('System status fetched');
      } else {
        apiLogger.warn('System status request failed', { result });
      }
    } catch (error) {
      apiLogger.error('Failed to fetch orchestrator status', error);
    }
  };


  const fetchActiveRiskProfile = async () => {
    try {
      const json = await orchestratorApi.getRiskConfig();
      if (json && json.success !== false) {
        setActiveRiskProfile(json.active_profile || '');
      }
    } catch (e) {
      // noop; badge is informational
    }
  };

  const addMessage = (content, type = 'user', workflowId = null, structured = null, metadata = {}) => {
    const newMessage = {
      id: Date.now(),
      content,
      type,
      timestamp: new Date().toISOString(),
      workflowId,
      structured,
      isError: type === 'error',
      ...metadata
    };
    setMessages(prev => [...prev, newMessage]);
    
    // Auto-scroll to bottom
    setTimeout(() => {
      if (messagesEndRef.current) {
        messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
      }
    }, 100);
  };

  const executeCommand = async (command) => {
    appLogger.info('Execute command', { command });
    
    // Add command message
    addMessage(`Executing: ${command}`, 'command', null, null, {
      agent_name: 'orchestrator',
      execution_time: null
    });
    
    setIsLoading(true);
    const startTime = performance.now();
    
    try {
      // Parse command type and execute accordingly
      let response;
      
      const cmd = (command || '').toLowerCase().trim();
      if (cmd.startsWith('workflow:')) {
        // Execute workflow command
        const workflowName = command.replace(/^workflow:/i, '').trim();
        appLogger.info('Executing workflow', { workflowName });
        
        response = await orchestratorApi.executeWorkflow({
          workflow_name: workflowName,
          parameters: {},
          output_format: 'json',
          enable_real_time_updates: true
        });
      } else if (cmd.includes('stake list') || cmd.includes('wallet stakes')) {
        response = await orchestratorApi.executeAgentCommand({
          agent_name: 'stake_agent',
          command: 'btcli_stake_list',
          parameters: {}
        });
      } else if (cmd.includes('portfolio status') || cmd.includes('portfolio')) {
        response = await orchestratorApi.executeAgentCommand({
          agent_name: 'stake_agent',
          command: 'get_portfolio_status',
          parameters: {}
        });
      } else if (cmd.startsWith('returns') || cmd.includes('/returns') || cmd.includes('open returns')) {
        // Open returns explorer in a new tab if requested
        window.open(buildBackendUrl('/returns'), '_blank');
        response = { success: true, response: 'Opened Returns Explorer' };
      } else if (cmd.includes('anomaly')) {
        response = await orchestratorApi.runAnomalyNow();
      } else {
        // Execute as agent command or general orchestrator command
        appLogger.debug('Executing general command', { command });

        response = await orchestratorApi.request('/api/chat', {
          method: 'POST',
          body: JSON.stringify({ 
            message: command,
            command_mode: true
          })
        });
      }
      
      const executionTime = Math.round(performance.now() - startTime);
      
      if (response.success) {
        // Add successful result
        const resultContent = response.data ? 
          `Command executed successfully:\n\n${JSON.stringify(response.data, null, 2)}` :
          response.response || 'Command executed successfully';
          
        addMessage(resultContent, 'workflow_result', response.workflow_id, {
          key_info: response.key_info || [],
          actions: response.actions || [],
          recommendations: response.recommendations || [],
          tools_used: response.tools_used || [],
          workflow_steps: response.workflow_steps || []
        }, {
          agent_name: 'orchestrator',
          execution_time: executionTime,
          workflow_progress: response.workflow_progress
        });

        // Handle standardized frontend payloads from tools
        const frontendPayload = extractFrontendPayload(response);
        if (frontendPayload && frontendPayload.output_type) {
          const route = routeFromOutputType(frontendPayload.output_type);
          if (route) setActiveTab(route);
          addMessage(summarizePayloadMessage(frontendPayload) + "\n" + JSON.stringify(frontendPayload.data, null, 2), 'assistant', response.workflow_id, frontendPayload);
          setLastFrontendPayload(frontendPayload);
        }
      } else {
        throw new Error(response.error || 'Command execution failed');
      }
    } catch (error) {
      appLogger.error('Command execution error', error);
      const executionTime = Math.round(performance.now() - startTime);
      
      addMessage(`Command failed: ${error.message}`, 'error', null, null, {
        agent_name: 'orchestrator',
        execution_time: executionTime
      });
    } finally {
      setIsLoading(false);
    }
  };

  const copyCommand = (command) => {
    appLogger.debug('Command copied', { command });
    // Optionally set it as the input message for easy editing
    setInputMessage(command);
  };

  const sendMessage = async () => {
    appLogger.info('Send message start', { inputLength: inputMessage.length, isLoading });
    
    if (!inputMessage.trim() || isLoading) {
      appLogger.warn('Send aborted: empty or loading');
      return;
    }
    
    const userMessage = {
      id: Date.now(),
      type: 'user',
      content: inputMessage,
      timestamp: new Date().toISOString()
    };
    
    appLogger.debug('Created user message', { id: userMessage.id });
    
    setMessages(prev => {
      const newMessages = [...prev, userMessage];
      console.log('[App] Updated messages array - total count:', newMessages.length);
      return newMessages;
    });
    
    const currentMessage = inputMessage;
    setInputMessage('');
    setIsLoading(true);
    appLogger.debug('Loading true (send)');
    
    try {
      apiLogger.debug('POST /api/chat', { hasMessage: !!currentMessage, length: currentMessage.length });
      
      // Enhanced chat request with CLI support
      const response = await orchestratorApi.request('/api/chat', {
        method: 'POST',
        body: JSON.stringify({ 
          message: currentMessage,
          enable_commands: true,
          enable_workflows: true,
          output_format: 'structured'
        })
      });
      
      apiLogger.debug('Chat response', { success: response?.success, keys: Object.keys(response || {}) });
      
      if (response.success) {
        const assistantMessage = {
          id: Date.now() + 1,
          type: 'assistant',
          content: response.response,
          timestamp: new Date().toISOString(),
          workflowId: response.workflow_id,
          structured: {
            key_info: response.key_info || [],
            actions: response.actions || [],
            recommendations: response.recommendations || [],
            tools_used: response.tools_used || [],
            commands: response.commands || [],
            workflow_steps: response.workflow_steps || []
          },
          agent_name: response.agent_name || 'orchestrator',
          execution_time: response.execution_time,
          workflow_progress: response.workflow_progress
        };
        
        appLogger.debug('Assistant message created', { id: assistantMessage.id });
        
        setMessages(prev => {
          const newMessages = [...prev, assistantMessage];
          console.log('[App] Added assistant message - total count:', newMessages.length);
          return newMessages;
        });

        // Handle standardized frontend payloads if present in assistant response
        const frontendPayload = extractFrontendPayload(response);
        if (frontendPayload && frontendPayload.output_type) {
          const route = routeFromOutputType(frontendPayload.output_type);
          if (route) setActiveTab(route);
          addMessage(summarizePayloadMessage(frontendPayload) + "\n" + JSON.stringify(frontendPayload.data, null, 2), 'assistant', response.workflow_id, frontendPayload);
          setLastFrontendPayload(frontendPayload);
        }
        
        // If workflow was started, update selected workflow
        if (response.workflow_id) {
          setSelectedWorkflow({
            workflow_id: response.workflow_id,
            workflow_name: response.workflow_name || 'Unknown Workflow',
            status: response.status || 'running',
            progress_percentage: response.progress_percentage || 0
          });
        }
      } else {
        apiLogger.warn('Chat request failed', { response });
        throw new Error(response.error || 'Failed to send message');
      }
    } catch (error) {
      apiLogger.error('Error sending message', error);
      
      const errorMessage = {
        id: Date.now() + 2,
        type: 'error',
        content: `Error: ${error.message}`,
        timestamp: new Date().toISOString()
      };
      
      appLogger.debug('Error message created', { id: errorMessage.id });
      
      setMessages(prev => {
        const newMessages = [...prev, errorMessage];
        console.log('[App] Added error message - total count:', newMessages.length);
        return newMessages;
      });
    } finally {
      setIsLoading(false);
      appLogger.debug('Loading false (send complete)');
    }
  };

  const handleKeyPress = (e) => {
    appLogger.debug('Key press', { key: e.key, shiftKey: e.shiftKey, inputLength: inputMessage.length });
    
    if (e.key === 'Enter' && !e.shiftKey) {
      appLogger.debug('Enter pressed: sending message');
      e.preventDefault();
      sendMessage();
    }
  };

  const quickActions = [
    "List available agents and their capabilities",
    "Show me my portfolio status", 
    "Find best performing subnets",
    "Create a balanced investment strategy",
    "Review portfolio with risk analysis",
    "Show latest strategy leaderboard",
    "Show latest price snapshot",
    "workflow: complete_investment_pipeline",
    "workflow: portfolio_review",
    "workflow: stake_by_timeframe_returns",
    "Execute stake list command"
  ];

  // Navigation items moved to Sidebar component
  const getPageTitle = (tabId) => {
    const titles = {
      'dashboard': 'Portfolio Dashboard',
      'services': 'Services',
      'agent_workflows': 'Agent Workflows',
      'returns': 'Returns Summary',
      'price': 'Price Snapshot',
      'leaderboard': 'Strategy Leaderboard',
      'paper': 'Paper Trading',
      'trading_advisor': 'Trading Advisor',
      'rebalance': 'Rebalance',
      'alert_rules': 'Alert Rules',
      'alerts': 'Alerts Overview',
      'workflows': 'Workflow Manager',
      'automation': 'Strategy Automation',
      'progress': 'Real-time Progress',
      'data': 'Data Files',
      'databases': 'Database Explorer',
      'subnet_docs': 'Subnet Docs',
      'registry': 'Subnet Registry',
      'agents': 'Agent Directory',
      'logs': 'Logs',
      'docs': 'Docs',
      'mcp': 'MCP Tools',
      'chat': 'AI Assistant'
    };
    return titles[tabId] || 'Dashboard';
  };

  // Tab content now handled by TabRouter component

  const handleSidebarToggle = () => {
    const next = !isSidebarOpen;
    setIsSidebarOpen(next);
    try {
      localStorage.setItem('sidebar_open', next ? '1' : '0');
    } catch {}
  };

  // Provide app context to reduce prop drilling and enable future consumers
  const appContextValue = {
    activeTab,
    setActiveTab,
    messages,
    setMessages,
    inputMessage,
    setInputMessage,
    isLoading,
    setIsLoading,
    isConnected,
    selectedWorkflow,
    setSelectedWorkflow,
    selectedFilePath,
    setSelectedFilePath,
    lastFrontendPayload,
    genSummaryLoading,
    genSummaryMsg,
    setGenSummaryLoading,
    setGenSummaryMsg,
    addMessage,
    handleKeyPress,
    executeCommand,
    sendMessage,
    copyCommand,
    quickActions,
    orchestratorApi,
  };

  return (
    <AppContext.Provider value={appContextValue}>
      <ErrorBoundary>
        <div className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50 flex">
      {/* Enhanced Sidebar Component */}
      <Sidebar 
        isOpen={isSidebarOpen}
        onToggle={handleSidebarToggle}
        activeTab={activeTab}
        onTabChange={setActiveTab}
        isConnected={isConnected}
        alertsCount={alertsCount}
      />

      {/* Main Content */}
      <div className="flex-1 flex flex-col">
        {/* Top Header */}
        <div className="bg-white shadow-sm border-b px-6 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900" data-testid="page-title">
                {getPageTitle(activeTab)}
              </h1>
              <p className="text-gray-600 text-sm">
                Intelligent workflow coordination across specialized AI agents
              </p>
            </div>
            
            <div className="flex items-center space-x-4">
              {/* Connection Status */}
              {(() => {
                const Badge = require('./components/common/ConnectivityBadge').default;
                return <Badge state={connectionState} attempt={reconnectAttempt} />;
              })()}

              {/* Active Risk Profile Badge */}
              {activeRiskProfile && (
                <div className="px-3 py-1 rounded-full text-sm bg-indigo-100 text-indigo-700" title="Active Risk Profile">
                  Profile: {activeRiskProfile}
                </div>
              )}
              
              {/* Refresh Status */}
              <button
                onClick={fetchOrchestratorStatus}
                className="p-2 rounded-lg hover:bg-gray-100 transition-colors"
                title="Refresh system status"
              >
                <Server className="w-4 h-4 text-gray-600" />
              </button>

              {/* Open Returns Explorer (Backend) */}
              <a
                href={buildBackendUrl('/returns')}
                target="_blank"
                rel="noreferrer"
                className="px-3 py-1 rounded-lg bg-teal-600 text-white hover:bg-teal-700 text-sm"
                title="Open Quick Returns Explorer"
              >
                Open Returns
              </a>

              {/* Alerts Badge */}
              <button
                onClick={() => {
                  try { window.dispatchEvent(new Event('alerts:refresh')); } catch (_) {}
                  const el = document.getElementById('alerts-panel');
                  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' });
                }}
                className="relative p-2 rounded-lg hover:bg-gray-100 transition-colors"
                title="View recent alerts"
              >
                <Bell className="w-4 h-4 text-gray-600" />
                <span className="absolute -top-1 -right-1 inline-flex items-center justify-center text-[10px] font-medium w-4 h-4 rounded-full bg-red-500 text-white">
                  {alertsCount}
                </span>
              </button>
            </div>
          </div>
        </div>

        {/* Main Content Area */}
        <div className="flex-1 overflow-hidden">
          <TabRouter />
        </div>
      </div>
        </div>
      </ErrorBoundary>
    </AppContext.Provider>
  );
};

export default App;
