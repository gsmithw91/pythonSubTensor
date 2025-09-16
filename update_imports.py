
import os
import re
from default_api import run_shell_command, read_file, replace

# A mapping of moved components to their new subdirectories
COMPONENT_MAP = {
    # common
    'BottomDrawer': 'common',
    'ChatMessage': 'common',
    'ConnectivityBadge': 'common',
    'ErrorBoundary': 'common',
    'HealthWidget': 'common',
    'LoggingControls': 'common',
    'LogsPanel': 'common',
    'Sidebar': 'common',
    'SubnetIcon': 'common',
    'SystemStatus': 'common',
    'TabRouter': 'common',
    # services
    'ServiceCategoryNav': 'services',
    'ServiceConfigModal': 'services',
    'ServiceHealthCard': 'services',
    'ServicesDashboard': 'services',
    'ServicesStatusCard': 'services',
    # alerts
    'AlertRulesPanel': 'alerts',
    'AlertsOverviewPanel': 'alerts',
    'AlertsPanel': 'alerts',
    'AlertsSettingsCard': 'alerts',
    'AlertsWatchlistCard': 'alerts',
    'MinuteSpikeCard': 'alerts',
    # portfolio
    'PortfolioDashboard': 'portfolio',
    'PlannedOpsCard': 'portfolio',
    'RebalancePanel': 'portfolio',
    'RebalanceRulesPanel': 'portfolio',
    'RiskProfilesPanel': 'portfolio',
    # staking
    'MultiStakeCard': 'staking',
    'StakeCard': 'staking',
    'StakeExecutionResultsCard': 'staking',
    # strategy
    'StrategyBacktestCard': 'strategy',
    'StrategyCard': 'strategy',
    'StrategyLeaderboardPanel': 'strategy',
    'StrategyListPanel': 'strategy',
    'StrategyPanel': 'strategy',
    'StrategyTrackingCard': 'strategy',
    'BacktestsPanel': 'strategy',
    # subnets
    'SubnetCard': 'subnets',
    'SubnetGrid': 'subnets',
    'SubnetRegistryPanel': 'subnets',
    # agent
    'AgentDirectoryPanel': 'agent',
    'AgentPanel': 'agent',
    'AgentWorkflowPanel': 'agent',
    'OrchestratorChat': 'agent',
    'RealtimeProgress': 'agent',
    'WorkflowManager': 'agent',
    # data
    'DatabaseExplorer': 'data',
    'DataFolderViewer': 'data',
    'PriceSnapshotPanel': 'data',
    'ReturnsSummaryCard': 'data',
    'ReturnsSummaryPage': 'data',
    'TaoStatsCard': 'data',
    # other
    'AnomaliesPanel': 'other',
    'DecisionPlanCard': 'other',
    'DocsPanel': 'other',
    'DocsViewer': 'other',
    'LoggedView': 'other',
    'MCPToolsPanel': 'other',
    'TradingAdvisorPanel': 'other',
    'ValidatorInsightsPanel': 'other',
}

def update_imports():
    for component, new_dir in COMPONENT_MAP.items():
        print(f"Processing component: {component}")
        # Find files that import the component
        command = f"find react_ui/src -name \"*.js\" -o -name \"*.jsx\" | xargs grep -l 'import {{component}} from'"
        result = run_shell_command(command=command, description=f"Finding files that import {component}")
        
        if result.stdout:
            files_to_update = result.stdout.strip().split('\n')
            for file_path in files_to_update:
                print(f"  Updating file: {file_path}")
                # Read the file content
                file_content = read_file(absolute_path=file_path).stdout
                
                # Update the import path
                old_import = f"import {component} from './components/{component}'"
                new_import = f"import {component} from './components/{new_dir}/{component}'"
                
                # Also handle cases where the import is from a different relative path
                # This is a simplified example. A more robust solution would be needed for complex cases.
                file_content = file_content.replace(f"from '../components/{component}'", f"from '../components/{new_dir}/{component}'")
                file_content = file_content.replace(f"from '../../components/{component}'", f"from '../../components/{new_dir}/{component}'")

                replace(file_path=file_path, old_string=old_import, new_string=new_import)

if __name__ == "__main__":
    update_imports()
