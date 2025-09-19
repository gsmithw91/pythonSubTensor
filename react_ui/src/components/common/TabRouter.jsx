import React from 'react';
import { useAppContext } from '../../context/AppContext';
import LoggedView from '../other/LoggedView';
import PortfolioUnifiedDashboard from '../portfolio/PortfolioUnifiedDashboard';
import HealthWidget from './HealthWidget';
import ServicesDashboard from '../services/ServicesDashboard';
import AgentWorkflowPanel from '../agent/AgentWorkflowPanel';
import ReturnsSummaryPage from '../data/ReturnsSummaryPage';
import PriceSnapshotPanel from '../data/PriceSnapshotPanel';
import StrategyDashboard from '../strategy/StrategyDashboard';
import TradingAdvisorPanel from '../other/TradingAdvisorPanel';
import AlertsDashboard from '../alerts/AlertsDashboard';
import LogsPanel from './LogsPanel';
import WorkflowManager from '../agent/WorkflowManager';
import RealtimeProgress from '../agent/RealtimeProgress';
import DataFolderViewer from '../data/DataFolderViewer';
import DocsPanel from '../other/DocsPanel';
import DatabaseExplorer from '../data/DatabaseExplorer';
import SubnetRegistryPanel from '../subnets/SubnetRegistryPanel';
import DocsViewer from '../other/DocsViewer';
import MCPToolsPanel from '../other/MCPToolsPanel';
import OrchestratorChat from '../agent/OrchestratorChat';
import ChatInterface from './ChatInterface';
import AutomationDashboard from './AutomationDashboard';
import PaperTradingPage from '../paper/PaperTradingPage';

const TabRouter = (props) => {
  // Pull from context when available (preferred), otherwise fall back to props for compatibility
  const ctx = useAppContext();

  const activeTab = ctx.activeTab ?? props.activeTab;
  const orchestratorApi = ctx.orchestratorApi ?? props.orchestratorApi;
  const selectedWorkflow = ctx.selectedWorkflow ?? props.selectedWorkflow;
  const onWorkflowSelect = props.onWorkflowSelect;

  const messages = ctx.messages ?? props.messages ?? [];
  const inputMessage = ctx.inputMessage ?? props.inputMessage ?? '';
  const setInputMessage = ctx.setInputMessage ?? props.setInputMessage ?? (() => {});
  const isConnected = ctx.isConnected ?? props.isConnected;
  const handleKeyPress = ctx.handleKeyPress ?? props.handleKeyPress ?? (() => {});
  const sendMessage = ctx.sendMessage ?? props.sendMessage ?? (() => {});
  const executeCommand = ctx.executeCommand ?? props.executeCommand ?? (() => {});
  const copyCommand = ctx.copyCommand ?? props.copyCommand ?? (() => {});
  const selectedFilePath = ctx.selectedFilePath ?? props.selectedFilePath;
  const setSelectedFilePath = ctx.setSelectedFilePath ?? props.setSelectedFilePath ?? (() => {});
  const quickActions = ctx.quickActions ?? props.quickActions ?? [];
  const messagesEndRef = ctx.messagesEndRef ?? props.messagesEndRef ?? React.createRef();
  const addMessage = ctx.addMessage ?? props.addMessage ?? (() => {});
  const setSelectedWorkflow = ctx.setSelectedWorkflow ?? props.setSelectedWorkflow ?? (() => {});
  const setActiveTab = ctx.setActiveTab ?? props.setActiveTab ?? (() => {});
  const lastFrontendPayload = ctx.lastFrontendPayload ?? props.lastFrontendPayload;
  const genSummaryLoading = ctx.genSummaryLoading ?? props.genSummaryLoading;
  const genSummaryMsg = ctx.genSummaryMsg ?? props.genSummaryMsg;
  const setGenSummaryLoading = ctx.setGenSummaryLoading ?? props.setGenSummaryLoading ?? (() => {});
  const setGenSummaryMsg = ctx.setGenSummaryMsg ?? props.setGenSummaryMsg ?? (() => {});

  // Organize tabs into logical groups for better maintainability
  const renderTab = () => {
    switch (activeTab) {
      // === CORE DASHBOARD ===
      case 'dashboard':
        return (
          <LoggedView name="PortfolioDashboard">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-4">
              <div className="lg:col-span-1">
                <HealthWidget orchestratorApi={orchestratorApi} />
              </div>
              <div className="lg:col-span-2">
                <PortfolioUnifiedDashboard orchestratorApi={orchestratorApi} />
              </div>
            </div>
          </LoggedView>
        );

      // === PORTFOLIO & TRADING ===
      case 'rebalance':
        return (
          <LoggedView name="PortfolioRebalance">
            <PortfolioUnifiedDashboard orchestratorApi={orchestratorApi} />
          </LoggedView>
        );

      case 'strategy':
      case 'leaderboard':
        return (
          <LoggedView name="StrategyDashboard">
            <StrategyDashboard 
              onUseInChat={addMessage}
              onQuickEditInChat={(filePath, prompt) => addMessage(`Edit strategy ${filePath}: ${prompt}`)}
            />
          </LoggedView>
        );

      case 'trading_advisor':
        return (
          <LoggedView name="TradingAdvisorPanel">
            <TradingAdvisorPanel />
          </LoggedView>
        );

      case 'paper':
        return (
          <LoggedView name="PaperTradingPage">
            <PaperTradingPage />
          </LoggedView>
        );

      // === MONITORING & ALERTS ===
      case 'alerts':
      case 'alert_rules':
        return (
          <LoggedView name="AlertsDashboard">
            <AlertsDashboard orchestratorApi={orchestratorApi} />
          </LoggedView>
        );

      case 'services':
        return (
          <LoggedView name="ServicesDashboard">
            <ServicesDashboard />
          </LoggedView>
        );

      case 'logs':
        return (
          <LoggedView name="LogsPanel">
            <LogsPanel orchestratorApi={orchestratorApi} />
          </LoggedView>
        );

      // === DATA & ANALYTICS ===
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

      // === AGENT & AUTOMATION ===
      case 'agent_workflows':
        return (
          <LoggedView name="AgentWorkflowPanel">
            <AgentWorkflowPanel />
          </LoggedView>
        );

      case 'workflows':
        return <WorkflowManager orchestratorApi={orchestratorApi} onWorkflowSelect={onWorkflowSelect} />;

      case 'automation':
        return (
          <AutomationDashboard
            orchestratorApi={orchestratorApi}
            addMessage={addMessage}
            setSelectedWorkflow={setSelectedWorkflow}
            selectedFilePath={selectedFilePath}
            setSelectedFilePath={setSelectedFilePath}
            genSummaryLoading={genSummaryLoading}
            genSummaryMsg={genSummaryMsg}
            setGenSummaryLoading={setGenSummaryLoading}
            setGenSummaryMsg={setGenSummaryMsg}
            lastFrontendPayload={lastFrontendPayload}
            setInputMessage={setInputMessage}
            setActiveTab={setActiveTab}
          />
        );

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

      // === SUBNET & NETWORK ===
      case 'registry':
        return (
          <LoggedView name="SubnetRegistryPanel">
            <SubnetRegistryPanel />
          </LoggedView>
        );

      case 'subnet_docs':
        return (
          <LoggedView name="DocsPanel">
            <DocsPanel />
          </LoggedView>
        );

      // === TOOLS & UTILITIES ===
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

      // === DEFAULT ===
      default:
        return <PortfolioUnifiedDashboard orchestratorApi={orchestratorApi} />;
    }
  };

  return renderTab();
};

export default TabRouter;
