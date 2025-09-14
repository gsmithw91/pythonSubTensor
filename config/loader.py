import os
from typing import Any, Dict

import yaml


def _load_yaml(path: str) -> Dict[str, Any]:
    """Load YAML from absolute or project-relative path.

    If the provided path is relative and not found from the current working
    directory, also try resolving it relative to the repository root based on
    this file's location.
    """
    candidate = path
    if not os.path.isabs(candidate) and not os.path.exists(candidate):
        try:
            from pathlib import Path
            repo_root = Path(__file__).resolve().parent.parent  # .../config -> repo root
            alt = repo_root / candidate
            candidate = str(alt)
        except Exception:
            pass
    if not os.path.exists(candidate):
        return {}
    with open(candidate, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _override_with_env(config: Dict[str, Any]) -> Dict[str, Any]:
    """Override select keys from environment variables for backward compatibility.

    This preserves current behavior while allowing migration away from .env.
    Only known mappings are applied.
    """
    mapping = {
        # server
        "server.host": "FLASK_HOST",
        "server.debug": "FLASK_DEBUG",
        # logging
        "logging.level": "LOG_LEVEL",
        "logging.format": "LOG_FORMAT",
        "logging.file": "LOG_FILE",
        "logging.module_levels": "LOG_MODULE_LEVELS",
        "logging.sqla_echo": "LOG_SQLA_ECHO",
        # orchestrator
        "orchestrator.log_level": "ORCHESTRATOR_LOG_LEVEL",
        "orchestrator.chat_timeout_seconds": "ORCHESTRATOR_CHAT_TIMEOUT_SECONDS",
        "orchestrator.always_return_workflow_id": "ORCHESTRATOR_ALWAYS_RETURN_WORKFLOW_ID",
        "orchestrator.context_budget_chars": "ORCHESTRATOR_CONTEXT_BUDGET_CHARS",
        "orchestrator.state_dir": "WORKFLOW_STATE_DIR",
        # guards
        "guards.min_free_tao": "GUARD_MIN_FREE_TAO",
        "guards.drawdown_warn_pct": "GUARD_DRAWDOWN_WARN_PCT",
        # auto rebalance
        "auto_rebalance.enable": "AUTO_REBALANCE_ENABLE",
        "auto_rebalance.delay_seconds": "AUTO_REBALANCE_DELAY_SECONDS",
        "auto_rebalance.min_delta_pct": "AUTO_REBALANCE_MIN_DELTA_PCT",
        "auto_rebalance.execute": "AUTO_REBALANCE_EXECUTE",
        # data/logs
        "data.host_dir": "DATA_HOST_DIR",
        "data.loader_default_analysis_ready": "DATA_LOADER_DEFAULT_ANALYSIS_READY",
        "logs.host_dir": "LOGS_HOST_DIR",
        # email
        "email.smtp_host": "EMAIL_SMTP_HOST",
        "email.smtp_port": "EMAIL_SMTP_PORT",
        "email.smtp_user": "EMAIL_SMTP_USER",
        "email.smtp_pass": "EMAIL_SMTP_PASS",
        # discord
        "discord.enable_bot": "ENABLE_DISCORD_BOT",
        "discord.client_id": "DISCORD_CLIENT_ID",
        "discord.admin_user_ids": "DISCORD_ADMIN_USER_IDS",
        "discord.stake_write_admin_user_ids": "DISCORD_STAKE_WRITE_ADMIN_USER_IDS",
        # services toggles
        "services.enable_price_alert": "ENABLE_PRICE_ALERT_SERVICE",
        "services.enable_portfolio_risk_alert": "ENABLE_PORTFOLIO_RISK_ALERT_SERVICE",
        "services.enable_all_subnet_alert": "ENABLE_ALL_SUBNET_ALERT_SERVICE",
        # ohlc
        "services.ohlc.ingest": "OHLC_DB_INGEST",
        "services.ohlc.interval_seconds": "OHLC_SERVICE_INTERVAL_SECONDS",
        "services.ohlc.res": "OHLC_SERVICE_RES",
        "services.ohlc.max_subnet_id": "OHLC_SERVICE_MAX_SUBNET_ID",
        "services.ohlc.snapshot_dir": "OHLC_SNAPSHOT_DIR",
        "services.ohlc.align_to_hour": "OHLC_ALIGN_TO_HOUR",
        "services.ohlc.state_path": "OHLC_STATE_PATH",
        # alerts - price
        "alerts.price.min_change_pct": "PRICE_ALERT_MIN_CHANGE_PCT",
        "alerts.price.enrich_with_analysis": "PRICE_ALERT_ENRICH_WITH_ANALYSIS",
        "alerts.price.analysis_timeframe": "PRICE_ALERT_ANALYSIS_TIMEFRAME",
        "alerts.price.analysis_res": "PRICE_ALERT_ANALYSIS_RES",
        "alerts.price.use_alert_agent": "PRICE_ALERT_USE_ALERT_AGENT",
        "alerts.price.trade_alerts": "PRICE_ALERT_TRADE_ALERTS",
        "alerts.price.severe_pct": "PRICE_ALERT_SEVERE_PCT",
        "alerts.price.severe_backfill_cooldown_s": "PRICE_ALERT_SEVERE_BACKFILL_COOLDOWN_S",
        "alerts.price.severe_backfill_hours": "PRICE_ALERT_SEVERE_BACKFILL_HOURS",
        "alerts.price.buy_signal_pct": "PRICE_ALERT_BUY_SIGNAL_PCT",
        "alerts.price.sell_signal_pct": "PRICE_ALERT_SELL_SIGNAL_PCT",
        "alerts.price.trigger_minute_backfill": "PRICE_ALERT_TRIGGER_MINUTE_BACKFILL",
        "alerts.price.minute_spike_hours_from_end": "MINUTE_SPIKE_HOURS_FROM_END",
        # alerts misc
        "alerts.entry_thresholds.ret_15m_pct": "ALERT_ENTRY_15M_RET_PCT",
        "alerts.entry_thresholds.ret_5m_pct": "ALERT_ENTRY_5M_RET_PCT",
        "alerts.entry_thresholds.ret_1m_pct": "ALERT_ENTRY_1M_RET_PCT",
        "alerts.limits.max_15m_watch": "ALERT_MAX_15M_WATCH",
        "alerts.limits.max_5m_watch": "ALERT_MAX_5M_WATCH",
        "alerts.limits.max_1m_watch": "ALERT_MAX_1M_WATCH",
        "alerts.behavior.demote_idle_windows": "ALERT_DEMOTE_IDLE_WINDOWS",
        "alerts.behavior.min_alert_interval_seconds": "ALERT_MIN_ALERT_INTERVAL_SECONDS",
        "alerts.behavior.top_alerts_per_cycle": "ALERT_TOP_ALERTS_PER_CYCLE",
        "alerts.behavior.action_default_budget_tao": "ALERT_ACTION_DEFAULT_BUDGET_TAO",
        "alerts.all_subnet.top_n": "ALL_SUBNET_ALERT_TOP_N",
        # portfolio risk
        "portfolio_risk.interval_seconds": "PORTFOLIO_RISK_INTERVAL_SECONDS",
        "portfolio_risk.exposure_cap_pct": "PORTFOLIO_RISK_EXPOSURE_CAP_PCT",
        "portfolio_risk.var_cap_tao": "PORTFOLIO_RISK_VAR_CAP_TAO",
        "portfolio_risk.max_weight_cap": "PORTFOLIO_RISK_MAX_WEIGHT_CAP",
        "portfolio_risk.cooldown_seconds": "PORTFOLIO_RISK_COOLDOWN_SECONDS",
        "portfolio_risk.escalate_after": "PORTFOLIO_RISK_ESCALATE_AFTER",
        "portfolio_risk.channels": "PORTFOLIO_RISK_CHANNELS",
        # discovery
        "discovery.enabled": "SUBNET_DOCS_DISCOVERY_ENABLED",
        "discovery.interval_seconds": "SUBNET_DOCS_DISCOVERY_INTERVAL_SECONDS",
        "discovery.batch": "SUBNET_DOCS_DISCOVERY_BATCH",
        "discovery.throttle_seconds": "SUBNET_DOCS_DISCOVERY_THROTTLE_SECONDS",
        # anomaly/backtest
        "anomaly.interval_seconds": "ANOMALY_INTERVAL_SECONDS",
        "anomaly.z_threshold": "ANOMALY_Z_THRESHOLD",
        "backtest.max_concurrency": "BACKTEST_MAX_CONCURRENCY",
        # stake exec
        "stake_exec.log_file": "STAKE_EXEC_LOG_FILE",
        "stake_exec.log_level": "STAKE_EXEC_LOG_LEVEL",
        "stake_exec.mock": "MOCK_STAKE_EXEC",
        # strategy
        "strategy.profit_take_pct": "PROFIT_TAKE_PCT",
        "strategy.reentry_pullback_pct": "REENTRY_PULLBACK_PCT",
        # socket.io server options
        "server.socketio.cors_origins": "SOCKETIO_CORS_ORIGINS",
        "server.socketio.transports": "SOCKETIO_TRANSPORTS",
        "server.socketio.ping_timeout_ms": "SOCKETIO_PING_TIMEOUT_MS",
        "server.socketio.ping_interval_ms": "SOCKETIO_PING_INTERVAL_MS",
        # returns quick config
        "returns.use_csv_baseline_for_live": "RETURNS_USE_CSV_BASELINE_FOR_LIVE",
        # wallet configuration
        "wallet.coldkey_name": "COLDKEY_WALLET_NAME",
        "wallet.hotkey_name": "HOTKEY_WALLET_NAME",
        # taostats
        "taostats.base_url": "TAOSTATS_BASE_URL",
        "taostats.subnet_base_url": "TAOSTATS_SUBNET_BASE_URL",
        "taostats.subnet_chart_url_template": "TAOSTATS_SUBNET_CHART_URL_TEMPLATE",
        # database paths
        "database.generic_db_path": "GENERIC_DB_PATH",
        "database.ohlc_db_path": "OHLC_DB_PATH",
        "database.api_rate_db_path": "API_RATE_DB_PATH",
        # urls
        "urls.backend_base_url": "BACKEND_BASE_URL",
        "urls.frontend_base_url": "FRONTEND_BASE_URL",
        "urls.mcp_gateway_url": "MCP_GATEWAY_URL",
        # models
        "models.ollama_model": "OLLAMA_MODEL",
        "models.ollama_model_simple": "OLLAMA_MODEL_SIMPLE",
        "models.ollama_model_complex": "OLLAMA_MODEL_COMPLEX",
        "models.ollama_vision_model": "OLLAMA_VISION_MODEL",
    }

    def set_by_path(d: Dict[str, Any], path: str, value: Any) -> None:
        cur = d
        parts = path.split(".")
        for p in parts[:-1]:
            if p not in cur or not isinstance(cur[p], dict):
                cur[p] = {}
            cur = cur[p]
        cur[parts[-1]] = value

    for path, env_name in mapping.items():
        raw = os.getenv(env_name)
        if raw is None or raw == "":
            continue
        # convert lists
        if path in ("discord.admin_user_ids", "discord.stake_write_admin_user_ids", "portfolio_risk.channels"):
            value = [x.strip() for x in str(raw).split(",") if x.strip()]
        else:
            # best-effort type casting: int/float/bool detection
            if str(raw).isdigit():
                value = int(raw)
            else:
                try:
                    value = float(raw)
                except ValueError:
                    if str(raw) in {"0", "1"}:
                        value = int(raw)
                    elif str(raw).lower() in {"true", "false"}:
                        value = str(raw).lower() == "true"
                    else:
                        value = raw
        set_by_path(config, path, value)

    return config


def load_config(app_env: str | None = None) -> Dict[str, Any]:
    """Load merged configuration.

    Order (low → high precedence):
    1) config/services/services_config.yaml
    2) config/environments/<APP_ENV>.yaml
    3) Environment variables (override known keys)
    """
    env = app_env or os.getenv("APP_ENV", "development").lower()
    base = _load_yaml(os.path.join("config", "services", "services_config.yaml"))
    env_cfg = _load_yaml(os.path.join("config", "environments", f"{env}.yaml"))

    def deep_merge(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(a)
        for k, v in (b or {}).items():
            if isinstance(v, dict) and isinstance(out.get(k), dict):
                out[k] = deep_merge(out[k], v)
            else:
                out[k] = v
        return out

    merged = deep_merge(base, env_cfg)
    merged = _override_with_env(merged)
    return merged
