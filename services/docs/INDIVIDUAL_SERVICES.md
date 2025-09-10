# Individual Service Documentation

This document provides detailed documentation for each service in the Bittensor services architecture.

> Note: Most services implement a standardized BaseService-style interface exposing `status()`, `health_check()`, and `get_metrics()` used by `/api/health` and `/api/metrics`.

## 🚨 Alert Services

### alert_service.py
**Purpose**: Core alert service with monitoring and notification capabilities
**Dependencies**: generic_db_service
**Configuration**: 
- `ALERT_INTERVAL_SECONDS` - Alert checking interval (default: 300)
- `DISCORD_ALERT_CHANNEL_ID` - Discord channel for alerts

**Key Features**:
- Configurable alert thresholds
- Multi-channel notification support
- Alert cooldown and rate limiting
- Historical alert tracking

### alert_tier_manager.py
**Purpose**: Alert escalation and tier management system
**Dependencies**: generic_db_service
**Configuration**: 
- `ALERT_TIER_CONFIG` - Tier configuration settings

**Key Features**:
- Multi-tier alert escalation (15m, 5m, 1m)
- Subnet promotion/demotion between tiers
- Coordinated alert triggering
- Tier-based monitoring intervals

### alerts_router_service.py
**Purpose**: Routes alerts to different channels (Discord, email, Slack)
**Dependencies**: discord_bot_service, email_notifier, slack_notifier
**Configuration**: 
- `ALERTS_ROUTER_COOLDOWN` - Cooldown between alert routing (default: 300)

**Key Features**:
- Multi-channel alert distribution
- Channel-specific formatting
- Delivery confirmation tracking
- Fallback routing on failures

**Monitoring**:
- `status()`: running, cooldown_seconds, per_source_cooldown, quota_limits
- `health_check()`: ok if running else degraded
- `get_metrics()`: sources_tracked (count)

### all_subnets_alert_service.py
**Purpose**: Monitors all subnets for performance alerts
**Dependencies**: generic_db_service
**Configuration**: 
- `ALL_SUBNETS_ALERT_INTERVAL_SECONDS` - Monitoring interval

**Key Features**:
- Comprehensive subnet monitoring
- Performance threshold detection
- Batch alert processing
- Subnet health scoring

**Monitoring**:
- `status()`: running, interval_seconds, last_run_at (if available)
- `health_check()`: ok if running else degraded
- `get_metrics()`: cycles, alerts_sent (implementation-specific)

### five_minute_alert_service.py
**Purpose**: Short-interval alert monitoring (5-minute tier)
**Dependencies**: generic_db_service
**Configuration**: 
- `FIVE_MINUTE_ALERT_INTERVAL_SECONDS` - Alert interval (default: 300)

**Key Features**:
- High-frequency monitoring
- Quick response to market changes
- Integration with tier management
- Real-time alert processing

**Monitoring**:
- `status()`: running, interval_seconds, last_run_at (if available)
- `health_check()`: ok if running else degraded
- `get_metrics()`: cycles, alerts_sent (implementation-specific)

### multi_timeframe_alert_manager.py
**Purpose**: Multi-timeframe alert coordination
**Dependencies**: generic_db_service
**Configuration**: 
- `MULTI_TIMEFRAME_ALERT_CONFIG` - Timeframe configuration

**Key Features**:
- Coordinated 15m/5m/1m monitoring
- Cross-timeframe signal confirmation
- Synchronized alert triggering
- Timeframe-specific thresholds

**Monitoring**:
- `status()`: running, configured_timeframes, last_sync_at (if available)
- `health_check()`: ok if running else degraded
- `get_metrics()`: active_signals, synchronized_triggers (implementation-specific)

### portfolio_risk_alert_service.py
**Purpose**: Portfolio risk monitoring and alerts
**Dependencies**: generic_db_service
**Configuration**: 
- `PORTFOLIO_RISK_INTERVAL_SECONDS` - Risk check interval (default: 900)

**Key Features**:
- Portfolio concentration monitoring
- Risk threshold alerts
- Position size warnings
- Diversification recommendations

**Monitoring**:
- `status()`: running, interval_seconds, last_run_at (if available)
- `health_check()`: ok if running else degraded
- `get_metrics()`: risk_checks, alerts_sent (implementation-specific)

### price_alert_service.py
**Purpose**: Price-based alert system
**Dependencies**: generic_db_service
**Configuration**: 
- `PRICE_ALERT_INTERVAL_SECONDS` - Price check interval

**Key Features**:
- Price change detection
- Percentage-based thresholds
- Volume spike alerts
- Price trend analysis

**Monitoring**:
- `status()`: running, interval_seconds, last_run_at (if available)
- `health_check()`: ok if running else degraded
- `get_metrics()`: price_checks, alerts_sent (implementation-specific)

### rebalance_alert_service.py
**Purpose**: Rebalancing opportunity alerts
**Dependencies**: generic_db_service
**Configuration**: 
- `REBALANCE_ALERT_INTERVAL_SECONDS` - Rebalance check interval

**Key Features**:
- Portfolio drift detection
- Rebalancing recommendations
- Opportunity scoring
- Execution timing suggestions

**Monitoring**:
- `status()`: running, interval_seconds, last_run_at (if available)
- `health_check()`: ok if running else degraded
- `get_metrics()`: drift_checks, recommendations_made, alerts_sent (implementation-specific)

### strategy_alert_handler.py
**Purpose**: Strategy-based alert handling and execution
**Dependencies**: generic_db_service
**Configuration**: 
- `STRATEGY_ALERT_CONFIG` - Strategy execution settings

**Key Features**:
- Automated strategy execution
- Alert-triggered trading
- Execution history tracking
- Risk validation before execution

**Monitoring**:
- `status()`: running, last_action_at (if available)
- `health_check()`: ok if handler active else degraded
- `get_metrics()`: executions_started, executions_succeeded, executions_failed (implementation-specific)

## 🤖 Discord Services

### discord_bot_service_enhanced.py
**Purpose**: Enhanced modular Discord bot with orchestrator integration
**Dependencies**: None (standalone)
**Configuration**: 
- `DISCORD_TOKEN` - Bot authentication token
- `DISCORD_CHANNEL_ID` - Primary channel ID

**Key Features**:
- Modular command architecture
- Orchestrator integration
- Thread-based sessions
- Rich embed formatting

**Monitoring**:
- `status()`: running, ready, guild_count, queue_size, metrics
- `health_check()`: ok if running and bot initialized; degraded if token present but not ready; error otherwise
- `get_metrics()`: command counts, error counts, outbound queue size (implementation-specific)
- Note: Backward-compatible alias `DiscordBotService = EnhancedDiscordBotService` maintained

### discord_bot_config.py
**Purpose**: Configuration management for Discord bot
**Dependencies**: None
**Configuration**: Environment-based configuration loading

**Key Features**:
- Centralized configuration
- Environment variable management
- Default value handling
- Configuration validation

### discord_chat_handler.py
**Purpose**: Chat message processing and orchestrator communication
**Dependencies**: orchestrator_agent
**Configuration**: None

**Key Features**:
- Natural language processing
- Orchestrator command routing
- Context-aware responses
- Session management

### discord_slash_handlers.py
**Purpose**: Comprehensive slash command handlers
**Dependencies**: Various agent services
**Configuration**: None

**Key Features**:
- Slash command registration
- Parameter validation
- Agent integration
- Response formatting

### discord_thread_manager.py
**Purpose**: Thread creation and session management
**Dependencies**: None
**Configuration**: None

**Key Features**:
- Thread lifecycle management
- Session isolation
- User context tracking
- Thread cleanup

### discord_trading_commands.py
**Purpose**: AI-powered trading advice commands
**Dependencies**: orchestrator_agent
**Configuration**: None

**Key Features**:
- Trading command processing
- AI-powered responses
- Market data integration
- Risk warnings

## 📢 Notification Services

### email_notifier.py
**Purpose**: SMTP email notification service
**Dependencies**: None
**Configuration**: 
- `EMAIL_SMTP_HOST` - SMTP server host
- `EMAIL_SMTP_PORT` - SMTP server port
- `EMAIL_USERNAME` - SMTP username
- `EMAIL_PASSWORD` - SMTP password

**Key Features**:
- HTML email formatting
- Attachment support
- SMTP authentication
- Delivery confirmation

**Monitoring**:
- `status()`: enabled/configured flags
- `health_check()`: ok if configured; degraded if partially configured; error on fatal misconfig
- `get_metrics()`: sent_count, error_count (implementation-specific)

### slack_notifier.py
**Purpose**: Slack webhook notification service
**Dependencies**: None
**Configuration**: 
- `SLACK_WEBHOOK_URL` - Slack webhook URL

**Key Features**:
- Webhook-based messaging
- Rich message formatting
- Channel targeting
- Error handling

**Monitoring**:
- `status()`: enabled if webhook configured
- `health_check()`: ok if webhook present; degraded otherwise
- `get_metrics()`: sent_count, error_count (implementation-specific)

### notifiers.py
**Purpose**: Base notification interfaces
**Dependencies**: None
**Configuration**: None

**Key Features**:
- Abstract notification interface
- Common notification patterns
- Error handling standards
- Extensibility framework

## 🏗️ Core Services

### generic_db_service.py
**Purpose**: Generic database operations and connection management
**Dependencies**: None
**Configuration**: 
- `GENERIC_DB_PATH` - Database file path

**Key Features**:
- SQLite database abstraction
- Connection pooling
- Query execution
- Transaction management
- Schema management

**Monitoring**:
- `status()`: db_path, table_count
- `health_check()`: ok if list_tables works
- `get_metrics()`: table_count

### retry_processor.py (in execution/)
**Purpose**: Retry logic processor for failed operations
**Dependencies**: None
**Configuration**: 
- `RETRY_PROCESSOR_CONFIG` - Retry configuration

**Key Features**:
- Exponential backoff
- Configurable retry attempts
- Error classification
- Success/failure tracking

**Monitoring**:
- `status()`: see `get_status()` (is_running, uptime_seconds, pending_retries, statistics, api_stats)
- `health_check()`: ok if is_running else degraded
- `get_metrics()`: total_processed, successful_retries, failed_retries, expired_requests, pending_retries

## 📊 Data Services

### ohlc_db_service.py
**Purpose**: OHLC data database operations and management
**Dependencies**: generic_db_service
**Configuration**: 
- `OHLC_DB_PATH` - OHLC database path

**Key Features**:
- OHLC data storage
- Time-series queries
- Data aggregation
- Historical data management

**Monitoring**:
- `status()`: db_path, available_intervals (best-effort probe)
- `health_check()`: ok if status returns
- `get_metrics()`: available_intervals_count

### price_snapshot_service.py
**Purpose**: Price snapshot collection and storage
**Dependencies**: generic_db_service
**Configuration**: 
- `PRICE_SNAPSHOT_INTERVAL_SECONDS` - Snapshot interval

**Key Features**:
- Real-time price capture
- Snapshot storage
- Historical comparison
- Market metrics calculation

**Monitoring**:
- `status()`: last_run_ts, last_rows, last_confidence, metrics_file, db_path
- `health_check()`: degraded before first run; ok after a successful run
- `get_metrics()`: last_rows, last_latency_ms, confidence
- Server optional background loop controllable via `ENABLE_PRICE_SNAPSHOT_SERVICE`

### subnet_docs_service.py
**Purpose**: Subnet documentation discovery and management
**Dependencies**: None
**Configuration**: 
- `SUBNET_DOCS_PATH` - Documentation path

**Key Features**:
- Documentation discovery
- Content indexing
- Search capabilities
- Version tracking

**Monitoring**:
- `status()`: running, last_updated
- `health_check()`: ok (degraded if disabled semantics preferred)
- `get_metrics()`: heartbeat=1 (MVP)

## 📈 Monitoring Services

### anomaly_detector_service.py
**Purpose**: Statistical anomaly detection for market data
**Dependencies**: generic_db_service
**Configuration**: 
- `ANOMALY_INTERVAL_SECONDS` - Detection interval (default: 900)

**Key Features**:
- Z-score anomaly detection
- Statistical analysis
- Threshold configuration
- Alert integration

**Monitoring**:
- `status()`, `health_check()`, `get_metrics()` patterns consistent with BaseService

### minute_spike_service.py
**Purpose**: Minute-level price spike detection and collection
**Dependencies**: generic_db_service
**Configuration**: 
- `MINUTE_SPIKE_INTERVAL_SECONDS` - Collection interval (default: 300)
- `MINUTE_SPIKE_HOURS_FROM_END` - Historical hours to analyze (default: 2)

**Key Features**:
- Real-time spike detection
- Minute-level granularity
- Hot subnet identification
- Performance metrics

**Monitoring**:
- `status()`, `health_check()`, `get_metrics()` patterns consistent with BaseService

### ohlc_minute_service.py
**Purpose**: Real-time OHLC data collection and monitoring
**Dependencies**: ohlc_db_service
**Configuration**: 
- `OHLC_MINUTE_INTERVAL_SECONDS` - Collection interval

**Key Features**:
- Real-time OHLC collection
- Data validation
- Storage management
- Performance monitoring

**Monitoring**:
- `status()`, `health_check()`, `get_metrics()` patterns consistent with BaseService

## ⚡ Execution Services

### rebalance_execution_service.py
**Purpose**: Portfolio rebalancing execution and management
**Dependencies**: generic_db_service
**Configuration**: 
- `REBALANCE_EXECUTION_CONFIG` - Execution settings

**Key Features**:
- Automated rebalancing
- Risk validation
- Execution tracking
- Performance analysis

**Monitoring**:
- `status()`: running, interval_seconds, stats
- `health_check()`: ok if running else degraded
- `get_metrics()`: cycles, executed_last_cycle

## 🧪 Testing Services

### backtest_scheduler_service.py
**Purpose**: Automated backtesting scheduler and execution
**Dependencies**: generic_db_service
**Configuration**: 
- `BACKTEST_SCHEDULER_CONFIG` - Scheduler settings

**Key Features**:
- Scheduled backtesting
- Strategy validation
- Performance metrics
- Historical analysis

**Monitoring**:
- `status()`, `health_check()`, `get_metrics()` patterns consistent with BaseService

## 🔧 Service Integration Patterns

### Common Service Interface
All services implement a common interface:
```python
class ServiceInterface:
    def start(self) -> bool
    def stop(self) -> None
    def is_running(self) -> bool
    def get_status(self) -> Dict[str, Any]
```

### Configuration Pattern
Services use environment-based configuration:
```python
def __init__(self):
    self.config = {
        'interval': int(os.getenv('SERVICE_INTERVAL_SECONDS', '300')),
        'enabled': os.getenv('SERVICE_ENABLED', 'true').lower() == 'true'
    }
```

### Logging Pattern
All services use structured logging:
```python
from config.logging_config import get_logger
logger = get_logger("service_name", extra={"service": "service_name"})
```

### Error Handling Pattern
Services implement graceful error handling:
```python
try:
    # Service operation
    pass
except Exception as e:
    logger.error(f"Service error: {e}")
    self.status = ServiceStatus.ERROR
    self.error_message = str(e)
```

---

*This documentation provides comprehensive details for all services in the Bittensor architecture. For implementation details, refer to individual service files and their docstrings.*
