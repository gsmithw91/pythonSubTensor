import React from 'react';
import AutomationForm from './AutomationForm';
import SystemStatus from './SystemStatus';
import MultiStakeCard from '../staking/MultiStakeCard';
import StakeCard from '../staking/StakeCard';
import RiskProfilesPanel from '../portfolio/RiskProfilesPanel';
import DataFolderViewer from '../data/DataFolderViewer';
import StrategyCard from '../strategy/StrategyCard';
import StrategyListPanel from '../strategy/StrategyListPanel';
import DecisionPlanCard from '../other/DecisionPlanCard';
import StrategyBacktestCard from '../strategy/StrategyBacktestCard';
import StrategyTrackingCard from '../strategy/StrategyTrackingCard';
import AlertsPanel from '../alerts/AlertsPanel';
import AnomaliesPanel from '../other/AnomaliesPanel';
import ValidatorInsightsPanel from '../other/ValidatorInsightsPanel';
import MinuteSpikeCard from '../alerts/MinuteSpikeCard';
import TaoStatsCard from '../data/TaoStatsCard';
import ReturnsSummaryCard from '../data/ReturnsSummaryCard';
import BacktestsPanel from '../strategy/BacktestsPanel';
import StrategyPanel from '../strategy/StrategyPanel';

const AutomationDashboard = ({
  orchestratorApi,
  addMessage,
  setSelectedWorkflow,
  selectedFilePath,
  setSelectedFilePath,
  genSummaryLoading,
  genSummaryMsg,
  setGenSummaryLoading,
  setGenSummaryMsg,
  lastFrontendPayload,
  setInputMessage,
  setActiveTab
}) => {
  return (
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
};

export default AutomationDashboard;
