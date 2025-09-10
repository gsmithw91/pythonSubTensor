# Service Architecture & Implementation Status

## 🎯 Current Implementation Status

### ✅ Completed Service Categories
1. **Alert Services** (11 services) - Fully organized in `/alerts/` subfolder
2. **Discord Services** (7 services) - Fully organized in `/discord/` subfolder  
3. **Notification Services** (3 services) - Fully organized in `/notify/` subfolder
4. **Core Services** (2 services) - Organized in `/core/` subfolder
5. **Data Services** (4 services) - Organized in `/data/` subfolder
6. **Monitoring Services** (3 services) - Organized in `/monitoring/` subfolder
7. **Execution Services** (2 services) - Organized in `/execution/` subfolder
8. **Testing Services** (1 service) - Organized in `/testing/` subfolder

### Service Registry Integration
- **Service Registry**: Centralized registry with 22+ services catalogued
- **Dependency Management**: Automatic dependency resolution and startup ordering
- **Status & Metrics**: Standardized `status()`, `health_check()`, `get_metrics()` across services
- **API Integration**: Comprehensive API endpoint mapping for server integration

## 🏗️ Current Service Organization Structure

```
services/
├── alerts/           # ✅ Alert and notification services (11 services)
│   ├── alert_service.py
│   ├── alert_tier_manager.py
│   ├── alerts_router_service.py
│   ├── all_subnets_alert_service.py
│   ├── five_minute_alert_service.py
│   ├── multi_timeframe_alert_manager.py
│   ├── portfolio_risk_alert_service.py
│   ├── price_alert_service.py
│   ├── rebalance_alert_service.py
│   └── strategy_alert_handler.py
├── discord/          # ✅ Discord bot integration (7 services)
│   ├── discord_bot_config.py
│   ├── discord_bot_service.py
│   ├── discord_bot_service_enhanced.py
│   ├── discord_chat_handler.py
│   ├── discord_slash_handlers.py
│   ├── discord_thread_manager.py
│   └── discord_trading_commands.py
├── notify/           # ✅ External notifications (3 services)
│   ├── email_notifier.py
│   ├── notifiers.py
│   └── slack_notifier.py
├── core/             # ✅ Core infrastructure (2 services)
│   ├── generic_db_service.py
│   └── retry_processor.py
├── data/             # ✅ Data collection and storage (4 services)
│   ├── ohlc_db_service.py
│   ├── price_snapshot_service.py   # now also exposes PriceSnapshotService wrapper
│   └── subnet_docs_service.py
├── monitoring/       # ✅ Monitoring and analysis (3 services)
│   ├── anomaly_detector_service.py
│   ├── minute_spike_service.py
│   └── ohlc_minute_service.py
├── execution/        # ✅ Trading and execution (2 services)
│   ├── rebalance_execution_service.py
│   └── retry_processor.py
├── testing/          # ✅ Testing and validation (1 service)
│   └── backtest_scheduler_service.py
├── docs/             # ✅ Comprehensive documentation
│   ├── README.md
│   ├── SERVICE_ARCHITECTURE.md
│   └── MIGRATION_GUIDE.md
├── service_registry.py  # ✅ Centralized service registry
└── __init__.py       # ✅ Package initialization with backward compatibility
```

## 📋 Migration Benefits

### Improved Organization
- **Logical Grouping**: Services grouped by function and responsibility
- **Clear Separation**: Core infrastructure vs business logic vs data handling
- **Scalability**: Easy to add new services in appropriate categories

### Enhanced Maintainability
- **Reduced Cognitive Load**: Developers can focus on specific service categories
- **Clear Dependencies**: Service relationships become more apparent
- **Easier Testing**: Category-based test organization

### Better Documentation
- **Category-Specific Docs**: Each folder can have focused documentation
- **Service Discovery**: Easier to find relevant services
- **Onboarding**: New developers can understand architecture faster

## 🔄 Migration Strategy

### Phase 1: Create New Folder Structure
1. Create new subfolders: `core/`, `data/`, `monitoring/`, `execution/`
2. Add `__init__.py` files with proper imports
3. Update documentation

### Phase 2: Move Services (Non-Breaking)
1. Copy services to new locations
2. Update imports in new `__init__.py` files
3. Maintain backward compatibility in root level

### Phase 3: Update Imports (Breaking Changes)
1. Update all import statements across codebase
2. Remove old service files from root
3. Update service registration in main application

### Phase 4: Validation
1. Test all service functionality
2. Verify import paths
3. Update deployment scripts if needed

## 🔧 Implementation Considerations

### Import Compatibility
- Maintain backward compatibility during migration
- Use `__init__.py` files to expose services at package level
- Gradual migration to avoid breaking existing code
- Discord bot maintains alias `DiscordBotService = EnhancedDiscordBotService` for legacy imports

### Service Dependencies
- Map current inter-service dependencies
- Ensure new structure doesn't break dependency chains
- Update service discovery mechanisms

### Configuration Updates
- Update any hardcoded service paths
- Modify service registration in main application
- Update environment variable documentation
- Optional background loop for Price Snapshot Service (`ENABLE_PRICE_SNAPSHOT_SERVICE`)

## 📊 Service Categorization Rationale

### Core Services
**Purpose**: Fundamental infrastructure services used by other services
- `generic_db_service.py` - Database abstraction layer
- `retry_processor.py` - Retry logic infrastructure

### Data Services  
**Purpose**: Data collection, storage, and retrieval
- `ohlc_db_service.py` - OHLC data persistence
- `ohlc_minute_service.py` - Real-time OHLC collection
- `price_snapshot_service.py` - Price data snapshots
- `subnet_docs_service.py` - Documentation discovery

### Monitoring Services
**Purpose**: System monitoring, anomaly detection, and health checks
- `anomaly_detector_service.py` - Statistical anomaly detection
- `minute_spike_service.py` - Real-time spike detection
- `ohlc_minute_service.py` - Real-time OHLC collection

### Execution Services
**Purpose**: Trading execution, rebalancing, and strategy execution
- `rebalance_execution_service.py` - Portfolio rebalancing
- `backtest_scheduler_service.py` - Strategy backtesting

## 🧩 Health and Metrics Aggregation

- All services implement `status()`, `health_check()`, and `get_metrics()`.
- The server aggregates these into `/api/health` (overall statuses and details) and `/api/metrics` (numeric metrics per service).
- Additional service-specific metrics endpoints are available, e.g., `/api/metrics/price-snapshot` when the snapshot loop is enabled.

## 🎯 Success Metrics

### Organization Metrics
- ✅ All services properly categorized
- ✅ Clear folder structure with logical grouping
- ✅ Comprehensive documentation per category

### Technical Metrics
- ✅ No broken imports after migration
- ✅ All services start successfully
- ✅ Backward compatibility maintained during transition

### Developer Experience Metrics
- ✅ Reduced time to find relevant services
- ✅ Clearer service relationships
- ✅ Easier onboarding for new developers

---

*This architecture plan provides a roadmap for organizing the services folder while maintaining system functionality and improving developer experience.*
