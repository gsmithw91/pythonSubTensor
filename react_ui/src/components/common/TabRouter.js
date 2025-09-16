import React from 'react';
import { useAppContext } from '../../context/AppContext';
import LoggedView from '../other/LoggedView';
import PortfolioDashboard from '../portfolio/PortfolioDashboard';
import HealthWidget from './HealthWidget';
import ServicesDashboard from '../services/ServicesDashboard';
import AgentWorkflowPanel from '../agent/AgentWorkflowPanel';
import ReturnsSummaryPage from '../data/ReturnsSummaryPage';
import PriceSnapshotPanel from '../data/PriceSnapshotPanel';
import StrategyLeaderboardPanel from '../strategy/StrategyLeaderboardPanel';
import TradingAdvisorPanel from '../other/TradingAdvisorPanel';
import RebalancePanel from '../portfolio/RebalancePanel';
import AlertRulesPanel from '../alerts/AlertRulesPanel';
import AlertsOverviewPanel from '../alerts/AlertsOverviewPanel';
import LogsPanel from './LogsPanel';
import WorkflowManager from '../agent/WorkflowManager';
import RealtimeProgress from '../agent/RealtimeProgress';
import DataFolderViewer from '../data/DataFolderViewer';
import DocsPanel from '../other/DocsPanel';
import DatabaseExplorer from '../data/DatabaseExplorer';
import SubnetRegistryPanel from '../subnets/SubnetRegistryPanel';
import AgentDirectoryPanel from '../agent/AgentDirectoryPanel';
import DocsViewer from '../other/DocsViewer';
import MCPToolsPanel from '../other/MCPToolsPanel';
import ChatMessage from './ChatMessage';
import StrategyPanel from '../strategy/StrategyPanel';
import StrategyCard from '../strategy/StrategyCard';
import StrategyListPanel from '../strategy/StrategyListPanel';
import DecisionPlanCard from '../other/DecisionPlanCard';
import StrategyBacktestCard from '../strategy/StrategyBacktestCard';
import StrategyTrackingCard from '../strategy/StrategyTrackingCard';
import ReturnsSummaryCard from '../data/ReturnsSummaryCard';
import AlertsPanel from '../alerts/AlertsPanel';
import AnomaliesPanel from '../other/AnomaliesPanel';
import ValidatorInsightsPanel from '../other/ValidatorInsightsPanel';
import MinuteSpikeCard from '../alerts/MinuteSpikeCard';
import TaoStatsCard from '../data/TaoStatsCard';
import StakeCard from '../staking/StakeCard';
import MultiStakeCard from '../staking/MultiStakeCard';
import BacktestsPanel from '../strategy/BacktestsPanel';
import RiskProfilesPanel from '../portfolio/RiskProfilesPanel';
import SystemStatus from './SystemStatus';
import { Bot, Send } from 'lucide-react';
import OrchestratorChat from '../agent/OrchestratorChat';

// Automation form component
const AutomationForm = ({ onRun }) => {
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
};

const TabRouter = (props) => {
  // Pull from context when available (preferred), otherwise fall back to props for compatibility
  const ctx = useAppContext();

  const activeTab = ctx.activeTab ?? props.activeTab;
  const orchestratorApi = ctx.orchestratorApi ?? props.orchestratorApi;
  const selectedWorkflow = ctx.selectedWorkflow ?? props.selectedWorkflow;
  const onWorkflowSelect = props.onWorkflowSelect;

  const messages = ctx.messages ?? props.messages ?? [];
  const inputMessage = ctx.inputMessage ?? props.inputMessage ?? '';
  const setInputMessage = ctx.setInputMessage ?? props.setInputMessage ?? (()=>{});
  const isConnected = ctx.isConnected ?? props.isConnected;
  const handleKeyPress = ctx.handleKeyPress ?? props.handleKeyPress ?? (()=>{});
  const sendMessage = ctx.sendMessage ?? props.sendMessage ?? (()=>{});
  const executeCommand = ctx.executeCommand ?? props.executeCommand ?? (()=>{});
  const copyCommand = ctx.copyCommand ?? props.copyCommand ?? (()=>{});
  const selectedFilePath = ctx.selectedFilePath ?? props.selectedFilePath;
  const setSelectedFilePath = ctx.setSelectedFilePath ?? props.setSelectedFilePath ?? (()=>{});
  const quickActions = ctx.quickActions ?? props.quickActions ?? [];
  const messagesEndRef = ctx.messagesEndRef ?? props.messagesEndRef ?? React.createRef();
  const addMessage = ctx.addMessage ?? props.addMessage ?? (()=>{});
  const setSelectedWorkflow = ctx.setSelectedWorkflow ?? props.setSelectedWorkflow ?? (()=>{});
  const setActiveTab = ctx.setActiveTab ?? props.setActiveTab ?? (()=>{});
  const lastFrontendPayload = ctx.lastFrontendPayload ?? props.lastFrontendPayload;
  const genSummaryLoading = ctx.genSummaryLoading ?? props.genSummaryLoading;
  const genSummaryMsg = ctx.genSummaryMsg ?? props.genSummaryMsg;
  const setGenSummaryLoading = ctx.setGenSummaryLoading ?? props.setGenSummaryLoading ?? (()=>{});
  const setGenSummaryMsg = ctx.setGenSummaryMsg ?? props.setGenSummaryMsg ?? (()=>{});
  
  const renderChatInterface = () => (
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
            onClick={sendMessage}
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

  const renderAutomationForm = () => (
    <div className="space-y-6">
      {/* Main Automation Form */}
      <div className="bg-white rounded-lg shadow p-4 space-y-4">
        <h3 className="text-lg font-semibold text-gray-900">Stake by Timeframe (Returns‑Driven)</h3>
        <p className="text-sm text-gray-600">Backfill OHLC → rank top subnets → generate strategy → convert to staking plan.</p>
        <AutomationForm onRun={async (params) => {
          console.log('Running stake by timeframe with params:', params);
          addMessage({ role: 'user', content: 'Running stake by timeframe automation...' });
          
          const result = await orchestratorApi.runStakeByTimeframe(params);
          if (result.success) {
            addMessage({ role: 'assistant', content: `✅ Automation completed successfully!\n\n${result.message || 'Strategy generated and staking plan created.'}` });
            setSelectedWorkflow(result.workflow);
          } else {
            addMessage({ role: 'assistant', content: `❌ Automation failed: ${result.error || 'Unknown error occurred.'}` });
          }
        }} />
      </div>

      {/* Additional Dashboard Components */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* System Status */}
        <SystemStatus />

        {/* Multi‑Stake */}
        <MultiStakeCard />
        
        {/* Stake */}
        <StakeCard />

        {/* Operations: Risk Profiles */}
        <RiskProfilesPanel />
      </div>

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

      {/* Strategy Cards and Components */}
      {lastFrontendPayload && lastFrontendPayload.output_type && (
        <div className="space-y-4">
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
        </div>
      )}

      {/* Additional Analysis Panels */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <AlertsPanel />
        <AnomaliesPanel />
        <ValidatorInsightsPanel />
        <MinuteSpikeCard />
        <TaoStatsCard />
        <ReturnsSummaryCard orchestratorApi={orchestratorApi} />
        <BacktestsPanel />
      </div>

      {/* Strategies Panel */}
      <StrategyPanel onUseInChat={(filePath) => {
        const rel = filePath.replace(/^data\//, '');
        setSelectedFilePath(rel);
        setInputMessage(`use strategy ${filePath}`);
      }} onQuickEditInChat={(filePath, edit) => {
        const rel = filePath.replace(/^data\//, '');
        setSelectedFilePath(rel);
        setInputMessage(`use strategy ${filePath}\n${edit}`);
      }} />
    </div>
  );

  switch (activeTab) {
    case 'dashboard':
      return (
        <LoggedView name="PortfolioDashboard">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-4">
            <div className="lg:col-span-1">
              <HealthWidget orchestratorApi={orchestratorApi} />
            </div>
            <div className="lg:col-span-2">
              <PortfolioDashboard orchestratorApi={orchestratorApi} />
            </div>
          </div>
        </LoggedView>
      );

    case 'services':
      return (
        <LoggedView name="ServicesDashboard">
          <ServicesDashboard />
        </LoggedView>
      );

    case 'agent_workflows':
      return (
        <LoggedView name="AgentWorkflowPanel">
          <AgentWorkflowPanel />
        </LoggedView>
      );

    case 'returns':
      return (
        <LoggedView name="ReturnsSummaryPage">
          <div className="space-y-6">
            <ReturnsSummaryPage orchestratorApi={orchestratorApi} />
          </div>
        </LoggedView>
      );

    case 'price':
      return (
        <LoggedView name="PriceSnapshotPanel">
          <PriceSnapshotPanel />
        </LoggedView>
      );

    case 'leaderboard':
      return (
        <LoggedView name="StrategyLeaderboardPanel">
          <StrategyLeaderboardPanel />
        </LoggedView>
      );

    case 'trading_advisor':
      return (
        <LoggedView name="TradingAdvisorPanel">
          <TradingAdvisorPanel />
        </LoggedView>
      );

    case 'rebalance':
      return (
        <LoggedView name="RebalancePanel">
          <RebalancePanel />
        </LoggedView>
      );

    case 'alert_rules':
      return (
        <LoggedView name="AlertRulesPanel">
          <AlertRulesPanel />
        </LoggedView>
      );

    case 'alerts':
      return (
        <LoggedView name="AlertsOverviewPanel">
          <AlertsOverviewPanel orchestratorApi={orchestratorApi} />
        </LoggedView>
      );

    case 'logs':
      return (
        <LoggedView name="LogsPanel">
          <LogsPanel orchestratorApi={orchestratorApi} />
        </LoggedView>
      );

    case 'workflows':
      return <WorkflowManager orchestratorApi={orchestratorApi} onWorkflowSelect={onWorkflowSelect} />;

    case 'automation':
      return renderAutomationForm();

    case 'progress':
      return (
        <LoggedView name="RealtimeProgress">
          <RealtimeProgress 
            workflowId={selectedWorkflow?.workflow_id} 
            orchestratorApi={orchestratorApi}
            onComplete={(data) => {
              console.log('Workflow completed', { hasData: !!data });
            }}
          />
        </LoggedView>
      );

    case 'data':
      return (
        <LoggedView name="DataFolderViewer">
          <DataFolderViewer />
        </LoggedView>
      );

    case 'databases':
      return (
        <LoggedView name="DatabaseExplorer">
          <DatabaseExplorer />
        </LoggedView>
      );

    case 'subnet_docs':
      return (
        <LoggedView name="DocsPanel">
          <DocsPanel />
        </LoggedView>
      );

    case 'registry':
      return (
        <LoggedView name="SubnetRegistryPanel">
          <SubnetRegistryPanel />
        </LoggedView>
      );

    case 'agents':
      return (
        <LoggedView name="AgentDirectoryPanel">
          <AgentDirectoryPanel />
        </LoggedView>
      );

    case 'docs':
      return (
        <LoggedView name="DocsViewer">
          <DocsViewer />
        </LoggedView>
      );

    case 'mcp':
      return (
        <LoggedView name="MCPToolsPanel">
          <MCPToolsPanel orchestratorApi={orchestratorApi} />
        </LoggedView>
      );

    case 'chat':
      return (
        <div
          className="h-full flex"
          style={{
            /* Fill remaining viewport below the header; avoid page scroll */
            height: 'calc(100vh - 112px)',
            width: '100%',
            flex: 1,
            overflow: 'hidden'
          }}
        >
          <OrchestratorChat />
        </div>
      );

    default:
      return <PortfolioDashboard orchestratorApi={orchestratorApi} />;
  }
};

export default TabRouter;
