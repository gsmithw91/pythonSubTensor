# Bittensor Services Architecture

This document provides comprehensive documentation for the services layer of the Bittensor multi-agent system.

## 📁 Services Organization

The services folder is organized into the following categories:

### 🚨 Alert Services (`/alerts/`)
Comprehensive alert and monitoring system with multiple specialized services:

- **`alert_service.py`** - Core alert service with monitoring and notification capabilities
- **`alert_tier_manager.py`** - Alert escalation and tier management system
- **`alerts_router_service.py`** - Routes alerts to different channels (Discord, email, Slack)
- **`all_subnets_alert_service.py`** - Monitors all subnets for performance alerts
- **`five_minute_alert_service.py`** - Short-interval alert monitoring
- **`multi_timeframe_alert_manager.py`** - Multi-timeframe alert coordination
- **`portfolio_risk_alert_service.py`** - Portfolio risk monitoring and alerts
- **`price_alert_service.py`** - Price-based alert system
- **`rebalance_alert_service.py`** - Rebalancing opportunity alerts
- **`strategy_alert_handler.py`** - Strategy-based alert handling

### 🤖 Discord Services (`/discord/`)
Discord bot integration with modular architecture:

- **`discord_bot_service_enhanced.py`** - Enhanced modular Discord bot service (primary)
- **`discord_bot_service.py`** - Legacy Discord bot service
- **`discord_bot_config.py`** - Configuration management for Discord bot
- **`discord_chat_handler.py`** - Chat message processing and orchestrator communication
- **`discord_slash_handlers.py`** - Comprehensive slash command handlers
- **`discord_thread_manager.py`** - Thread creation and session management
- **`discord_trading_commands.py`** - AI-powered trading advice commands

### 📢 Notification Services (`/notify/`)
External notification integrations:

- **`email_notifier.py`** - SMTP email notification service
- **`notifiers.py`** - Base notification interfaces
- **`slack_notifier.py`** - Slack webhook notification service

### 📊 Data Services (Root Level)
Core data processing and monitoring services:

- **`anomaly_detector_service.py`** - Z-score based anomaly detection
- **`backtest_scheduler_service.py`** - Automated backtesting scheduler
- **`generic_db_service.py`** - Generic database operations service
- **`minute_spike_service.py`** - Minute-level price spike detection
- **`ohlc_db_service.py`** - OHLC data database operations
- **`ohlc_minute_service.py`** - Minute-level OHLC data collection
- **`price_snapshot_service.py`** - Price snapshot collection service
- **`rebalance_execution_service.py`** - Portfolio rebalancing execution
- **`retry_processor.py`** - Retry logic for failed operations
- **`subnet_docs_service.py`** - Subnet documentation discovery and management

## 🏗️ Service Architecture Patterns

### Base Service Pattern (Standardized)
Most services now expose a standardized, non-breaking BaseService-style interface for consistent health/metrics reporting across the system. This is additive to existing behavior and lifecycle methods.

```python
class ServiceName:
    # Standardized metadata
    name: str = "service_name"
    version: str = "0.1.0"

    def status(self) -> dict:
        """Concise operational state used by /api/health."""
        ...

    def health_check(self) -> dict:
        """{status: ok|degraded|error, details: {...}}"""
        ...

    def get_metrics(self) -> dict:
        """Key numeric counters/state used by /api/metrics."""
        ...

    # Existing lifecycle (when applicable) remains unchanged
    def start(self) -> bool: ...
    def stop(self) -> None: ...
    def _loop(self) -> None: ...
```

### Alert Services Pattern
Alert services typically include:
- Configurable intervals and thresholds
- Multi-channel notification support
- Cooldown and rate limiting
- Tier-based escalation

### Discord Services Pattern
Discord services feature:
- Modular command handlers
- Thread-based session management
- Orchestrator integration
- Rich embed formatting

## 🔧 Service Dependencies

### Core Dependencies
- **Logging**: All services use centralized logging via `config.logging_config`
- **Database**: Services use `generic_db_service` for data persistence
- **Configuration**: Environment-based configuration management

### Inter-Service Dependencies
```
AlertsRouterService
├── DiscordBotService (notifications)
├── EmailNotifier (email alerts)
└── SlackNotifier (Slack alerts)

DiscordBotService
├── OrchestatorAgent (AI commands)
├── AlertServices (alert notifications)
└── ThreadManager (session management)

DataServices
├── GenericDBService (persistence)
├── AlertServices (monitoring)
└── RetryProcessor (reliability)
```

## 🚀 Service Lifecycle Management

### Startup Sequence
1. **Core Services**: Database, logging, configuration
2. **Data Services**: OHLC, price snapshots, subnet docs
3. **Alert Services**: Monitoring and notification services
4. **Discord Services**: Bot and command handlers

### Shutdown Sequence
Services are stopped in reverse order with graceful shutdown handling.

## 📈 Performance Considerations

### Threading Model
- Each service runs in its own daemon thread
- Services use `threading.Event` for graceful shutdown
- Thread-safe operations for shared resources

### Resource Management
- Configurable intervals to manage CPU usage
- Rate limiting for external API calls
- Connection pooling for database operations

## 🔍 Monitoring and Observability

### Logging Standards
- Structured logging with service tags
- Configurable log levels per service
- Centralized log aggregation

### Health Checks & Metrics
- System-wide aggregation via `/api/health` and `/api/metrics`
- Each service implements `status()`, `health_check()`, and `get_metrics()`
- Uniform reporting improves observability and frontend integration

## 🛠️ Configuration Management

### Environment Variables
Services are configured via environment variables with sensible defaults. Below is a (non-exhaustive) list of updated or newly relevant keys:

```bash
# Alert Configuration
ALERTS_ROUTER_COOLDOWN=300
PORTFOLIO_RISK_INTERVAL_SECONDS=900
ANOMALY_INTERVAL_SECONDS=900

# Discord Configuration
DISCORD_TOKEN=your_bot_token
DISCORD_CHANNEL_ID=channel_id

# Notification Configuration
SLACK_WEBHOOK_URL=webhook_url
EMAIL_SMTP_HOST=smtp_host
EMAIL_SMTP_PORT=587
EMAIL_SMTP_USER=username
EMAIL_SMTP_PASS=password

# Price Snapshot Service (optional background loop)
ENABLE_PRICE_SNAPSHOT_SERVICE=0
PRICE_SNAPSHOT_INTERVAL_SECONDS=900
PRICE_SNAPSHOT_DISCORD_NOTIFY=0

# Discord Bot
ENABLE_DISCORD_BOT=1
DISCORD_BOT_TOKEN=your_bot_token
DISCORD_TOKEN=your_bot_token  # legacy name still accepted
```

### Service-Specific Configuration
Each service accepts configuration parameters during initialization, allowing for flexible deployment scenarios.

## 🔄 Service Integration Points

### Orchestrator Integration
- Discord services integrate with the orchestrator for AI-powered commands
- Alert services can trigger orchestrator workflows
- Data services provide input for orchestrator decision-making

### Agent Communication
- Services communicate with agents via the orchestrator
- Standardized JSON message formats
- Asynchronous message processing

## 📚 Development Guidelines

### Adding New Services
1. Follow the base service pattern
2. Implement proper logging and error handling
3. Add configuration via environment variables
4. Include comprehensive docstrings
5. Add service to appropriate `__init__.py`

### Service Testing
- Unit tests for service logic
- Integration tests for service interactions
- Mock external dependencies
- Test graceful shutdown behavior

## 🔐 Security Considerations

### API Keys and Secrets
- Store sensitive configuration in environment variables
- Use secure communication protocols
- Implement proper authentication for external services

### Rate Limiting
- Implement rate limiting for external API calls
- Use exponential backoff for retries
- Monitor and alert on rate limit violations

---

*This documentation is maintained alongside the services codebase. For specific implementation details, refer to individual service files and their docstrings.*

## 🆕 Notable Recent Changes
- Standardized BaseService interface: `name`, `version`, `status()`, `health_check()`, `get_metrics()` added to core/data/alerts/notify/discord/execution services.
- `discord_bot_service_enhanced.py`: added `bot` property and backward-compatible alias `DiscordBotService = EnhancedDiscordBotService`.

### Discord Conversation Logging

- Structured conversation logs are emitted to `logs/discord_conversation.log` (JSON format).
- Configure via environment variables:
  - `DISCORD_CONVO_LOG_FILE` (default: `logs/discord_conversation.log`)
  - `DISCORD_CONVO_LOG_LEVEL` (default: `INFO`)
  - `DISCORD_CONVERSATION_LOG_ENABLED` (default: `true`)
  - `DISCORD_CONVERSATION_LOG_TO_CHANNEL` (default: `false`)
  - `DISCORD_CONVERSATION_LOG_TRUNCATE_CHARS` (default: `800`)
- Events captured:
  - `inbound` (user -> bot), `outbound` (bot -> user), `blocked` (rejected by policy), `error` (processing errors)
- Fields include: `user_id`, `username`, `guild_id`, `channel_id`, `session_id`, `is_admin`, `is_dm`, `content/response` (truncated), `latency_ms`.
- `email_notifier.py`, `slack_notifier.py`: added `enabled`-aware `status()`/`health_check()`/`get_metrics()`.
- `price_snapshot_service.py`: added `PriceSnapshotService` class wrapper; optional background loop in server via `ENABLE_PRICE_SNAPSHOT_SERVICE`.
- `rebalance_execution_service.py`, `subnet_docs_service.py`, `generic_db_service.py`, `ohlc_db_service.py`, and `execution/retry_processor.py`: now expose standardized health/metrics.
