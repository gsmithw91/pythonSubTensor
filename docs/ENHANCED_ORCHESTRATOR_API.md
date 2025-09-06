# Enhanced Orchestrator API Documentation

## 🎯 Overview

The Enhanced Orchestrator Agent provides sophisticated multi-agent coordination with comprehensive JSON API support for React frontend integration. This system enables complex workflows with real-time progress tracking, cross-agent state sharing, and structured data output optimized for frontend consumption.

## 🌟 Key Features

- **JSON API Integration**: All workflows can output structured JSON for React frontend
- **Real-Time Updates**: Progress streaming for live dashboard updates  
- **Cross-Agent State Sharing**: Sophisticated multi-agent coordination with shared context
- **Frontend Metadata**: Data schemas and UI suggestions for optimal React rendering
- **Enhanced Monitoring**: Comprehensive metrics, execution times, and progress tracking
- **Backward Compatibility**: Legacy workflows still supported for simple use cases

## 🚀 Quick Start

### Basic Agent Execution
```python
from tools.tools_orchestrator import execute_agent_command

# Execute single agent command
result = execute_agent_command(
    agent_name="stake_agent",
    command="get_portfolio_status",
    parameters={"wallet_name": "MyWallet"}
)

# Quick returns (direct analysis tool)
returns = execute_agent_command(
    agent_name="analysis_agent",
    command="quick_returns_summary",
    parameters={"scope":"staked","timeframe":"1h","res_hint":"1m","mode":"all","top_n":10}
)
```

### Enhanced Workflow with JSON Output
```python
from tools.tools_orchestrator import (
    create_workflow_state_enhanced,
    execute_workflow_step_enhanced
)

# Create enhanced workflow
workflow = create_workflow_state_enhanced(
    workflow_name="complete_portfolio_analysis",
    parameters={"wallet_name": "MyWallet"},
    output_format="json",
    enable_real_time_updates=True
)

# Execute workflow steps
step_result = execute_workflow_step_enhanced(workflow["workflow_id"])
```

## 📋 Enhanced Workflow Templates

### 🌟 Frontend-Ready Templates

#### `complete_portfolio_analysis` - Portfolio Dashboard Data
**Purpose**: Comprehensive portfolio analysis with JSON output for React dashboards

**Steps**:
1. `stake_agent` → Get portfolio status (JSON)
2. `subnet_data_agent` → Get performance data (JSON)  
3. `analysis_agent` → Analyze portfolio performance (JSON)
4. `strategy_agent` → Generate optimization recommendations (JSON)

**Required Parameters**:
- `wallet_name`: string

**Features**:
- JSON output with frontend metadata
- UI suggestions for React components
- Data schemas for type safety

**Example Usage**:
```python
workflow = create_workflow_state_enhanced(
    workflow_name="complete_portfolio_analysis",
    parameters={"wallet_name": "MyWallet"},
    output_format="json",
    enable_real_time_updates=False
)
```

#### `investment_pipeline_with_execution` - Full Investment Pipeline
**Purpose**: Complete investment analysis with execution and real-time progress tracking

**Steps**:
1. `subnet_data_agent` → Export comprehensive data (JSON)
2. `data_loader_agent` → Prepare analysis datasets (JSON)
3. `analysis_agent` → Generate investment insights (JSON)
4. `strategy_agent` → Generate investment strategy (JSON)
5. `decision_agent` → Create execution plan (JSON)
6. `stake_agent` → Execute investment strategy (JSON)

**Required Parameters**:
- `investment_amount`: number
- `risk_tolerance`: string ("conservative", "moderate", "aggressive")
- `subnet_ids`: array of integers

**Features**:
- Real-time updates with progress streaming
- Cross-agent state sharing
- Frontend-compatible JSON output
- Complete audit trail

**Example Usage**:
```python
workflow = create_workflow_state_enhanced(
    workflow_name="investment_pipeline_with_execution",
    parameters={
        "investment_amount": 5.0,
        "risk_tolerance": "moderate", 
        "subnet_ids": [82, 94]
    },
    output_format="json",
    enable_real_time_updates=True
)
```

## 🔧 Core API Functions

### Enhanced Workflow Management

#### `create_workflow_state_enhanced()`
Create enhanced workflow with JSON output and real-time tracking.

```python
def create_workflow_state_enhanced(
    workflow_name: str,
    parameters: Optional[Dict[str, Any]] = None,
    output_format: str = "json",
    enable_real_time_updates: bool = False
) -> Dict[str, Any]
```

**Parameters**:
- `workflow_name`: Name of workflow template
- `parameters`: Workflow-specific parameters
- `output_format`: "json", "text", or "both"
- `enable_real_time_updates`: Enable progress streaming

**Returns**:
```json
{
  "success": true,
  "workflow_id": "complete_portfolio_analysis_20240904_133537_bdae8a43",
  "workflow_state": {
    "json_output": {"enabled": true},
    "real_time_updates": true,
    "shared_context": {},
    "steps_status": [...]
  }
}
```

#### `execute_workflow_step_enhanced()`
Execute workflow step with cross-agent state sharing.

```python
def execute_workflow_step_enhanced(
    workflow_id: str,
    step_number: Optional[int] = None
) -> Dict[str, Any]
```

**Returns**:
```json
{
  "success": true,
  "workflow_id": "workflow_id",
  "step_number": 1,
  "step_result": {...},
  "workflow_status": "running",
  "progress_percentage": 25,
  "next_step": 2,
  "json_output": {...}
}
```

#### `get_workflow_status_enhanced()`
Get comprehensive workflow status with metrics.

```python
def get_workflow_status_enhanced(workflow_id: str) -> Dict[str, Any]
```

**Returns**:
```json
{
  "workflow_id": "workflow_id",
  "status": "running",
  "progress_percentage": 60,
  "current_step": 3,
  "total_steps": 5,
  "progress_details": {
    "completed": 2,
    "failed": 0,
    "running": 1,
    "pending": 2
  },
  "execution_metrics": {
    "total_execution_time": 45.2,
    "average_step_time": 22.6,
    "estimated_remaining_time": 45.2
  },
  "shared_context": {...},
  "json_output": {...}
}
```

### Frontend Integration

#### `format_output_for_frontend()`
Format agent output for React frontend consumption.

```python
def format_output_for_frontend(
    data: Dict[str, Any],
    output_type: str = "portfolio_status",
    include_metadata: bool = True
) -> Dict[str, Any]
```

**Supported Output Types**:
- `portfolio_status`: Portfolio dashboard data
- `analysis_report`: Analysis results and insights
- `investment_strategy`: Strategy recommendations
- `workflow_progress`: Real-time progress updates

**Returns**:
```json
{
  "success": true,
  "output_type": "portfolio_status",
  "timestamp": "2024-09-04T17:30:00.000Z",
  "data": {...},
  "metadata": {
    "format_version": "1.0",
    "frontend_compatible": true,
    "data_schema": {
      "total_stake": "number",
      "available_balance": "number",
      "positions": "array",
      "risk_metrics": "object"
    },
    "ui_suggestions": {
      "layout": "dashboard",
      "primary_metric": "total_stake", 
      "chart_type": "pie_chart",
      "color_scheme": "blue_green"
    }
  }
}
```

#### `get_workflow_progress_stream()`
Get real-time progress updates for frontend streaming.

```python
def get_workflow_progress_stream(workflow_id: str) -> Dict[str, Any]
```

**Returns**:
```json
{
  "workflow_id": "workflow_id",
  "status": "running",
  "progress_percentage": 60,
  "current_step": 3,
  "total_steps": 5,
  "latest_updates": [...],
  "last_update": "2024-09-04T17:32:15.000Z",
  "streaming_enabled": true
}
```

## 🎨 React Frontend Integration

### Portfolio Dashboard Component Example

```jsx
import React, { useState, useEffect } from 'react';

const PortfolioDashboard = () => {
  const [portfolioData, setPortfolioData] = useState(null);
  const [workflowId, setWorkflowId] = useState(null);
  const [progress, setProgress] = useState(0);

  // Start portfolio analysis workflow
  const analyzePortfolio = async (walletName) => {
    const response = await fetch('/api/orchestrator/workflow', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        workflow_name: 'complete_portfolio_analysis',
        parameters: { wallet_name: walletName },
        output_format: 'json',
        enable_real_time_updates: true
      })
    });
    
    const result = await response.json();
    setWorkflowId(result.workflow_id);
    
    // Start real-time progress monitoring
    monitorProgress(result.workflow_id);
  };

  // Monitor workflow progress
  const monitorProgress = async (workflowId) => {
    const interval = setInterval(async () => {
      const response = await fetch(`/api/orchestrator/progress/${workflowId}`);
      const progress = await response.json();
      
      setProgress(progress.progress_percentage);
      
      if (progress.status === 'completed') {
        clearInterval(interval);
        // Get final results
        const finalResponse = await fetch(`/api/orchestrator/status/${workflowId}`);
        const finalData = await finalResponse.json();
        setPortfolioData(finalData.shared_context);
      }
    }, 1000);
  };

  return (
    <div className="portfolio-dashboard">
      <h2>Portfolio Analysis</h2>
      
      {progress > 0 && progress < 100 && (
        <div className="progress-bar">
          <div className="progress-fill" style={{width: `${progress}%`}}></div>
          <span>{progress}% Complete</span>
        </div>
      )}
      
      {portfolioData && (
        <div className="portfolio-data">
          <div className="total-value">
            Total Stake: {portfolioData.total_stake} TAO
          </div>
          
          <div className="positions">
            {portfolioData.positions?.map(position => (
              <div key={position.subnet_id} className="position-card">
                <h3>Subnet {position.subnet_id}</h3>
                <p>Stake: {position.stake_amount} TAO</p>
                <p>Percentage: {position.percentage}%</p>
              </div>
            ))}
          </div>
          
          <div className="risk-metrics">
            <h3>Risk Metrics</h3>
            <p>Concentration Risk: {portfolioData.risk_metrics?.concentration_risk}</p>
            <p>Diversification Score: {portfolioData.risk_metrics?.diversification_score}</p>
          </div>
        </div>
      )}
      
      <button onClick={() => analyzePortfolio('MyWallet')}>
        Analyze Portfolio
      </button>
    </div>
  );
};
```

### Real-Time Workflow Progress Component

```jsx
import React, { useState, useEffect } from 'react';

const WorkflowProgress = ({ workflowId }) => {
  const [progress, setProgress] = useState(null);

  useEffect(() => {
    if (!workflowId) return;

    const eventSource = new EventSource(`/api/orchestrator/stream/${workflowId}`);
    
    eventSource.onmessage = (event) => {
      const update = JSON.parse(event.data);
      setProgress(update);
    };

    return () => eventSource.close();
  }, [workflowId]);

  if (!progress) return <div>Loading...</div>;

  return (
    <div className="workflow-progress">
      <h3>Workflow Progress</h3>
      
      <div className="progress-header">
        <span>Status: {progress.status}</span>
        <span>{progress.progress_percentage}% Complete</span>
      </div>
      
      <div className="progress-bar">
        <div 
          className="progress-fill" 
          style={{width: `${progress.progress_percentage}%`}}
        ></div>
      </div>
      
      <div className="step-details">
        <p>Step {progress.current_step} of {progress.total_steps}</p>
        
        {progress.latest_updates?.map((update, index) => (
          <div key={index} className="update-item">
            <span className="timestamp">
              {new Date(update.timestamp).toLocaleTimeString()}
            </span>
            <span className="step-info">
              Step {update.step_completed}: {update.step_result.agent}
            </span>
            <span className={`status ${update.step_result.status}`}>
              {update.step_result.status}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
};
```

## 🛡️ Error Handling

### Common Error Responses

```json
{
  "error": "Workflow template 'invalid_workflow' not found",
  "timestamp": "2024-09-04T17:30:00.000Z"
}
```

### Retry Logic Example

```javascript
const executeWithRetry = async (fn, maxRetries = 3) => {
  for (let i = 0; i < maxRetries; i++) {
    try {
      return await fn();
    } catch (error) {
      if (i === maxRetries - 1) throw error;
      await new Promise(resolve => setTimeout(resolve, 1000 * (i + 1)));
    }
  }
};
```

## 📊 Monitoring and Metrics

### Workflow Metrics
- **Execution Time**: Total and per-step timing
- **Success Rate**: Completed vs failed workflows
- **Agent Performance**: Individual agent execution metrics
- **Resource Usage**: Memory and processing requirements

### Dashboard Metrics Example
```json
{
  "metrics": {
    "total_workflows": 1247,
    "success_rate": 94.2,
    "average_execution_time": 28.5,
    "agent_performance": {
      "stake_agent": {"success_rate": 98.1, "avg_time": 5.2},
      "analysis_agent": {"success_rate": 96.3, "avg_time": 12.8}
    }
  }
}
```

## 🔐 Security Considerations

### API Authentication
- Implement JWT tokens for API access
- Rate limiting for workflow creation
- Input validation for all parameters
- Secure storage of workflow states

### Data Privacy
- Wallet information encryption
- Audit logs for sensitive operations
- Access control for workflow data
- Secure inter-agent communication

## 🚀 Production Deployment

### Environment Variables
```bash
OLLAMA_MODEL=gpt-oss:20b
BTCLI_PASSWORD=your_secure_password
ORCHESTRATOR_LOG_LEVEL=INFO
WORKFLOW_STATE_DIR=/secure/path/to/workflows
```

### Docker Configuration
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install uv for fast, reproducible installs
RUN pip install --no-cache-dir uv

# Copy dependency manifests and sync
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen

# Copy application code
COPY . .

EXPOSE 8000
CMD ["python", "-m", "uvicorn", "web_api:app", "--host", "0.0.0.0"]
```

### Scaling Considerations
- Use Redis for workflow state persistence
- Implement worker queues for agent execution
- Load balancing for multiple orchestrator instances
- Database clustering for high availability

## 📚 Additional Resources

- [Agent Development Guide](./AGENT_DOCUMENTATION.md)
- [Workflow Template Creation](./WORKFLOW_TEMPLATES.md)
- [React Integration Examples](./react_examples/)
- [API Testing Scripts](./tests/test_enhanced_orchestrator.py)
