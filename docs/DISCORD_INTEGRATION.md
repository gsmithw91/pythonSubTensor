# Discord Bot Security & Portfolio Rebalancing Integration

## 🚀 Overview

This document describes the secure Discord bot integration with the Bittensor trading system, featuring multi-tiered security, portfolio rebalancing workflows, and orchestrator agent coordination.

## 🏗️ Architecture

```
Discord User → Security Manager → Portfolio Commands → Orchestrator Agent → Trading Agents → Execution
```

### Core Components

1. **Discord Security Manager** (`discord_security_manager.py`)
   - Multi-tiered authentication system
   - Session management and tracking
   - Command authorization control

2. **Portfolio Rebalance Commands** (`discord_portfolio_commands.py`) 
   - Secure portfolio management via Discord
   - Strategy generation and execution workflows
   - Integration with orchestrator agent

3. **Admin Management Commands** (`discord_admin_commands.py`)
   - User registration and permission management
   - Security monitoring and maintenance

## 🔐 Security Levels

### 1. PUBLIC (`public`)
- **Access**: Anyone can use
- **Commands**: `help`, `info`, `market_status`
- **No registration required**

### 2. AUTHENTICATED (`auth`)
- **Access**: Requires user registration
- **Commands**: `portfolio_status`, `request_rebalance`, `trading_advice`
- **Registration**: Use `/register` command

### 3. TRADING (`trading`)
- **Access**: Requires admin authorization
- **Commands**: `execute_rebalance`, portfolio execution
- **Features**: Secure trading sessions, execution tracking

### 4. ADMIN (`admin`) 
- **Access**: System administrators only
- **Commands**: User management, system controls
- **Features**: Full security dashboard access

### 5. CRITICAL (`critical`)
- **Access**: Multi-factor confirmation required
- **Commands**: System shutdown, data deletion
- **Features**: Time-limited confirmation system

## 📋 User Workflow Examples

### Basic User Registration

```
1. User: /register
2. Bot: ✅ Registration successful! You now have authenticated access.
3. User can now use: /portfolio_status, /request_rebalance, /trading_advice
```

### Portfolio Rebalancing Workflow

```
1. User: /request_rebalance strategy_type:balanced risk_level:medium
2. Bot: 🎯 Balanced Rebalancing Strategy
   - Generates AI-powered strategy via orchestrator
   - Provides strategy ID for execution
   - Shows risk assessment and recommendations

3. Admin grants trading access via: /admin_register_user @user trading

4. User: /execute_rebalance session_id:rebalance_123456
5. Bot: ✅ Rebalancing Executed
   - Executes via orchestrator → agents → btcli commands
   - Provides execution confirmation and results
```

### Admin User Management

```
1. Admin: /admin_register_user @username trading
2. Bot: ✅ User registered with trading authorization

3. Admin: /admin_list_users  
4. Bot: 👥 Shows all registered users by security level

5. Admin: /admin_security_status
6. Bot: 🔐 Security dashboard with metrics and health
```

## 🤖 Orchestrator Integration

### Strategy Generation Flow

```python
# Discord command triggers orchestrator workflow
rebalance_query = f"""
Generate a {strategy_type} portfolio rebalancing strategy with {risk_level} risk tolerance.
Target amount: {target_amount} TAO

Please:
1. Analyze current portfolio performance  
2. Identify optimization opportunities
3. Generate specific rebalancing recommendations
4. Provide risk assessment and execution plan
"""

# Orchestrator coordinates multiple agents:
# 1. subnet_data_agent - Fetch current market data
# 2. analysis_agent - Analyze portfolio and opportunities  
# 3. strategy_agent - Generate rebalancing strategy
# 4. decision_agent - Convert to executable actions
```

### Execution Flow

```python
# Discord execution command triggers orchestrator
execution_query = f"""
Execute the portfolio rebalancing strategy from session {session_id}.

Please:
1. Validate current portfolio state
2. Execute the recommended rebalancing actions  
3. Provide execution confirmation and results
4. Update portfolio tracking
"""

# Orchestrator executes via:
# 1. stake_agent - Execute btcli stake/unstake commands
# 2. Real-time validation and confirmation
# 3. Portfolio tracking updates
```

## 📈 Automated Trader (DM‑only controls + Alerts)

New DM commands for the automated trader manager. These are DM‑only for safety and signal clarity; alerts are posted to the configured alert channel.

### DM Commands
- `/auto_list` — list your automated trader instances
- `/auto_create` — create a new instance (strategies, dry_run, interval, max TAO/cycle, execution_mode)
- `/auto_select` — select an instance for subsequent commands
- `/auto_status` — show selected instance status
- `/auto_start` / `/auto_stop` / `/auto_run` — control/start a cycle/run now
- `/auto_config` — adjust config (strategies, dry_run, execution_mode, budget)
- `/auto_reason` — last strategy reasoning (when available)
- `/auto_insight` — agent‑driven summary for last cycle
- `/auto_propose text:"…"` — propose a config from natural language (review + confirm with `/auto_create`)

### Alerts
- On executed trades (live/paper), the system emits a succinct alert to the alert channel with:
  - Subnet ID, side, TAO amount, price, mode
  - Links to CSV/PNG export for the instance (PnL bars/equity)

### Example: Create Arbitrage (Dry‑run → Live)
```
/auto_create service_id: arb01 strategies: arbitrage dry_run: true interval_seconds: 300 max_tao_per_cycle: 0.25 execution_mode: dry
/auto_select service_id: arb01
/auto_start
/auto_run
```
Flip to live (guarded):
```
/auto_config execution_mode: live
/auto_status
```
Set `live_enabled` and `budget_tao` via REST or React panel for additional safety.

## 🛡️ Security Features

### Session Management
- **Trading Sessions**: Time-limited secure sessions for portfolio operations
- **Confirmation System**: Multi-step confirmation for critical operations
- **Session Cleanup**: Automatic expired session cleanup

### Authentication Controls
- **User Registration**: Controlled registration process
- **Permission Levels**: Granular security level assignments
- **Admin Oversight**: Full administrative control over user permissions

### Audit Trail
- **Security Events**: All authentication attempts logged
- **Command Tracking**: Complete command execution history
- **Performance Metrics**: Success/failure rates and security metrics

## 📊 Available Commands

### User Commands

| Command | Security Level | Description |
|---------|---------------|-------------|
| `/register` | Public | Register for authenticated access |
| `/portfolio_status` | Authenticated | View current portfolio |
| `/request_rebalance` | Authenticated | Generate rebalancing strategy |
| `/execute_rebalance` | Trading | Execute generated strategy |
| `/my_strategies` | Authenticated | View your strategies |
| `/security_status` | Public | View your permissions |

### Admin Commands

| Command | Security Level | Description |
|---------|---------------|-------------|
| `/admin_register_user` | Admin | Register user with security level |
| `/admin_list_users` | Admin | List all registered users |
| `/admin_revoke_user` | Admin | Modify or revoke user permissions |
| `/admin_security_status` | Admin | View security dashboard |
| `/admin_cleanup_sessions` | Admin | Clean expired sessions |

## 🔧 Configuration

### Environment Variables

```bash
# Discord Bot Configuration
DISCORD_BOT_TOKEN=your_bot_token_here
DISCORD_ADMIN_USER_IDS=123456789,987654321  # Comma-separated Discord user IDs

# Security Settings
SECURITY_SESSION_TIMEOUT_MINUTES=60
SECURITY_LARGE_TRADE_THRESHOLD_TAO=1.0
SECURITY_REQUIRE_2FA_FOR_TRADING=true
```

### Security Configuration File

The system creates `data/security/discord_security.json` with:

```json
{
  "admin_users": ["123456789"],
  "authorized_users": ["987654321"], 
  "trading_users": ["456789123"],
  "banned_users": [],
  "security_settings": {
    "require_2fa_for_trading": true,
    "max_failed_attempts": 3,
    "session_timeout_minutes": 60,
    "require_confirmation_for_large_trades": true,
    "large_trade_threshold_tao": 1.0
  },
  "command_permissions": {
    "public": ["help", "info", "market_status"],
    "auth": ["portfolio_advice", "trading_advice"],
    "admin": ["service_status", "logs", "config"],
    "trading": ["rebalance_portfolio", "execute_strategy"],
    "critical": ["system_shutdown", "delete_data"]
  }
}
```

## 🚀 Deployment Steps

### 1. Update Server Configuration

The enhanced Discord bot service is automatically integrated into `server/app_enhanced.py`:

```python
# Discord service now includes:
# - Security manager
# - Portfolio rebalance commands  
# - Admin management commands
# - Orchestrator integration
```

### 2. Start the Backend

```bash
# Start the enhanced backend with Discord integration
./start_backend.sh

# Verify Discord service status
curl http://localhost:5001/api/health
```

### 3. Configure Discord Bot

1. Set your Discord bot token in environment variables
2. Add admin user IDs to `DISCORD_ADMIN_USER_IDS`
3. Invite bot to your Discord server with appropriate permissions

### 4. Register Initial Users

```
# Admin registers themselves (if not in DISCORD_ADMIN_USER_IDS)
/admin_register_user @admin_username admin

# Register trading users
/admin_register_user @trader_username trading

# Users self-register for basic access
/register
```

## 🔍 Monitoring & Maintenance

### Security Dashboard

Admins can monitor system security via `/admin_security_status`:
- User statistics and permissions
- Active trading sessions
- Security metrics (auth success/failures)
- System health indicators

### Session Management

- **Automatic Cleanup**: Expired sessions cleaned automatically
- **Manual Cleanup**: Admins can trigger `/admin_cleanup_sessions`
- **Session Tracking**: All trading sessions logged and tracked

### Audit Logs

All security events are logged with structured data:
- Authentication attempts (success/failure)
- Command executions with user context
- Trading operations with full audit trail
- Administrative actions

## 🎯 Example Use Cases

### 1. Casual Portfolio Monitoring
```
User → /register → /portfolio_status
Result: View current TAO holdings and staking positions
```

### 2. Strategy Generation
```
User → /request_rebalance → AI generates rebalancing strategy
Result: Detailed strategy with risk assessment, ready for admin review
```

### 3. Authorized Trading Execution  
```
Admin authorizes user → User executes strategy → Real btcli commands
Result: Actual portfolio rebalancing with full confirmation and tracking
```

### 4. Administrative Oversight
```
Admin → /admin_security_status → Monitor all user activity and system health
Result: Complete visibility into bot security and usage patterns
```

## ⚠️ Important Security Notes

1. **Admin Authorization Required**: Trading permissions must be granted by admins
2. **Session Management**: Trading sessions have time limits for security
3. **Audit Trail**: All operations are logged for compliance and debugging
4. **Confirmation System**: Large trades and critical operations require confirmation
5. **Rate Limiting**: Built-in protection against spam and abuse

## 🔮 Future Enhancements

- **Multi-Factor Authentication**: Integration with external 2FA systems
- **Role-Based Permissions**: More granular permission systems
- **Automated Risk Controls**: Dynamic risk assessment and prevention
- **Integration APIs**: REST endpoints for external system integration
- **Advanced Analytics**: Comprehensive user behavior and security analytics

This secure Discord integration provides enterprise-grade security controls while maintaining ease of use for portfolio management and trading operations through your Bittensor system.
