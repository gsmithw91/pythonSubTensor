import React, { useState, useEffect, useRef } from 'react';
import { 
  Send, 
  Bot, 
  Activity, 
  Server, 
  Zap, 
  BarChart3, 
  Database, 
  TrendingUp,
  Home,
  PieChart,
  Settings,
  PlayCircle,
  Menu,
  X
} from 'lucide-react';
import ChatMessage from './components/ChatMessage';
import SystemStatus from './components/SystemStatus';
import PortfolioDashboard from './components/PortfolioDashboard';
import WorkflowManager from './components/WorkflowManager';
import RealtimeProgress from './components/RealtimeProgress';
import DataFolderViewer from './components/DataFolderViewer';
import StrategyPanel from './components/StrategyPanel';
import orchestratorApi from './services/orchestratorApi';
import { extractFrontendPayload, routeFromOutputType, summarizePayloadMessage } from './utils/frontendPayload';
import StrategyCard from './components/StrategyCard';
import StrategyListPanel from './components/StrategyListPanel';
import DecisionPlanCard from './components/DecisionPlanCard';
import StrategyBacktestCard from './components/StrategyBacktestCard';
import StrategyTrackingCard from './components/StrategyTrackingCard';
import ReturnsSummaryCard from './components/ReturnsSummaryCard';
import ReturnsSummaryPage from './components/ReturnsSummaryPage';
import AlertsWatchlistCard from './components/AlertsWatchlistCard';
import AlertsSettingsCard from './components/AlertsSettingsCard';
import MinuteSpikeCard from './components/MinuteSpikeCard';
import TaoStatsCard from './components/TaoStatsCard';
import StakeCard from './components/StakeCard';
import MultiStakeCard from './components/MultiStakeCard';
import DocsViewer from './components/DocsViewer';
import MCPToolsPanel from './components/MCPToolsPanel';
// Duplicate import removed
import { buildBackendUrl, getBackendBase } from './utils/backendBase';

const App = () => {
  console.log('[App] Component initializing...');
  
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [selectedFilePath, setSelectedFilePath] = useState(null);
  const [genSummaryLoading, setGenSummaryLoading] = useState(false);
  const [genSummaryMsg, setGenSummaryMsg] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isConnected, setIsConnected] = useState(false);
  const [orchestratorStatus, setOrchestratorStatus] = useState(null);
  const [agentActivities, setAgentActivities] = useState([]);
  const [expandedActivities, setExpandedActivities] = useState({});
  const [activeTab, setActiveTab] = useState('dashboard');
  const [selectedWorkflow, setSelectedWorkflow] = useState(null);
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [lastFrontendPayload, setLastFrontendPayload] = useState(null);
  const messagesEndRef = useRef(null);
  const socketRef = useRef(null);
  
  console.log('[App] Initial state set:', {
    messagesCount: messages.length,
    activeTab,
    isConnected,
    isLoading,
    isSidebarOpen
  });

  useEffect(() => {
    console.log('[App] useEffect - Setting up Socket.IO connection...');
    
    // Initialize orchestrator API and WebSocket
    try {
      socketRef.current = orchestratorApi.initializeSocket();
      console.log('[Socket.IO] Socket instance created:', socketRef.current);
      
      // Check if socket was successfully created
      if (!socketRef.current) {
        console.error('[Socket.IO] Failed to initialize socket - socketRef.current is null');
        console.log('[Socket.IO] Falling back to direct Socket.IO connection...');
        
        // Import socket.io-client directly as fallback
        import('socket.io-client').then((io) => {
          socketRef.current = io.default(getBackendBase(), {
            transports: ['websocket', 'polling'],
            reconnection: true,
            reconnectionAttempts: 5,
            reconnectionDelay: 1000,
          });
          setupSocketListeners();
        }).catch((err) => {
          console.error('[Socket.IO] Failed to import socket.io-client:', err);
        });
        return;
      }
      
      setupSocketListeners();
      
    } catch (error) {
      console.error('[Socket.IO] Error initializing socket:', error);
      // Try direct socket.io connection as fallback
      import('socket.io-client').then((io) => {
        socketRef.current = io.default(getBackendBase(), {
          transports: ['websocket', 'polling'],
          reconnection: true,
          reconnectionAttempts: 5,
          reconnectionDelay: 1000,
        });
        setupSocketListeners();
      }).catch((err) => {
        console.error('[Socket.IO] Failed to create fallback connection:', err);
      });
    }

    // Fetch initial orchestrator status
    console.log('[App] Fetching initial orchestrator status...');
    fetchOrchestratorStatus();

    return () => {
      console.log('[App] Cleanup - Disconnecting Socket.IO...');
      if (socketRef.current) {
        socketRef.current.disconnect();
        console.log('[Socket.IO] Disconnected during cleanup');
      }
    };
  }, []);

  // Setup socket event listeners
  const setupSocketListeners = () => {
    if (!socketRef.current) {
      console.error('[Socket.IO] Cannot setup listeners - socket is null');
      return;
    }

    socketRef.current.on('connect', () => {
      console.log('[Socket.IO] ✅ Connected successfully');
      console.log('[Socket.IO] Socket ID:', socketRef.current.id);
      setIsConnected(true);
    });

    socketRef.current.on('disconnect', (reason) => {
      console.log('[Socket.IO] ❌ Disconnected. Reason:', reason);
      setIsConnected(false);
    });

    socketRef.current.on('connect_error', (error) => {
      console.error('[Socket.IO] Connection error:', error.message);
      console.error('[Socket.IO] Error type:', error.type);
    });

    socketRef.current.on('agent_activity', (data) => {
      console.log('[Socket.IO] Received agent activity event');
      console.log('[Socket.IO] Activity data:', JSON.stringify(data, null, 2));
      setAgentActivities(prev => {
        const newActivities = [data, ...prev].slice(0, 50);
        console.log('[State] Updated agent activities. Total count:', newActivities.length);
        return newActivities;
      });
    });

    socketRef.current.on('error', (error) => {
      console.error('[Socket.IO] Socket error:', error);
    });

    // Log all events for debugging
    if (socketRef.current.onAny) {
      socketRef.current.onAny((eventName, ...args) => {
        console.log(`[Socket.IO] Event received: ${eventName}`, args);
      });
    }
  };

  useEffect(() => {
    console.log('[useEffect] Messages changed, scrolling to bottom. Message count:', messages.length);
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    console.log('[UI] Scrolling to bottom of messages');
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  const fetchOrchestratorStatus = async () => {
    console.log('[App] fetchOrchestratorStatus - Starting status fetch...');
    try {
      console.log('[App] Calling orchestratorApi.getSystemStatus()');
      const result = await orchestratorApi.getSystemStatus();
      console.log('[App] System status response:', result);
      
      if (result.success) {
        console.log('[App] Setting orchestrator status:', result);
        setOrchestratorStatus(result);
      } else {
        console.warn('[App] System status request failed:', result);
      }
    } catch (error) {
      console.error('[App] Failed to fetch orchestrator status:', error);
      console.error('[App] Error stack:', error.stack);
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
    console.log('[App] executeCommand - Executing command:', command);
    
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
      
      if (command.startsWith('workflow:')) {
        // Execute workflow command
        const workflowName = command.replace('workflow:', '').trim();
        console.log('[App] Executing workflow:', workflowName);
        
        response = await orchestratorApi.executeWorkflow({
          workflow_name: workflowName,
          parameters: {},
          output_format: 'json',
          enable_real_time_updates: true
        });
      } else {
        // Execute as agent command or general orchestrator command
        console.log('[App] Executing general command:', command);
        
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
      console.error('[App] Command execution error:', error);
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
    console.log('[App] Command copied to clipboard:', command);
    // Optionally set it as the input message for easy editing
    setInputMessage(command);
  };

  const sendMessage = async () => {
    console.log('[App] sendMessage - Starting message send process...');
    console.log('[App] Input message:', inputMessage);
    console.log('[App] Current loading state:', isLoading);
    
    if (!inputMessage.trim() || isLoading) {
      console.warn('[App] Message send aborted - empty message or already loading');
      return;
    }
    
    const userMessage = {
      id: Date.now(),
      type: 'user',
      content: inputMessage,
      timestamp: new Date().toISOString()
    };
    
    console.log('[App] Created user message:', userMessage);
    
    setMessages(prev => {
      const newMessages = [...prev, userMessage];
      console.log('[App] Updated messages array - total count:', newMessages.length);
      return newMessages;
    });
    
    const currentMessage = inputMessage;
    setInputMessage('');
    setIsLoading(true);
    console.log('[App] Set loading state to true');
    
    try {
      console.log('[App] Sending request to /api/chat with message:', currentMessage);
      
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
      
      console.log('[App] Chat API response:', response);
      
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
        
        console.log('[App] Created assistant message:', assistantMessage);
        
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
        console.error('[App] Chat request failed:', response);
        throw new Error(response.error || 'Failed to send message');
      }
    } catch (error) {
      console.error('[App] Error sending message:', error);
      console.error('[App] Error details:', {
        message: error.message,
        stack: error.stack,
        name: error.name
      });
      
      const errorMessage = {
        id: Date.now() + 2,
        type: 'error',
        content: `Error: ${error.message}`,
        timestamp: new Date().toISOString()
      };
      
      console.log('[App] Created error message:', errorMessage);
      
      setMessages(prev => {
        const newMessages = [...prev, errorMessage];
        console.log('[App] Added error message - total count:', newMessages.length);
        return newMessages;
      });
    } finally {
      setIsLoading(false);
      console.log('[App] Set loading state to false - message send complete');
    }
  };

  const handleKeyPress = (e) => {
    console.log('[App] Key press detected:', {
      key: e.key,
      shiftKey: e.shiftKey,
      inputLength: inputMessage.length
    });
    
    if (e.key === 'Enter' && !e.shiftKey) {
      console.log('[App] Enter key pressed - preventing default and sending message');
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
    "workflow: complete_investment_pipeline",
    "workflow: portfolio_review",
    "workflow: stake_by_timeframe_returns",
    "Execute stake list command"
  ];

  const navigationItems = [
    { id: 'dashboard', label: 'Portfolio Dashboard', icon: <PieChart className="w-5 h-5" />, color: 'blue' },
    { id: 'returns', label: 'Returns Summary', icon: <TrendingUp className="w-5 h-5" />, color: 'teal' },
    { id: 'workflows', label: 'Workflow Manager', icon: <PlayCircle className="w-5 h-5" />, color: 'green' },
    { id: 'automation', label: 'Strategy Automation', icon: <Zap className="w-5 h-5" />, color: 'orange' },
    { id: 'progress', label: 'Real-time Progress', icon: <Activity className="w-5 h-5" />, color: 'purple' },
    { id: 'data', label: 'Data Files', icon: <Database className="w-5 h-5" />, color: 'indigo' },
    { id: 'docs', label: 'Docs', icon: <BarChart3 className="w-5 h-5" />, color: 'cyan' },
    { id: 'mcp', label: 'MCP Tools', icon: <Settings className="w-5 h-5" />, color: 'rose' },
    { id: 'chat', label: 'AI Assistant', icon: <Bot className="w-5 h-5" />, color: 'orange' },
  ];

  const handleWorkflowSelect = (workflow) => {
    setSelectedWorkflow(workflow);
    setActiveTab('progress');
  };

  const handleTabChange = (tab) => {
    console.log('[App] Tab change requested:', {
      from: activeTab,
      to: tab
    });
    setActiveTab(tab);
    console.log('[App] Active tab updated to:', tab);
  };

  const renderTabContent = () => {
    switch (activeTab) {
      case 'dashboard':
        return <PortfolioDashboard orchestratorApi={orchestratorApi} />;

      case 'returns':
        return (
          <div className="space-y-6">
            <ReturnsSummaryPage orchestratorApi={orchestratorApi} />
          </div>
        );
      
      case 'workflows':
        return <WorkflowManager orchestratorApi={orchestratorApi} onWorkflowSelect={handleWorkflowSelect} />;

      case 'automation': {
        return (
          <div className="bg-white rounded-lg shadow p-4 space-y-4">
            <h3 className="text-lg font-semibold text-gray-900">Stake by Timeframe (Returns‑Driven)</h3>
            <p className="text-sm text-gray-600">Backfill OHLC → rank top subnets → generate strategy → convert to staking plan.</p>
            <AutomationForm onRun={async (params) => {
              // Convert timeframe like "24h" to hours_from_end number
              const tf = (params.timeframe || '24h').trim();
              let hours_from_end = 24;
              try {
                if (tf.endsWith('h')) hours_from_end = parseInt(tf.slice(0, -1));
                else if (tf.endsWith('d')) hours_from_end = parseInt(tf.slice(0, -1)) * 24;
                else hours_from_end = parseInt(tf);
              } catch {}
              const netuids = (params.netuids || '')
                .split(',')
                .map(s => s.trim())
                .filter(Boolean)
                .map(n => parseInt(n))
                .filter(n => !Number.isNaN(n));
              const parameters = {
                hours_from_end,
                res: params.res || '5m',
                netuids: netuids.length ? netuids : undefined,
                remaining_tao: parseFloat(params.amount || '0'),
                strategy_type: params.strategy_type || 'balanced',
                risk_tolerance: params.risk_tolerance || 'moderate',
                timeframe: params.timeframe || '24h',
                top_n: parseInt(params.top_n || '5'),
              };
              const resp = await orchestratorApi.executeWorkflow({
                workflow_name: 'stake_by_timeframe_returns',
                parameters,
                output_format: 'json',
                enable_real_time_updates: true,
              });
              if (resp && resp.success && resp.workflow_id) {
                setSelectedWorkflow({ workflow_id: resp.workflow_id, workflow_name: 'stake_by_timeframe_returns', status: 'initialized', progress_percentage: 0 });
                setActiveTab('progress');
                addMessage(`Started automation workflow: ${resp.workflow_id}`, 'assistant');
              } else {
                addMessage(`Failed to start automation: ${resp?.error || 'unknown error'}`, 'error');
              }
            }} />
          </div>
        );
      }
      
      case 'progress':
        return (
          <RealtimeProgress 
            workflowId={selectedWorkflow?.workflow_id} 
            orchestratorApi={orchestratorApi}
            onComplete={(data) => {
              console.log('Workflow completed:', data);
              // Optionally switch back to dashboard or show results
            }}
          />
        );
      
      case 'data':
        return <DataFolderViewer />;
      case 'docs':
        return <DocsViewer />;
      case 'mcp':
        return <MCPToolsPanel orchestratorApi={orchestratorApi} />;
      
      case 'chat':
        return (
          <div className="bg-white rounded-lg shadow-lg flex flex-col h-full">
            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-4">
              {messages.length === 0 ? (
                <div className="text-center py-12">
                  <Bot className="w-12 h-12 text-gray-400 mx-auto mb-4" />
                  <h3 className="text-lg font-medium text-gray-600 mb-2">Multi-Agent Orchestrator</h3>
                  <p className="text-gray-500">Send a message to start coordinating with AI agents</p>
                </div>
              ) : (
                messages.map((message) => (
                  <ChatMessage 
                    key={message.id} 
                    message={message} 
                    onExecuteCommand={executeCommand}
                    onCopyCommand={copyCommand}
                  />
                ))
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Input Area */}
            <div className="border-t p-4">
              {/* Selected file quick actions */}
              {selectedFilePath && (
                <div className="mb-3 p-3 bg-gray-50 rounded border border-gray-200 flex items-center justify-between">
                  <div className="text-sm text-gray-700">
                    <span className="font-medium">Selected file:</span> {selectedFilePath}
                  </div>
                  <div className="flex gap-2">
                    <button
                      onClick={() => setInputMessage(`Load data/${selectedFilePath} and describe it`)}
                      className="px-3 py-1 text-sm bg-purple-100 text-purple-700 rounded hover:bg-purple-200"
                    >
                      Describe (Analysis)
                    </button>
                    <button
                      onClick={() => setInputMessage(`file info ${selectedFilePath}`)}
                      className="px-3 py-1 text-sm bg-blue-100 text-blue-700 rounded hover:bg-blue-200"
                    >
                      Preview
                    </button>
                    <a
                      href={`${window.location.origin}/api/data/download/${encodeURIComponent(selectedFilePath)}`}
                      className="px-3 py-1 text-sm bg-green-100 text-green-700 rounded hover:bg-green-200"
                    >
                      Download
                    </a>
                  </div>
                </div>
              )}
              <div className="flex space-x-2">
                <textarea
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  onKeyPress={handleKeyPress}
                  placeholder="Ask me about portfolio management, strategy creation, or data analysis... Use 'workflow: name' for workflows or CLI commands."
                  className="flex-1 p-3 border border-gray-300 rounded-lg resize-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  rows="2"
                  disabled={!isConnected}
                />
                <button
                  onClick={() => {
                    console.log('[UI] Send button clicked');
                    sendMessage();
                  }}
                  disabled={!isConnected || !inputMessage.trim()}
                  className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center space-x-2"
                >
                  <Send className="w-4 h-4" />
                  <span>Send</span>
                </button>
              </div>

              {/* Quick Actions */}
              <div className="mt-4">
                <p className="text-sm text-gray-600 mb-2">Quick Actions & Commands:</p>
                <div className="flex flex-wrap gap-2">
                  {quickActions.map((action, index) => {
                    const isWorkflow = action.startsWith('workflow:');
                    const isCommand = action.includes('command') || action.includes('Execute');
                    return (
                      <button
                        key={index}
                        onClick={() => setInputMessage(action)}
                        className={`px-3 py-1 rounded-full text-sm transition-colors ${
                          isWorkflow ? 'bg-purple-100 text-purple-700 hover:bg-purple-200' :
                          isCommand ? 'bg-green-100 text-green-700 hover:bg-green-200' :
                          'bg-gray-100 text-gray-700 hover:bg-gray-200'
                        }`}
                      >
                        {action}
                      </button>
                    );
                  })}
                </div>
                <div className="mt-2 text-xs text-gray-500">
                  💡 Tip: Use <code className="bg-gray-100 px-1 rounded">workflow: name</code> for workflows, 
                  or describe what you want in natural language
                </div>
              </div>
            </div>
          </div>
        );
      
      default:
        return <PortfolioDashboard orchestratorApi={orchestratorApi} />;
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50 flex">
      {/* Sidebar */}
      <div className={`${isSidebarOpen ? 'w-64' : 'w-16'} bg-white shadow-lg transition-all duration-300 flex flex-col`}>
        {/* Sidebar Header */}
        <div className="p-4 border-b">
          <div className="flex items-center justify-between">
            {isSidebarOpen && (
              <div>
                <h2 className="text-lg font-bold text-gray-800">Bittensor AI</h2>
                <p className="text-xs text-gray-500">Multi-Agent System</p>
              </div>
            )}
            <button
              onClick={() => setIsSidebarOpen(!isSidebarOpen)}
              className="p-2 rounded-lg hover:bg-gray-100 transition-colors"
            >
              {isSidebarOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 p-4 space-y-2">
          {navigationItems.map((item) => {
            const isActive = activeTab === item.id;
            const colorClasses = {
              blue: isActive ? 'bg-blue-100 text-blue-700 border-blue-200' : 'text-gray-600 hover:bg-blue-50 hover:text-blue-600',
              green: isActive ? 'bg-green-100 text-green-700 border-green-200' : 'text-gray-600 hover:bg-green-50 hover:text-green-600',
              purple: isActive ? 'bg-purple-100 text-purple-700 border-purple-200' : 'text-gray-600 hover:bg-purple-50 hover:text-purple-600',
              indigo: isActive ? 'bg-indigo-100 text-indigo-700 border-indigo-200' : 'text-gray-600 hover:bg-indigo-50 hover:text-indigo-600',
              orange: isActive ? 'bg-orange-100 text-orange-700 border-orange-200' : 'text-gray-600 hover:bg-orange-50 hover:text-orange-600',
            };
            
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`w-full flex items-center space-x-3 px-3 py-3 rounded-lg border transition-all ${
                  isActive ? 'border-current' : 'border-transparent'
                } ${colorClasses[item.color]}`}
              >
                {item.icon}
                {isSidebarOpen && <span className="font-medium">{item.label}</span>}
              </button>
            );
          })}

          {/* External Returns Explorer Link */}
          <a
            href={buildBackendUrl('/returns')}
            target="_blank"
            rel="noreferrer"
            className={`w-full flex items-center space-x-3 px-3 py-3 rounded-lg border transition-all text-gray-600 hover:bg-teal-50 hover:text-teal-700`}
          >
            <TrendingUp className="w-5 h-5" />
            {isSidebarOpen && <span className="font-medium">Open Returns Explorer</span>}
          </a>
        </nav>

        {/* Sidebar Footer - System Status */}
        <div className="p-4 border-t">
          <div className={`flex items-center space-x-2 ${isSidebarOpen ? 'justify-start' : 'justify-center'}`}>
            <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500' : 'bg-red-500'}`}></div>
            {isSidebarOpen && (
              <span className={`text-sm ${isConnected ? 'text-green-600' : 'text-red-600'}`}>
                {isConnected ? 'Connected' : 'Disconnected'}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex flex-col">
        {/* Top Header */}
        <div className="bg-white shadow-sm border-b px-6 py-4">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">
                {navigationItems.find(item => item.id === activeTab)?.label || 'Dashboard'}
              </h1>
              <p className="text-gray-600 text-sm">
                Intelligent workflow coordination across specialized AI agents
              </p>
            </div>
            
            <div className="flex items-center space-x-4">
              {/* Connection Status */}
              <div className={`flex items-center space-x-2 px-3 py-1 rounded-full text-sm ${
                isConnected ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'
              }`}>
                <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500' : 'bg-red-500'}`}></div>
                <span>{isConnected ? 'Live' : 'Offline'}</span>
              </div>
              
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
            </div>
          </div>
        </div>

        {/* Main Content Area */}
        <div className="flex-1 overflow-auto">
          <div className="grid grid-cols-1 xl:grid-cols-4 gap-6 p-6 h-full">
            {/* Main Content */}
            <div className="xl:col-span-3 h-full">
              {renderTabContent()}
            </div>

            {/* Right Sidebar */}
              <div className="space-y-6">
              {/* System Status */}
              <SystemStatus 
                isConnected={isConnected} 
                systemInfo={orchestratorStatus} 
              />

              {/* Alerts Watchlist */}
              <AlertsWatchlistCard />

              {/* Alert Settings */}
              <AlertsSettingsCard />

              {/* Minute Spike Collector */}
              <MinuteSpikeCard />

              {/* Scrape TaoStats */}
              <TaoStatsCard />

              {/* Returns Summary */}
              <ReturnsSummaryCard orchestratorApi={orchestratorApi} />

              {/* Stake */}
              <StakeCard />

              {/* Multi‑Stake */}
              <MultiStakeCard />
              {/* Stake */}
              <StakeCard />
              

              {/* Quick File Picker */}
              <div className="bg-white rounded-lg shadow-lg p-4">
                <h4 className="font-semibold text-gray-900 mb-2">Files</h4>
                <p className="text-xs text-gray-500 mb-2">Pick a file to use in chat or analysis</p>
                <div className="flex items-center gap-2 mb-2">
                  <button
                    onClick={async () => {
                      setGenSummaryLoading(true);
                      setGenSummaryMsg('');
                      const res = await orchestratorApi.generateLatestSummary();
                      setGenSummaryLoading(false);
                      if (res && res.result && res.result.summary_path) {
                        const rel = res.result.summary_path.replace(/^data\//, '');
                        setSelectedFilePath(rel);
                        setGenSummaryMsg('Summary created: ' + rel);
                      } else if (res && res.error) {
                        setGenSummaryMsg('Failed: ' + res.error);
                      } else {
                        setGenSummaryMsg('Completed');
                      }
                    }}
                    disabled={genSummaryLoading}
                    className={`px-3 py-1 text-sm rounded ${genSummaryLoading ? 'bg-gray-200 text-gray-500' : 'bg-indigo-100 text-indigo-700 hover:bg-indigo-200'}`}
                  >
                    {genSummaryLoading ? 'Generating…' : 'Generate Latest Summary'}
                  </button>
                  {genSummaryMsg && (
                    <span className="text-xs text-gray-600">{genSummaryMsg}</span>
                  )}
                </div>
                <div className="max-h-64 overflow-auto border rounded">
                  <DataFolderViewer compact onSelectFile={(path) => setSelectedFilePath(path)} />
                </div>
              </div>

              {/* Strategies */}
              <StrategyPanel onUseInChat={(filePath) => {
                const rel = filePath.replace(/^data\//, '');
                setSelectedFilePath(rel);
                setInputMessage(`use strategy ${filePath}`);
              }} onQuickEditInChat={(filePath, edit) => {
                const rel = filePath.replace(/^data\//, '');
                setSelectedFilePath(rel);
                setInputMessage(`use strategy ${filePath}\n${edit}`);
              }} />
              
              {/* Active Workflow Info */}
              {selectedWorkflow && (
                <div className="bg-white rounded-lg shadow-lg p-4">
                  <h4 className="font-semibold text-gray-900 mb-2">Active Workflow</h4>
                  <div className="text-sm space-y-1">
                    <p><span className="text-gray-600">Name:</span> {selectedWorkflow.workflow_name}</p>
                    <p><span className="text-gray-600">Progress:</span> {selectedWorkflow.progress_percentage || 0}%</p>
                    <p><span className="text-gray-600">Status:</span> {selectedWorkflow.status || 'Running'}</p>
                  </div>
                </div>
              )}

              {/* Strategy / Decision Cards (from last payload) */}
              {lastFrontendPayload && lastFrontendPayload.output_type && (
                <>
                  <StrategyCard
                    payload={lastFrontendPayload}
                    onUseInChat={(strategyIdOrPath) => {
                      if (!strategyIdOrPath) return;
                      setInputMessage(`use strategy ${strategyIdOrPath}`);
                      setActiveTab('chat');
                    }}
                  />
                  <StrategyListPanel
                    payload={lastFrontendPayload}
                    onUseInChat={(filePath) => {
                      if (!filePath) return;
                      setInputMessage(`use strategy ${filePath}`);
                      setActiveTab('chat');
                    }}
                  />
                  <DecisionPlanCard payload={lastFrontendPayload} />
                  <StrategyBacktestCard payload={lastFrontendPayload} />
                  <StrategyTrackingCard payload={lastFrontendPayload} />
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

// Lightweight inline form component for automation to avoid new files
function AutomationForm({ onRun }) {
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
          <input className="w-full border rounded px-2 py-1" value={amount} onChange={(e)=>setAmount(e.target.value)} />
        </div>
        <div>
          <label className="text-xs text-gray-600">Timeframe</label>
          <input className="w-full border rounded px-2 py-1" value={timeframe} onChange={(e)=>setTimeframe(e.target.value)} placeholder="e.g., 24h or 7d" />
        </div>
        <div>
          <label className="text-xs text-gray-600">Resolution</label>
          <select className="w-full border rounded px-2 py-1" value={res} onChange={(e)=>setRes(e.target.value)}>
            <option>1m</option>
            <option>5m</option>
            <option>15m</option>
          </select>
        </div>
        <div>
          <label className="text-xs text-gray-600">Top N</label>
          <input className="w-full border rounded px-2 py-1" value={topN} onChange={(e)=>setTopN(e.target.value)} />
        </div>
        <div className="md:col-span-2">
          <label className="text-xs text-gray-600">Netuids (optional CSV)</label>
          <input className="w-full border rounded px-2 py-1" value={netuids} onChange={(e)=>setNetuids(e.target.value)} placeholder="e.g., 18,36,62,83,93" />
        </div>
        <div>
          <label className="text-xs text-gray-600">Strategy Type</label>
          <select className="w-full border rounded px-2 py-1" value={strategyType} onChange={(e)=>setStrategyType(e.target.value)}>
            <option>balanced</option>
            <option>conservative</option>
            <option>aggressive</option>
            <option>momentum</option>
          </select>
        </div>
        <div>
          <label className="text-xs text-gray-600">Risk Tolerance</label>
          <select className="w-full border rounded px-2 py-1" value={riskTolerance} onChange={(e)=>setRiskTolerance(e.target.value)}>
            <option>low</option>
            <option>moderate</option>
            <option>high</option>
          </select>
        </div>
      </div>
      <div className="pt-2">
        <button
          onClick={async ()=>{ if (running) return; setRunning(true); try { await onRun({ amount, timeframe, res, top_n: topN, netuids, strategy_type: strategyType, risk_tolerance: riskTolerance }); } finally { setRunning(false); } }}
          className={`px-4 py-2 rounded text-white ${running ? 'bg-gray-400' : 'bg-blue-600 hover:bg-blue-700'}`}
          disabled={running}
        >
          {running ? 'Running…' : 'Run Automation'}
        </button>
      </div>
    </div>
  );
}

export default App;
