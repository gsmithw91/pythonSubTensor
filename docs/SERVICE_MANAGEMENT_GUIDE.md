# Service Management Guide

## Overview

This guide explains how to determine which services are working/not working and how to control them using the enhanced service management system.

## Service Health Detection

### 1. Basic Service Status Check

```bash
# Get overall service status
curl http://localhost:5001/api/services/status

# Get service registry with capabilities
curl http://localhost:5001/api/services/registry
```

### 2. Enhanced Health Monitoring

```bash
# Get comprehensive health for all services
curl http://localhost:5001/api/services/manage/health

# Get detailed health for specific service
curl http://localhost:5001/api/services/manage/health/price_alert_service

# Get diagnostics for a service
curl http://localhost:5001/api/services/manage/diagnostics/discord_bot_service_enhanced
```

## Service Control Operations

### 1. Individual Service Control

```bash
# Start a service
curl -X POST http://localhost:5001/api/services/manage/control/price_alert_service/start

# Stop a service
curl -X POST http://localhost:5001/api/services/manage/control/price_alert_service/stop

# Restart a service
curl -X POST http://localhost:5001/api/services/manage/control/price_alert_service/restart
```

### 2. Batch Service Control

```bash
# Start multiple services
curl -X POST http://localhost:5001/api/services/manage/batch-control \
  -H "Content-Type: application/json" \
  -d '{
    "services": ["price_alert_service", "discord_bot_service_enhanced"],
    "action": "start"
  }'

# Stop all alert services
curl -X POST http://localhost:5001/api/services/manage/batch-control \
  -H "Content-Type: application/json" \
  -d '{
    "services": ["price_alert_service", "all_subnets_alert_service", "portfolio_risk_alert_service"],
    "action": "stop"
  }'
```

### 3. Auto-Healing

```bash
# Auto-heal all services
curl -X POST http://localhost:5001/api/services/manage/auto-heal

# Auto-heal specific services
curl -X POST http://localhost:5001/api/services/manage/auto-heal \
  -H "Content-Type: application/json" \
  -d '{
    "services": ["price_alert_service", "discord_bot_service_enhanced"]
  }'
```

## Service Configuration Management

### 1. Get Service Configuration

```bash
# Get config from best available source
curl http://localhost:5001/api/services/config/price_alert_service

# Get config from specific source
curl "http://localhost:5001/api/services/config/price_alert_service?source=database"
curl "http://localhost:5001/api/services/config/price_alert_service?source=environment"

# Get config as YAML
curl "http://localhost:5001/api/services/config/price_alert_service?format=yaml"
```

### 2. Update Service Configuration

```bash
# Update service config
curl -X POST http://localhost:5001/api/services/config/price_alert_service \
  -H "Content-Type: application/json" \
  -d '{
    "config": {
      "PRICE_ALERT_INTERVAL_SECONDS": 60,
      "ENABLE_PRICE_ALERT_SERVICE": true
    },
    "target": "database",
    "updated_by": "admin"
  }'

# Update with YAML
curl -X POST http://localhost:5001/api/services/config/discord_bot_service_enhanced \
  -H "Content-Type: application/json" \
  -d '{
    "yaml": "DISCORD_TOKEN: Bot your_token_here\nDISCORD_CHANNEL_ID: 123456789",
    "target": "database"
  }'
```

### 3. Configuration Validation

```bash
# Validate config without saving
curl -X POST http://localhost:5001/api/services/config/price_alert_service/validate \
  -H "Content-Type: application/json" \
  -d '{
    "config": {
      "PRICE_ALERT_INTERVAL_SECONDS": 5,
      "ENABLE_PRICE_ALERT_SERVICE": true
    }
  }'
```

## Service Health Scoring System

Services are scored 0-100 based on:

- **Running Status (40 points)**: Is the service actively running?
- **Health Check (30 points)**: Does the service pass its health check?
- **Dependencies (20 points)**: Are all dependencies healthy?
- **Metrics (10 points)**: Are metrics being collected?

### Health Status Levels

- **healthy** (80-100): Service is fully operational
- **degraded** (60-79): Service is running but has issues
- **unhealthy** (40-59): Service has significant problems
- **critical** (0-39): Service is barely functional
- **stopped** (0): Service is not running

## Service Categories

### Alert Services
- `price_alert_service` - Price-based alerts
- `all_subnets_alert_service` - Subnet monitoring
- `portfolio_risk_alert_service` - Portfolio risk alerts
- `rebalance_alert_service` - Rebalancing alerts
- `five_minute_alert_service` - High-frequency alerts
- `multi_timeframe_alert_manager` - Multi-timeframe coordination
- `strategy_alert_handler` - Strategy-based alerts
- `alert_tier_manager` - Alert escalation
- `alerts_router_service` - Alert routing

### Discord Services
- `discord_bot_service_enhanced` - Enhanced Discord bot

### Notification Services
- `email_notifier` - SMTP email notifications
- `slack_notifier` - Slack webhook notifications

### Core Services
- `generic_db_service` - Database operations

### Data Services
- `ohlc_db_service` - OHLC data management
- `price_snapshot_service` - Price snapshots
- `subnet_docs_service` - Subnet documentation

### Monitoring Services
- `anomaly_detector_service` - Anomaly detection
- `minute_spike_service` - Price spike detection
- `ohlc_minute_service` - Real-time OHLC collection

### Execution Services
- `rebalance_execution_service` - Portfolio rebalancing
- `retry_processor` - Retry logic processing

### Automated Trading (Manager API)
In addition to the traditional service registry, the automated trading manager exposes a dedicated API under `/api/auto-trader` to manage multiple trader instances (dry/paper/live), view receipts and PnL, and fetch insights.

Key endpoints:
- Instances
  - GET `/api/auto-trader/instances`
  - POST `/api/auto-trader/instances` {service_id, config}
  - POST `/api/auto-trader/instances/propose-from-text` {text}
  - GET `/api/auto-trader/instances/<id>/status`
  - POST `/api/auto-trader/instances/<id>/(start|stop|run-now)`
  - GET/POST `/api/auto-trader/instances/<id>/config`
- Events & Receipts & Returns
  - GET `/api/auto-trader/instances/<id>/events?limit=50`
  - GET `/api/auto-trader/instances/<id>/receipts?limit=100`
  - GET `/api/auto-trader/instances/<id>/returns`
  - GET `/api/auto-trader/instances/<id>/returns-detailed?mode=realized|unrealized`
  - GET `/api/auto-trader/instances/<id>/returns/export?format=csv|png[&type=bar|equity]`
- Insights & Performance & Leaderboard
  - GET `/api/auto-trader/instances/<id>/insight`
  - GET `/api/auto-trader/instances/<id>/performance?timeframe=24h&interval=1h`
  - GET `/api/auto-trader/leaderboard?timeframe=24h&interval=1h`
  - GET `/api/auto-trader/strategies/presets`

Notes:
- The manager persists profiles, runtime, events, and receipts in SQLite (see docs/SINGLE_SOURCE_OF_TRUTH.md for table names).
- Receipt alerts are emitted via `alerts_router_service` with CSV/PNG links; use Discord to monitor live activity.
- WebSocket updates: the backend emits `auto_trader_event` and `auto_trader_receipts` on `auto_trader:<service_id>` channels; the React panel subscribes for live updates.

## Frontend Integration

The ServicesDashboard.js component automatically uses these endpoints:

```javascript
// Health monitoring
const healthData = await orchestratorApi.get('/api/services/manage/health');

// Service control
const startResult = await orchestratorApi.post('/api/services/manage/control/price_alert_service/start');

// Configuration management
const config = await orchestratorApi.get('/api/services/config/price_alert_service');
```

## Troubleshooting Common Issues

### Service Won't Start
1. Check dependencies: `curl http://localhost:5001/api/services/manage/diagnostics/service_name`
2. Validate configuration: `curl -X POST http://localhost:5001/api/services/config/service_name/validate`
3. Check logs for errors
4. Try auto-heal: `curl -X POST http://localhost:5001/api/services/manage/auto-heal`

### Service Shows as Degraded
1. Check health score details
2. Verify all dependencies are healthy
3. Check if metrics are being collected
4. Consider restarting the service

### Configuration Issues
1. Use validation endpoint before applying changes
2. Check environment variables are set correctly
3. Verify database connectivity for database-backed configs
4. Use configuration history to rollback if needed

## API Response Examples

### Health Check Response
```json
{
  "success": true,
  "health": {
    "name": "price_alert_service",
    "status": "healthy",
    "health_score": 85,
    "last_check": "2025-01-15T21:05:00Z",
    "diagnostics": {
      "running": true,
      "health_check": {"available": true, "result": "ok"},
      "dependencies": {"total": 1, "healthy": 1, "unhealthy": 0},
      "instance_type": "PriceAlertService"
    },
    "metrics": {
      "alerts_sent": 42,
      "last_alert": "2025-01-15T20:30:00Z"
    },
    "recommendations": []
  }
}
```

### Service Control Response
```json
{
  "success": true,
  "message": "Service started",
  "action": "started",
  "result": "Service initialized successfully"
}
```

### Configuration Response
```json
{
  "success": true,
  "service_name": "price_alert_service",
  "source": "database",
  "config": {
    "PRICE_ALERT_INTERVAL_SECONDS": 60,
    "ENABLE_PRICE_ALERT_SERVICE": true,
    "DISCORD_ALERT_CHANNEL_ID": "123456789"
  },
  "metadata": {
    "config_keys": ["PRICE_ALERT_INTERVAL_SECONDS", "DISCORD_ALERT_CHANNEL_ID"],
    "last_updated": "2025-01-15T20:45:00Z",
    "validation_errors": []
  }
}
```

This comprehensive service management system provides full visibility and control over all Bittensor services with automated health monitoring, configuration management, and recovery capabilities.
