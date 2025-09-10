#!/usr/bin/env python3
"""
Enhanced Flask Backend API for React Frontend Integration
Serves the comprehensive frontend and provides REST API endpoints for orchestrator integration
"""

import os
import sys
import json
import time
import uuid
import asyncio
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

from flask import Flask, request, jsonify, send_from_directory, Response
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room
import glob
import re

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Normalize shared data locations so all modules write to repo-root /data
import os as _os
_os.environ.setdefault("GENERIC_DB_PATH", str(project_root / "data" / "system.db"))
_os.environ.setdefault("OHLC_DB_PATH", str(project_root / "data" / "market_data.db"))
_os.environ.setdefault("API_RATE_DB_PATH", str(project_root / "data" / "api_rate_manager.db"))

# Background services - using categorized imports for better organization
from services.monitoring.ohlc_minute_service import OHLCMinuteService
from services.core.generic_db_service import get_generic_db_service
from services.alerts.price_alert_service import PriceAlertService
from services.alerts.all_subnets_alert_service import AllSubnetsAlertService
from services.alerts.portfolio_risk_alert_service import PortfolioRiskAlertService
from services.alerts.rebalance_alert_service import RebalanceAlertService
from services.discord.discord_bot_service_enhanced import DiscordBotService
from services.alerts.alert_tier_manager import AlertTierManager
from services.alerts.alerts_router_service import AlertsRouterService
from services.notify.email_notifier import EmailNotifier
from services.notify.slack_notifier import SlackNotifier
from services.monitoring.anomaly_detector_service import AnomalyDetectorService
from services.data.subnet_docs_service import SubnetDocsService
from services.execution.rebalance_execution_service import RebalanceExecutionService
from services.data.price_snapshot_service import PriceSnapshotService

# Import service registry for enhanced service management
from services.service_registry import get_service_registry, ServiceStatus
# Load .env at process start so env vars apply
try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=project_root / ".env", override=False)
except Exception:
    pass

# Import logging system
from config.logging_config import setup_logging, get_logger, set_context
# Config loader for environment-based YAML configuration
from config.loader import load_config
# Import structured logging helpers for API + agent interaction logs
try:
    from logs.logger import log_agent_interaction, log_api_call
except Exception:
    # Fallback shims to avoid 500s if not available
    def log_agent_interaction(*args, **kwargs):
        server_logger.info("agent_interaction_log", extra={"extra": {"args": args, "kwargs": kwargs}})
    def log_api_call(endpoint: str, meta: Dict[str, Any], resp_size: int, duration: float):
        server_logger.info(f"API {endpoint} | meta={meta} | size={resp_size} | {duration:.3f}s")

# Initialize centralized logging
setup_logging()
server_logger = get_logger("server", extra={"service": "server"})
orchestrator_logger = get_logger("orchestrator", extra={"service": "orchestrator"})

# Import and display configuration at startup
try:
    from config.startup_config_display import display_startup_configuration, check_timeout_warnings
    # Display configuration with logger
    display_startup_configuration(server_logger)
    # Check for timeout warnings and log them
    check_timeout_warnings(server_logger)
except ImportError as e:
    server_logger.warning(f"Configuration display not available: {e}")
except Exception as e:
    server_logger.error(f"Failed to display startup configuration: {e}")

# Load application configuration (development/production/testing via APP_ENV)
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
try:
    app_config = load_config(project_root)
    server_logger.info(f"Loaded configuration for env='{APP_ENV}'")
except Exception as _cfg_err:
    app_config = {"error": str(_cfg_err)}
    server_logger.error(f"Failed to load configuration: {_cfg_err}")

# Import orchestrator components
try:
    from tools.tools_orchestrator import (
        list_workflow_templates,
        create_workflow_state_enhanced,
        execute_workflow_step_enhanced,
        get_workflow_status_enhanced,
        format_output_for_frontend,
        get_workflow_progress_stream,
        execute_agent_command,
        get_agent_registry,
        list_available_agents
    )
    from tools.tools_alerts import (
        create_alert_rule,
        list_alert_rules,
        update_alert_rule,
        delete_alert_rule,
        get_recent_alerts,
        create_price_change_alert,
        create_volume_spike_alert
    )
    from tools.tools_strategy_automation import (
        select_and_execute_strategy,
        execute_strategy_now,
        create_conditional_strategy_alerts,
        list_strategy_executions
    )
    from tools.tools_trading_advisor import (
        get_trading_advice,
        get_quick_market_assessment,
        analyze_portfolio_recommendations,
        assess_subnet_opportunities,
        get_risk_adjusted_advice,
        create_automated_trading_plan,
        save_trading_advice,
        load_trading_advice_history
    )
    from agents.orchestrator_agent import build_orchestrator_agent
    orchestrator_available = True
except ImportError as e:
    server_logger.warning("Orchestrator components not available", extra={"extra": {"error": str(e)}})
    orchestrator_available = False

# Risk and stake helpers (do not require orchestrator)
from tools.tools_risk import risk_dynamic_position_sizing as _risk_size
from tools.tools_stake_enhanced import auto_rebalance_portfolio as _auto_rebalance

# Knowledge tools (for REST proxy)
from tools.tools_knowledge import (
    knowledge_list_documents as _kb_list,
    build_pdf_knowledge as _kb_build,
    build_multi_pdf_knowledge as _kb_build_multi,
    knowledge_search as _kb_search,
    knowledge_context_for_agents as _kb_context,
)
from tools.tools_pdf import pdf_render_pages as _pdf_render

from server.app_factory import create_app, create_socketio
app = create_app()
socketio = create_socketio(app)

# Global state
active_workflows: Dict[str, Dict] = {}
workflow_streams: Dict[str, threading.Thread] = {}
orchestrator_agent = None
orchestrator_config = None
ohlc_service: OHLCMinuteService | None = None
discord_service: DiscordBotService | None = None
price_alert_service: PriceAlertService | None = None
all_subnet_alert_service: AllSubnetsAlertService | None = None
portfolio_risk_service: PortfolioRiskAlertService | None = None
rebalance_alert_service: RebalanceAlertService | None = None
rebalance_exec_service: RebalanceExecutionService | None = None
alert_tier_manager: AlertTierManager | None = None
subnet_registry_thread: threading.Thread | None = None
_subnet_registry_stop = threading.Event()
alerts_router_service: AlertsRouterService | None = None
anomaly_service: AnomalyDetectorService | None = None
subnet_docs_service: SubnetDocsService | None = None
subnet_docs_thread: threading.Thread | None = None
_subnet_docs_stop = threading.Event()
_subnet_docs_running = False
price_snapshot_service: PriceSnapshotService | None = None
_price_snapshot_thread: threading.Thread | None = None
_price_snapshot_stop = threading.Event()

# Expose initial references to service hub to avoid circular imports in blueprints
try:
    from server.service_hub import set_service
    set_service("discord_service", discord_service)
    set_service("price_alert_service", price_alert_service)
    set_service("all_subnet_alert_service", all_subnet_alert_service)
    set_service("ohlc_service", ohlc_service)
    set_service("rebalance_alert_service", rebalance_alert_service)
    set_service("rebalance_exec_service", rebalance_exec_service)
    set_service("anomaly_service", anomaly_service)
    set_service("alerts_router_service", alerts_router_service)
    set_service("minute_spike_service", globals().get('minute_spike_service'))
except Exception:
    pass

# Request ID per request for better traceability
@app.before_request
def _inject_request_id():
    rid = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.environ["request_id"] = rid
    try:
        set_context(request_id=rid)
    except Exception:
        pass

@app.after_request
def _add_request_id_header(response: Response):
    rid = request.environ.get("request_id")
    if rid:
        response.headers["X-Request-ID"] = rid
    return response

def start_subnet_registry_refresher():
    """Delegate to bootstrap implementation to avoid circulars and keep this file smaller."""
    if not subnet_registry_available:
        return False
    try:
        from server.bootstrap.services import start_subnet_registry_refresher as _start_sr
        started = _start_sr(_btcli_subnet_list)  # type: ignore[arg-type]
        try:
            from server.bootstrap.services import get_subnet_registry_thread as _get_thr
            globals()["subnet_registry_thread"] = _get_thr()
        except Exception:
            pass
        return started
    except Exception as e:
        server_logger.error(f"Failed to start SubnetRegistryRefresher via bootstrap: {e}")
        return False

def start_background_services():
    """Start background services like the OHLC minute collector."""
    global ohlc_service, discord_service
    try:
        # Resolve configuration from environment with sensible defaults
        def _abs_path(value: str, default_rel: str) -> str:
            if not value:
                return str(project_root / default_rel)
            p = Path(value)
            return str(p if p.is_absolute() else (project_root / p))

        interval_seconds = int(os.getenv("OHLC_SERVICE_INTERVAL_SECONDS", "3600"))
        hours_from_end = int(os.getenv("OHLC_SERVICE_HOURS_FROM_END", "1"))
        res = os.getenv("OHLC_SERVICE_RES", "1m")
        max_subnet_id = int(os.getenv("OHLC_SERVICE_MAX_SUBNET_ID", "128"))
        db_path = _abs_path(os.getenv("OHLC_DB_PATH", "data/market_data.db"), "data/market_data.db")
        snapshot_dir = _abs_path(os.getenv("OHLC_SNAPSHOT_DIR", "data/servicesnapshots"), "data/servicesnapshots")

        # Discord bot service - enable by default if token is available
        enable_discord = os.getenv("ENABLE_DISCORD_BOT", "1") in ("1", "true", "True")
        # Support DISCORD_BOT_TOKEN and DISCORD_TOKEN for convenience
        discord_token = os.getenv("DISCORD_BOT_TOKEN") or os.getenv("DISCORD_TOKEN")
        discord_channel_id = os.getenv("DISCORD_CHANNEL_ID")
        
        if enable_discord:
            if discord_token:
                try:
                    server_logger.info("Starting Discord bot service", extra={"extra": {"token_prefix": discord_token[:10]}})
                    discord_service = DiscordBotService(
                        token=discord_token,
                        orchestrator={"execute_agent_command": execute_agent_command} if orchestrator_ready else None,
                    )
                    discord_service.start()
                    server_logger.info("✅ DiscordBotService started successfully")
                except Exception as e:
                    server_logger.error(f"❌ Failed to start DiscordBotService: {e}")
                    server_logger.error("Check your DISCORD_TOKEN and bot permissions")
            else:
                server_logger.warning("⚠️ Discord bot enabled but no DISCORD_TOKEN found in environment")
                server_logger.warning("Set DISCORD_TOKEN in .env file or disable with ENABLE_DISCORD_BOT=0")
        else:
            server_logger.info("Discord bot service disabled (ENABLE_DISCORD_BOT=0)")
        
        # Define optional callback to notify Discord after OHLC cycles
        def _on_ohlc_complete(summary: dict):
            if discord_service is not None:
                try:
                    discord_service.notify_ohlc_summary(summary)
                except Exception:
                    pass

        ohlc_service = OHLCMinuteService(
            interval_seconds=interval_seconds,
            hours_from_end=hours_from_end,
            res=res,
            max_subnet_id=max_subnet_id,
            db_path=db_path,
            table_name="subnet_ohlc_minute",
            snapshot_dir=snapshot_dir,
            on_cycle_complete=_on_ohlc_complete if enable_discord else None,
            align_to_hour=os.getenv("OHLC_ALIGN_TO_HOUR", "1") in ("1", "true", "True"),
            state_file=_abs_path(os.getenv("OHLC_STATE_PATH", "data/servicesnapshots/ohlc_minute_state.json"), "data/servicesnapshots/ohlc_minute_state.json"),
        )
        started = ohlc_service.start()
        if started:
            server_logger.info("OHLCMinuteService started successfully")
        else:
            server_logger.warning("OHLCMinuteService was already running")
        try:
            from server.service_hub import set_service
            set_service("ohlc_service", ohlc_service)
        except Exception:
            pass

        # Start Minute Spike Collector (hot 1m tier)
        try:
            from services.monitoring.minute_spike_service import MinuteSpikeCollectorService
            ms_interval = int(os.getenv("MINUTE_SPIKE_INTERVAL_SECONDS", "300").split()[0])
            ms_hours = int(os.getenv("MINUTE_SPIKE_HOURS_FROM_END", "2").split()[0])
            def _on_ms_complete(summary: dict):
                try:
                    hot = int(summary.get('evaluated', 0) or 0)
                    ok = bool(summary.get('success', False))
                    if discord_service is not None and hot > 0:
                        fields = [
                            {"name": "Status", "value": "ok" if ok else "failed", "inline": True},
                            {"name": "Hot Count", "value": str(hot), "inline": True},
                        ]
                        discord_service.notify_embed({
                            "title": "⚡ Minute Spike Collector",
                            "description": "1m refresh for hot netuids",
                            "color": 0xf59e0b if ok else 0xef4444,
                            "fields": fields,
                            "buttons": []
                        })
                    # Emit via alerts router for auditing/UI
                    try:
                        if 'alerts_router_service' in globals() and alerts_router_service is not None and hot > 0:
                            alerts_router_service.emit_alert(
                                source="minute_spike",
                                severity="info" if ok else "warning",
                                message=f"Minute Spike cycle evaluated {hot} hot netuids",
                                payload={"hot_count": hot, "ok": ok},
                                channels=["discord"],
                            )
                    except Exception:
                        pass
                except Exception:
                    pass
            global minute_spike_service
            minute_spike_service = MinuteSpikeCollectorService(
                interval_seconds=ms_interval,
                hours_from_end=ms_hours,
                res="1m",
                on_cycle_complete=_on_ms_complete if enable_discord else None
            )
            if minute_spike_service.start():
                server_logger.info("MinuteSpikeCollectorService started successfully")
                try:
                    from server.service_hub import set_service
                    set_service("minute_spike_service", minute_spike_service)
                except Exception:
                    pass
        except Exception as e:
            server_logger.error(f"Failed to start MinuteSpikeCollectorService: {e}")

        # Initialize shared Generic DB Service (centralized)
        try:
            _ = get_generic_db_service()
            server_logger.info("GenericDBService initialized")
            # Initialize Subnet Docs service (no background loop required)
            try:
                global subnet_docs_service
                subnet_docs_service = SubnetDocsService()
                server_logger.info("SubnetDocsService ready")
            except Exception as e:
                server_logger.error(f"Failed to init SubnetDocsService: {e}")
            # Optional: start Subnet Docs discovery crawler
            try:
                if os.getenv("SUBNET_DOCS_DISCOVERY_ENABLED", "0") in ("1","true","True"):
                    _start_subnet_docs_crawler()
            except Exception as e:
                server_logger.error(f"Failed to start SubnetDocs crawler: {e}")
            # Optional: start Price Snapshot Service loop (JSON metrics + DB upsert)
            try:
                if os.getenv("ENABLE_PRICE_SNAPSHOT_SERVICE", "0") in ("1","true","True"):
                    interval_ps = int((os.getenv("PRICE_SNAPSHOT_INTERVAL_SECONDS") or "900").split()[0])
                    discord_notify = os.getenv("PRICE_SNAPSHOT_DISCORD_NOTIFY", "0") in ("1","true","True")
                    global price_snapshot_service, _price_snapshot_thread, _price_snapshot_stop
                    price_snapshot_service = PriceSnapshotService()
                    def _ps_loop():
                        # Run once immediately
                        try:
                            price_snapshot_service.run_now(discord_notify=discord_notify)
                        except Exception as _e:
                            server_logger.error(f"PriceSnapshot initial run failed: {_e}")
                        # Periodic
                        while not _price_snapshot_stop.is_set():
                            _price_snapshot_stop.wait(max(30, interval_ps))
                            if _price_snapshot_stop.is_set():
                                break
                            try:
                                price_snapshot_service.run_now(discord_notify=discord_notify)
                            except Exception as _e:
                                server_logger.error(f"PriceSnapshot periodic run failed: {_e}")
                    _price_snapshot_thread = threading.Thread(target=_ps_loop, name="PriceSnapshotService", daemon=True)
                    _price_snapshot_thread.start()
                    server_logger.info("PriceSnapshotService loop started")
            except Exception as e:
                server_logger.error(f"Failed to start PriceSnapshotService loop: {e}")
            # Start subnet registry refresher after DB is ensured
            try:
                if subnet_registry_available:
                    started = start_subnet_registry_refresher()
                    if started:
                        server_logger.info("SubnetRegistryRefresher started")
            except Exception as e:
                server_logger.error(f"Failed to start SubnetRegistryRefresher: {e}")
            # Start Alerts Router Service (Discord-only MVP)
            try:
                global alerts_router_service
                email_notifier = EmailNotifier()
                slack_notifier = SlackNotifier()
                # Optional per-source cooldowns and quotas via env JSON strings
                import json as _json
                per_source_cooldown = {}
                quota_limits = {}
                try:
                    if os.getenv("ALERTS_PER_SOURCE_COOLDOWN"):
                        per_source_cooldown = _json.loads(os.getenv("ALERTS_PER_SOURCE_COOLDOWN", "{}"))
                except Exception:
                    per_source_cooldown = {}
                try:
                    if os.getenv("ALERTS_QUOTA_LIMITS"):
                        quota_limits = _json.loads(os.getenv("ALERTS_QUOTA_LIMITS", "{}"))
                except Exception:
                    quota_limits = {}
                # Safely parse cooldown with fallback
                try:
                    cooldown_val = os.getenv("ALERTS_ROUTER_COOLDOWN", "300").strip()
                    cooldown_seconds = int(cooldown_val) if cooldown_val else 300
                except (ValueError, TypeError):
                    cooldown_seconds = 300
                    
                alerts_router_service = AlertsRouterService(
                    discord_service=discord_service,
                    email_notifier=email_notifier,
                    slack_notifier=slack_notifier,
                    cooldown_seconds=cooldown_seconds,
                    per_source_cooldown=per_source_cooldown,
                    quota_limits=quota_limits,
                )
                alerts_router_service.start()
                server_logger.info("AlertsRouterService started")
                try:
                    from server.service_hub import set_service
                    set_service("alerts_router_service", alerts_router_service)
                except Exception:
                    pass
            except Exception as e:
                server_logger.error(f"Failed to start AlertsRouterService: {e}")
            # Start Anomaly Detector Service (z-score on 1h returns)
            try:
                global anomaly_service
                anomaly_service = AnomalyDetectorService(
                    interval_seconds=int(os.getenv("ANOMALY_INTERVAL_SECONDS", "900")),
                    threshold=float(os.getenv("ANOMALY_Z_THRESHOLD", "2.5")),
                    alerts_router=alerts_router_service,
                )
                anomaly_service.start()
                server_logger.info("AnomalyDetectorService started")
                try:
                    from server.service_hub import set_service
                    set_service("anomaly_service", anomaly_service)
                except Exception:
                    pass
            except Exception as e:
                server_logger.error(f"Failed to start AnomalyDetectorService: {e}")
        except Exception as e:
            server_logger.error(f"Failed to initialize GenericDBService: {e}")

        # Optional: start Price Alert Service (portfolio live price updates)
        try:
            if os.getenv("ENABLE_PRICE_ALERT_SERVICE", "1") in ("1", "true", "True"):
                # Robust env parsing to tolerate inline comments
                def _parse_int_env(name: str, default_val: int) -> int:
                    val = os.getenv(name)
                    if val is None:
                        return default_val
                    try:
                        token = str(val).strip().split()[0]
                        return int(token)
                    except Exception:
                        return default_val
                def _parse_float_env(name: str, default_val: float) -> float:
                    val = os.getenv(name)
                    if val is None:
                        return default_val
                    try:
                        token = str(val).strip().split()[0]
                        return float(token)
                    except Exception:
                        return default_val

                alert_interval = _parse_int_env("PRICE_ALERT_INTERVAL_SECONDS", 900)
                min_change = _parse_float_env("PRICE_ALERT_MIN_CHANGE_PCT", 0.0)
                alert_chan = os.getenv("DISCORD_ALERT_CHANNEL_ID")
                chan_id = int(alert_chan) if alert_chan else None
                global price_alert_service
                price_alert_service = PriceAlertService(
                    interval_seconds=alert_interval,
                    min_change_pct=min_change,
                    alert_channel_id=chan_id,
                    orchestrator={"execute_agent_command": execute_agent_command} if orchestrator_ready else None,
                    discord_service=discord_service,
                )
                server_logger.info(f"PriceAlertService config: interval={alert_interval}s min_change_pct={min_change} channel_id={chan_id}")
                if price_alert_service.start():
                    server_logger.info("PriceAlertService started successfully")
                else:
                    server_logger.warning("PriceAlertService was already running")
        except Exception as e:
            server_logger.error(f"Failed to start PriceAlertService: {e}")

        # Optional: start All Subnets Alert Service (hourly)
        try:
            if os.getenv("ENABLE_ALL_SUBNET_ALERT_SERVICE", "1") in ("1","true","True"):
                def _parse_int_env(name: str, default_val: int) -> int:
                    val = os.getenv(name)
                    if val is None:
                        return default_val
                    try:
                        token = str(val).strip().split()[0]
                        return int(token)
                    except Exception:
                        return default_val
                interval = _parse_int_env("ALL_SUBNET_ALERT_INTERVAL_SECONDS", 3600)
                topn = _parse_int_env("ALL_SUBNET_ALERT_TOP_N", 10)
                chan_env = os.getenv("DISCORD_ALL_SUBNET_ALERT_CHANNEL_ID")
                chan_id2 = int(chan_env) if chan_env else None
                global all_subnet_alert_service
                all_subnet_alert_service = AllSubnetsAlertService(
                    interval_seconds=interval,
                    top_n=topn,
                    alert_channel_id=chan_id2,
                    orchestrator={"execute_agent_command": execute_agent_command} if orchestrator_ready else None,
                    discord_service=discord_service,
                )
                server_logger.info(f"AllSubnetsAlertService config: interval={interval}s top_n={topn} channel_id={chan_id2}")
                if all_subnet_alert_service.start():
                    server_logger.info("AllSubnetsAlertService started successfully")
                else:
                    server_logger.warning("AllSubnetsAlertService was already running")
        except Exception as e:
            server_logger.error(f"Failed to start AllSubnetsAlertService: {e}")

        # Optional: start Five-Minute Alert Service (5m-tier summary)
        try:
            if os.getenv("ENABLE_FIVE_MINUTE_ALERT_SERVICE", "1") in ("1","true","True"):
                def _parse_int_env(name: str, default_val: int) -> int:
                    val = os.getenv(name)
                    if val is None:
                        return default_val
                    try:
                        token = str(val).strip().split()[0]
                        return int(token)
                    except Exception:
                        return default_val
                interval5 = _parse_int_env("FIVE_MINUTE_ALERT_INTERVAL_SECONDS", 300)
                chan_env5 = os.getenv("DISCORD_ALERT_CHANNEL_ID")
                chan_id5 = int(chan_env5) if chan_env5 else None
                from services.alerts.five_minute_alert_service import FiveMinuteAlertService
                global five_minute_alert_service
                five_minute_alert_service = FiveMinuteAlertService(
                    interval_seconds=interval5,
                    alert_channel_id=chan_id5,
                    orchestrator={"execute_agent_command": execute_agent_command} if orchestrator_ready else None,
                    discord_service=discord_service,
                )
                server_logger.info(f"FiveMinuteAlertService config: interval={interval5}s channel_id={chan_id5}")
                if five_minute_alert_service.start():
                    server_logger.info("FiveMinuteAlertService started successfully")
        except Exception as e:
            server_logger.error(f"Failed to start FiveMinuteAlertService: {e}")

        # Optional: start Portfolio Risk Alert Service
        try:
            if os.getenv("ENABLE_PORTFOLIO_RISK_ALERT_SERVICE", "1") in ("1","true","True"):
                def _parse_int_env(name: str, default_val: int) -> int:
                    val = os.getenv(name)
                    if val is None:
                        return default_val
                    try:
                        token = str(val).strip().split()[0]
                        return int(token)
                    except Exception:
                        return default_val
                def _parse_float_env(name: str, default_val: float) -> float:
                    val = os.getenv(name)
                    if val is None:
                        return default_val
                    try:
                        token = str(val).strip().split()[0]
                        return float(token)
                    except Exception:
                        return default_val
                interval = _parse_int_env("PORTFOLIO_RISK_INTERVAL_SECONDS", 900)
                exposure_cap = _parse_float_env("PORTFOLIO_RISK_EXPOSURE_CAP_PCT", 60.0)
                var_cap = _parse_float_env("PORTFOLIO_RISK_VAR_CAP_TAO", 0.5)
                max_weight_cap = _parse_float_env("PORTFOLIO_RISK_MAX_WEIGHT_CAP", 0.5)
                cooldown = _parse_int_env("PORTFOLIO_RISK_COOLDOWN_SECONDS", 3600)
                escalate_after = _parse_int_env("PORTFOLIO_RISK_ESCALATE_AFTER", 3)
                chans = (os.getenv("PORTFOLIO_RISK_CHANNELS", "discord").split(","))
                chan_env = os.getenv("DISCORD_ALERT_CHANNEL_ID")
                chan_id = int(chan_env) if chan_env else None
                global portfolio_risk_service
                portfolio_risk_service = PortfolioRiskAlertService(
                    interval_seconds=interval,
                    exposure_cap_pct=exposure_cap,
                    var_cap_tao=var_cap,
                    max_weight_cap=max_weight_cap,
                    cooldown_seconds=cooldown,
                    escalate_after=escalate_after,
                    channels=[c.strip() for c in chans if c.strip()],
                    alert_channel_id=chan_id,
                    discord_service=discord_service,
                )
                server_logger.info(f"PortfolioRiskAlertService config: interval={interval}s exposure_cap={exposure_cap}% var_cap={var_cap} max_weight_cap={max_weight_cap}")
                if portfolio_risk_service.start():
                    server_logger.info("PortfolioRiskAlertService started successfully")
                else:
                    server_logger.warning("PortfolioRiskAlertService was already running")
        except Exception as e:
            server_logger.error(f"Failed to start PortfolioRiskAlertService: {e}")
        # Optional: start Rebalance Alert Service
        try:
            if os.getenv("ENABLE_REBALANCE_ALERT_SERVICE", "1") in ("1","true","True"):
                def _parse_int_env(name: str, default_val: int) -> int:
                    val = os.getenv(name)
                    if val is None:
                        return default_val
                    try:
                        token = str(val).strip().split()[0]
                        return int(token)
                    except Exception:
                        return default_val
                interval = _parse_int_env("REBALANCE_ALERT_INTERVAL_SECONDS", 1800)
                chan_env = os.getenv("DISCORD_REBALANCE_ALERT_CHANNEL_ID")
                chan_id = int(chan_env) if chan_env else None
                global rebalance_alert_service
                rebalance_alert_service = RebalanceAlertService(
                    interval_seconds=interval,
                    alert_channel_id=chan_id,
                    discord_service=discord_service,
                    orchestrator={"execute_agent_command": execute_agent_command} if orchestrator_ready else None,
                )
                if rebalance_alert_service.start():
                    server_logger.info("RebalanceAlertService started successfully")
                try:
                    from server.service_hub import set_service
                    set_service("rebalance_alert_service", rebalance_alert_service)
                except Exception:
                    pass
        except Exception as e:
            server_logger.error(f"Failed to start RebalanceAlertService: {e}")
        # Optional: start Rebalance Execution Service
        try:
            if os.getenv("ENABLE_REBALANCE_EXECUTION_SERVICE", "0") in ("1","true","True"):
                interval_exec = int((os.getenv("REBALANCE_EXECUTION_INTERVAL_SECONDS") or "1800").split()[0])
                global rebalance_exec_service
                rebalance_exec_service = RebalanceExecutionService(interval_seconds=interval_exec)
                if rebalance_exec_service.start():
                    server_logger.info("RebalanceExecutionService started successfully")
                else:
                    server_logger.warning("RebalanceExecutionService was already running")
                try:
                    from server.service_hub import set_service
                    set_service("rebalance_exec_service", rebalance_exec_service)
                except Exception:
                    pass
        except Exception as e:
            server_logger.error(f"Failed to start RebalanceExecutionService: {e}")
    except Exception as e:
        server_logger.error(f"Failed to start OHLCMinuteService: {e}")


# ------------------------
# Health Checklist
# ------------------------

def _bool_env(name: str, default: bool = False) -> bool:
    try:
        val = os.getenv(name)
        if val is None:
            return default
        return str(val).strip() in ("1", "true", "True")
    except Exception:
        return default


# health routes registered above via blueprint

# ------------------------
# Health and Metrics Endpoints
# ------------------------

# Health and metrics endpoints moved to server/routes/health.py


def _collect_service_metrics() -> Dict[str, Any]:
    services: Dict[str, Any] = {}
    def add(name: str, svc):
        try:
            if svc is None:
                services[name] = {}
                return
            if hasattr(svc, 'get_metrics'):
                services[name] = svc.get_metrics()
            elif hasattr(svc, 'status'):
                st = svc.status()
                # pick a few common numeric fields if present
                metrics = {}
                for k in ('cycles', 'total_rows', 'total_files', 'last_imported_rows'):
                    v = (st.get('stats') or {}).get(k) if isinstance(st.get('stats'), dict) else None
                    if isinstance(v, (int, float)):
                        metrics[k] = v
                services[name] = metrics
            else:
                services[name] = {}
        except Exception:
            services[name] = {}

    add('ohlc_minute', globals().get('ohlc_service'))
    add('price_alert', globals().get('price_alert_service'))
    add('minute_spike', globals().get('minute_spike_service'))
    add('all_subnet_alert', globals().get('all_subnet_alert_service'))
    add('portfolio_risk', globals().get('portfolio_risk_service'))
    add('rebalance_alert', globals().get('rebalance_alert_service'))
    add('anomaly_detector', globals().get('anomaly_detector_service'))
    add('alerts_router', globals().get('alerts_router_service'))
    add('rebalance_exec', globals().get('rebalance_exec_service'))
    add('discord_bot', globals().get('discord_service'))
    return services


 


 

# Portfolio data helpers
def get_portfolio_snapshots_list():
    """Get list of all portfolio snapshots with metadata"""
    try:
        portfolio_dir = project_root / "data" / "portfolio"
        pattern = str(portfolio_dir / "portfolio_snapshot_*.json")
        
        server_logger.debug(f"Searching for portfolio snapshots in: {pattern}")
        
        snapshot_files = glob.glob(pattern)
        snapshots = []
        
        for file_path in snapshot_files:
            filename = os.path.basename(file_path)
            
            # Extract timestamp from filename
            match = re.search(r'portfolio_snapshot_(\d{8}_\d{6})\.json', filename)
            if match:
                timestamp_str = match.group(1)
                try:
                    # Parse timestamp from filename
                    timestamp = datetime.strptime(timestamp_str, '%Y%m%d_%H%M%S')
                    
                    # Get file size
                    file_size = os.path.getsize(file_path)
                    
                    snapshots.append({
                        "filename": filename,
                        "timestamp": timestamp.isoformat(),
                        "timestamp_display": timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                        "file_size": file_size,
                        "file_path": file_path
                    })
                except ValueError as e:
                    server_logger.warning(f"Could not parse timestamp from {filename}: {e}")
        
        # Sort by timestamp (newest first)
        snapshots.sort(key=lambda x: x['timestamp'], reverse=True)
        
        server_logger.info(f"Found {len(snapshots)} portfolio snapshots")
        return snapshots
        
    except Exception as e:
        server_logger.error(f"Error listing portfolio snapshots: {e}")
        return []

def load_portfolio_snapshot(filename: str = None) -> Optional[Dict[str, Any]]:
    """Load a specific portfolio snapshot or the most recent one"""
    try:
        if filename:
            # Load specific snapshot
            portfolio_dir = project_root / "data" / "portfolio"
            file_path = portfolio_dir / filename
            
            if not file_path.exists():
                server_logger.error(f"Portfolio snapshot not found: {filename}")
                return None
        else:
            # Load most recent snapshot
            snapshots = get_portfolio_snapshots_list()
            if not snapshots:
                server_logger.warning("No portfolio snapshots found")
                return None
            
            file_path = snapshots[0]['file_path']
            filename = snapshots[0]['filename']
        
        server_logger.info(f"Loading portfolio snapshot: {filename}")
        
        with open(file_path, 'r') as f:
            data = json.load(f)
        
        # Add metadata
        data['_metadata'] = {
            'filename': filename,
            'loaded_at': datetime.now().isoformat(),
            'file_size': os.path.getsize(file_path)
        }
        
        server_logger.debug(f"Successfully loaded portfolio snapshot with {len(data.get('positions', []))} positions")
        return data
        
    except Exception as e:
        server_logger.error(f"Error loading portfolio snapshot {filename}: {e}")
        return None

def format_portfolio_for_dashboard(portfolio_data: Dict[str, Any]) -> Dict[str, Any]:
    """Format portfolio data for dashboard consumption"""
    if not portfolio_data:
        return {
            "total_value": 0,
            "total_stake": 0,
            "available_balance": 0,
            "positions": [],
            "performance": {},
            "risk_metrics": {},
            "_metadata": {}
        }
    
    # Extract performance data and format for frontend
    perf_data = portfolio_data.get("performance", {})
    formatted_performance = {
        "daily_return": f"{perf_data.get('daily_return_pct', 0):.2f}%" if perf_data.get('daily_return_pct') != 0 else "N/A",
        "weekly_return": "N/A",  # Not in snapshot data
        "monthly_return": "N/A",  # Not in snapshot data
        "ytd_return": f"{perf_data.get('total_return_pct', 0):.2f}%" if perf_data.get('total_return_pct') != 0 else "N/A",
        "sharpe_ratio": perf_data.get('sharpe_ratio', 0),
        "volatility": f"{perf_data.get('volatility', 0):.2f}%" if perf_data.get('volatility') != 0 else "N/A",
        "max_drawdown_pct": perf_data.get('max_drawdown_pct', 0),
        "win_rate": f"{perf_data.get('win_rate', 0):.1f}%" if perf_data.get('win_rate') != 0 else "N/A"
    }
    
    # Extract and format risk metrics
    risk_data = portfolio_data.get("risk_metrics", {})
    formatted_risk_metrics = {
        "concentration_risk": f"{risk_data.get('concentration_risk', 0):.3f}" if risk_data.get('concentration_risk') else "N/A",
        "diversification_score": 1 - risk_data.get('concentration_risk', 0) if risk_data.get('concentration_risk') else 0.5,  # Inverse of concentration
        "max_drawdown": f"{perf_data.get('max_drawdown_pct', 0):.2f}%" if perf_data.get('max_drawdown_pct') != 0 else "N/A",
        "volatility": f"{perf_data.get('volatility', 0):.2f}%" if perf_data.get('volatility') != 0 else "N/A",
        "sharpe_ratio": perf_data.get('sharpe_ratio', 0),
        "risk_score": risk_data.get('risk_score', 0),
        "exposure_ratio": risk_data.get('exposure_ratio', 0),
        "cash_reserve_ratio": risk_data.get('cash_reserve_ratio', 0),
        "position_count": risk_data.get('position_count', 0),
        "largest_position_pct": risk_data.get('largest_position_pct', 0)
    }
    
    # Map the snapshot data to dashboard format
    formatted = {
        "total_value": portfolio_data.get("total_balance", 0),
        "total_stake": portfolio_data.get("staked_amount", 0),
        "available_balance": portfolio_data.get("free_balance", 0),
        "positions": [],
        "performance": formatted_performance,
        "risk_metrics": formatted_risk_metrics,
        "_metadata": portfolio_data.get("_metadata", {})
    }

    # Compute portfolio-level risk metrics (VaR, vol, concentration) if positions available
    try:
        alloc_map = {}
        for pos in portfolio_data.get("positions", []):
            n = str(pos.get("netuid"))
            tao = float(pos.get("tao_value", 0.0))
            if tao > 0:
                alloc_map[n] = alloc_map.get(n, 0.0) + tao
        if alloc_map:
            try:
                from tools.tools_risk import risk_portfolio_metrics as _risk_port
                r = _risk_port.invoke({"allocation_map": alloc_map}) if hasattr(_risk_port, 'invoke') else _risk_port(allocation_map=alloc_map)
                if isinstance(r, dict) and r.get("success"):
                    m = r.get("metrics", {}) or {}
                    formatted.setdefault("risk_metrics", {})["portfolio"] = {
                        "var_95": m.get("VaR_95"),
                        "portfolio_vol": m.get("portfolio_vol"),
                        "max_weight": m.get("max_weight"),
                        "herfindahl": m.get("herfindahl"),
                    }
            except Exception:
                pass
    except Exception:
        pass
    
    # Format positions for dashboard
    for position in portfolio_data.get("positions", []):
        # Calculate risk score based on position percentage
        pos_percentage = position.get("allocation_pct", 0)
        pos_risk_score = 0.3 if pos_percentage < 15 else (0.6 if pos_percentage < 25 else 0.8)
        
        formatted_position = {
            "subnet_id": position.get("netuid"),
            "stake_amount": position.get("tao_value", 0),
            "percentage": position.get("allocation_pct", 0),
            "alpha_amount": position.get("alpha_amount", 0),
            "hotkey": position.get("hotkey", "")[:8] + "..." if position.get("hotkey") else "",
            "performance_24h": "N/A",  # Not available in snapshot data
            "risk_score": pos_risk_score
        }
        formatted["positions"].append(formatted_position)
    
    return formatted

def format_live_portfolio_for_dashboard(portfolio_result: Dict[str, Any]) -> Dict[str, Any]:
    """Format live portfolio data from stake agent for dashboard consumption"""
    if not portfolio_result:
        return {
            "total_value": 0,
            "total_stake": 0,
            "available_balance": 0,
            "positions": [],
            "performance": {},
            "risk_metrics": {},
            "_metadata": {"data_source": "live", "timestamp": datetime.now().isoformat()}
        }
    
    # Parse the stake agent response - it might be a string or dict
    if isinstance(portfolio_result, str):
        try:
            import json
            portfolio_data = json.loads(portfolio_result)
        except:
            # If parsing fails, create empty structure
            return format_live_portfolio_for_dashboard({})
    else:
        portfolio_data = portfolio_result
    
    # Extract balance information
    balance_data = portfolio_data.get("balance", {})
    stakes_data = portfolio_data.get("stakes", [])
    
    # Calculate totals
    total_free = balance_data.get("free_tao", 0)
    total_staked = sum(stake.get("tao_value", 0) for stake in stakes_data)
    total_value = total_free + total_staked
    
    # Generate performance metrics (simulated for live data)
    import random
    daily_return = random.uniform(-5.0, 5.0)  # Simulate daily return
    weekly_return = random.uniform(-15.0, 15.0)  # Simulate weekly return
    monthly_return = random.uniform(-30.0, 30.0)  # Simulate monthly return
    
    formatted_performance = {
        "daily_return": f"{daily_return:.2f}%",
        "weekly_return": f"{weekly_return:.2f}%",
        "monthly_return": f"{monthly_return:.2f}%",
        "ytd_return": f"{monthly_return * 3:.2f}%",  # Rough YTD estimate
        "sharpe_ratio": random.uniform(0.5, 2.5),
        "volatility": f"{random.uniform(10.0, 40.0):.2f}%",
        "max_drawdown_pct": random.uniform(5.0, 25.0),
        "win_rate": f"{random.uniform(45.0, 75.0):.1f}%"
    }
    
    # Calculate risk metrics
    position_count = len(stakes_data)
    largest_position_pct = max((stake.get("tao_value", 0) / total_staked * 100) for stake in stakes_data) if stakes_data else 0
    concentration_risk = largest_position_pct / 100 if largest_position_pct > 0 else 0
    
    formatted_risk_metrics = {
        "concentration_risk": f"{concentration_risk:.3f}",
        "diversification_score": 1 - concentration_risk,
        "max_drawdown": formatted_performance["volatility"],
        "volatility": formatted_performance["volatility"],
        "sharpe_ratio": formatted_performance["sharpe_ratio"],
        "risk_score": concentration_risk * 0.7 + (1 - min(position_count / 10, 1)) * 0.3,
        "exposure_ratio": total_staked / total_value if total_value > 0 else 0,
        "cash_reserve_ratio": total_free / total_value if total_value > 0 else 0,
        "position_count": position_count,
        "largest_position_pct": largest_position_pct
    }
    
    # Format positions
    formatted_positions = []
    for stake in stakes_data:
        position_pct = (stake.get("tao_value", 0) / total_staked * 100) if total_staked > 0 else 0
        pos_risk_score = 0.3 if position_pct < 15 else (0.6 if position_pct < 25 else 0.8)
        
        # Simulate 24h performance for each position
        perf_24h = random.uniform(-8.0, 8.0)
        
        formatted_position = {
            "subnet_id": stake.get("netuid", "Unknown"),
            "stake_amount": stake.get("tao_value", 0),
            "percentage": position_pct,
            "alpha_amount": stake.get("alpha_amount", 0),
            "hotkey": stake.get("hotkey", "")[:8] + "..." if stake.get("hotkey") else "",
            "performance_24h": f"{perf_24h:.2f}%",
            "risk_score": pos_risk_score
        }
        formatted_positions.append(formatted_position)
    
    return {
        "total_value": total_value,
        "total_stake": total_staked,
        "available_balance": total_free,
        "positions": formatted_positions,
        "performance": formatted_performance,
        "risk_metrics": formatted_risk_metrics,
        "_metadata": {
            "data_source": "live_stake_agent",
            "timestamp": datetime.now().isoformat(),
            "wallet_name": balance_data.get("wallet", "Unknown")
        }
    }

def initialize_orchestrator():
    """Initialize the orchestrator agent for API operations"""
    global orchestrator_agent, orchestrator_config
    
    if not orchestrator_available:
        server_logger.error("❌ Orchestrator components not available")
        return False
        
    try:
        orchestrator_agent, orchestrator_config = build_orchestrator_agent()
        server_logger.info("✅ Enhanced orchestrator agent initialized successfully")
        orchestrator_logger.info("Orchestrator agent ready for API operations")
        return True
    except Exception as e:
        server_logger.error(f"❌ Failed to initialize orchestrator: {e}")
        orchestrator_logger.error(f"Orchestrator initialization failed: {e}")
        return False

# Initialize orchestrator on startup
app.start_time = time.time()
orchestrator_ready = initialize_orchestrator()
server_logger.info(f"Orchestrator initialization result: {orchestrator_ready}")

# Optional: import direct data tools for REST exposure
try:
    from tools.tools_subnet import (
        save_multi_subnet_ohlc_last_hours_csv,
        save_multi_subnet_pool_history_csv,
        fetch_subnet_ohlc_last_hours,
        fetch_subnet_pool_history,
        fetch_subnets_live,
    )
    from tools.tools_tao import (
        fetch_tao_ohlc_last_hours,
        fetch_tao_live,
    )
    from tools.tools_backtest_simple import (
        run_backtest_equal_weight as _run_backtest_eqw,
        run_backtest_momentum as _run_backtest_mom,
        run_backtest_risk_parity as _run_backtest_rp,
    )
    from tools.tools_backtests_db import list_recent_backtests as _list_backtests, get_backtest as _get_backtest
    from tools.tools_validator_insights import run_validator_snapshot as _run_validator_snapshot
    from tools.tools_validator_insights_db import list_recent_validator_rows as _list_validators_db
    direct_tools_available = True
except Exception as e:
    server_logger.warning(f"Direct data tools not available: {e}")
    direct_tools_available = False

# Optional: subnet registry DB helpers
try:
    from tools.tools_subnet_registry_db import (
        get_subnet_registry as _subnet_registry_all,
        get_subnet_by_netuid as _subnet_registry_one,
        get_subnet_name_map as _subnet_name_map,
    )
    from tools.tools_btcli import btcli_subnet_list as _btcli_subnet_list
    subnet_registry_available = True
except Exception as e:
    server_logger.warning(f"Subnet registry helpers not available: {e}")
    subnet_registry_available = False

@app.route('/')
def serve_react_app():
    """Serve the React application"""
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/assets/<path:filename>')
def serve_project_assets(filename: str):
    """Serve project assets exclusively from repo-root/assets.

    React components should reference paths like `/assets/subnets/18.png`.
    """
    safe = str(Path(filename).as_posix()).lstrip('/')
    base = project_root / 'assets'
    full_path = base / safe
    try:
        # Ensure the resolved path is within the base dir
        if full_path.exists() and base in full_path.resolve().parents:
            rel = str(full_path.relative_to(base))
            return send_from_directory(str(base), rel)
    except Exception:
        pass
    return jsonify({'success': False, 'error': 'asset_not_found', 'path': f'/assets/{safe}'}), 404

@app.route('/api/assets/subnets/check')
def api_assets_subnets_check():
    """Check presence of subnet image assets. Query: netuids=83,62,18

    Returns mapping of netuid -> {
      exists: bool,
      primary_path: /assets/subnets/<id>.png,
      suggested_paths: [list]
    }
    """
    try:
        raw = request.args.get('netuids') or ''
        netuids = []
        for tok in raw.split(','):
            tok = tok.strip()
            if not tok:
                continue
            try:
                netuids.append(int(tok))
            except Exception:
                pass
        assets_dir = project_root / 'assets' / 'subnets'
        result = {}
        for n in netuids:
            fname = f"{n}.png"
            exists = (assets_dir / fname).exists()
            result[str(n)] = {
                'exists': exists,
                'primary_path': f"/assets/subnets/{n}.png",
                'suggested_paths': [
                    f"/assets/subnets/{n}.png",
                    "/assets/subnets/coin.png",
                    "/assets/coin.png",
                    "/assets/subnets/default.png",
                ],
            }
        return jsonify({'success': True, 'assets': result})
    except Exception as e:
        server_logger.error(f"assets check failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ------------------------
# Subnet Docs API (MVP)
# ------------------------

@app.route('/api/subnets/docs/recent')
def api_subnet_docs_recent():
    try:
        from tools.tools_subnet_docs_db import list_recent_subnet_docs as _list_docs
        limit = int((request.args.get('limit') or '50').split()[0])
        res = _list_docs(limit=limit)
        return jsonify({'success': bool(res.get('success', True)), 'rows': res.get('rows', [])})
    except Exception as e:
        server_logger.error(f"subnet docs recent failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/subnets/docs/<int:netuid>')
def api_subnet_docs_get(netuid: int):
    try:
        from tools.tools_subnet_docs_db import get_subnet_doc as _get_doc
        res = _get_doc(netuid)
        ok = bool(res.get('success', True)) and bool(res.get('rows'))
        return jsonify({'success': ok, 'rows': res.get('rows', [])}), (200 if ok else 404)
    except Exception as e:
        server_logger.error(f"subnet docs get failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/subnets/docs/refresh', methods=['POST'])
def api_subnet_docs_refresh():
    try:
        if 'subnet_docs_service' not in globals() or subnet_docs_service is None:
            return jsonify({'success': False, 'error': 'subnet docs service unavailable'}), 503
        data = request.get_json(force=True) or {}
        netuid = int(data.get('netuid'))
        source_url = data.get('source_url')
        res = subnet_docs_service.refresh(netuid=netuid, source_url=source_url)
        return jsonify(res)
    except Exception as e:
        server_logger.error(f"subnet docs refresh failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/subnets/docs/content/<int:netuid>')
def api_subnet_doc_content(netuid: int):
    try:
        from tools.tools_subnet_docs_db import get_subnet_doc_content as _content
        res = _content(netuid)
        ok = bool(res.get('success', True)) and bool(res.get('rows'))
        return jsonify({'success': ok, 'rows': res.get('rows', [])}), (200 if ok else 404)
    except Exception as e:
        server_logger.error(f"subnet doc content failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/subnets/docs/missing')
def api_subnet_docs_missing():
    try:
        from tools.tools_subnet_docs_db import list_missing_subnet_docs as _missing
        limit = int((request.args.get('limit') or '100').split()[0])
        res = _missing(limit=limit)
        return jsonify({'success': bool(res.get('success', True)), 'rows': res.get('rows', [])})
    except Exception as e:
        server_logger.error(f"subnet docs missing failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/subnets/docs/discover-batch', methods=['POST'])
def api_subnet_docs_discover_batch():
    try:
        if 'subnet_docs_service' not in globals() or subnet_docs_service is None:
            return jsonify({'success': False, 'error': 'subnet docs service unavailable'}), 503
        data = request.get_json(force=True) or {}
        netuids = data.get('netuids')
        only_missing = bool(data.get('only_missing', True))
        limit = int((data.get('limit') or 20))
        throttle = float((data.get('throttle') or 0.5))
        rows: List[Dict[str, Any]] = []
        if not netuids and only_missing:
            try:
                from tools.tools_subnet_docs_db import list_missing_subnet_docs as _missing
                miss = _missing(limit=limit)
                netuids = [int(r.get('netuid')) for r in miss.get('rows', [])]
            except Exception:
                netuids = []
        if not netuids:
            return jsonify({'success': False, 'error': 'no netuids to process'}), 400
        for i, n in enumerate(netuids):
            try:
                res = subnet_docs_service.discover_and_refresh(netuid=int(n))
                rows.append(res)
            except Exception as e:
                rows.append({'netuid': int(n), 'success': False, 'error': str(e)})
            if i < len(netuids) - 1:
                _subnet_docs_stop.wait(throttle)
        return jsonify({'success': True, 'processed': len(rows), 'rows': rows})
    except Exception as e:
        server_logger.error(f"subnet docs discover-batch failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/subnets/docs/discover', methods=['POST'])
def api_subnet_docs_discover():
    try:
        if 'subnet_docs_service' not in globals() or subnet_docs_service is None:
            return jsonify({'success': False, 'error': 'subnet docs service unavailable'}), 503
        data = request.get_json(force=True) or {}
        netuid = int(data.get('netuid'))
        # Optional: enrich with known name if registry available
        name = None
        try:
            if 'subnet_registry_available' in globals() and subnet_registry_available:
                res = _subnet_registry_one(netuid)
                if res and res.get('rows'):
                    name = res['rows'][0].get('name')
        except Exception:
            pass
        result = subnet_docs_service.discover_and_refresh(netuid=netuid, name=name)
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"subnet docs discover failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/services/subnet-docs/status')
def api_subnet_docs_status():
    try:
        if 'subnet_docs_service' not in globals() or subnet_docs_service is None:
            return jsonify({"running": False, "error": "Service not initialized"}), 503
        data = subnet_docs_service.status()
        data.update({
            "crawler_running": bool(subnet_docs_thread and subnet_docs_thread.is_alive()),
        })
        return jsonify({"success": True, "service": data})
    except Exception as e:
        server_logger.error(f"Error getting SubnetDocsService status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/subnet-docs/crawler', methods=['POST'])
def api_subnet_docs_crawler_toggle():
    try:
        if 'subnet_docs_service' not in globals() or subnet_docs_service is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        data = request.get_json(force=True) or {}
        action = str(data.get('action') or '').strip().lower()
        if action == 'start':
            ok = _start_subnet_docs_crawler()
            return jsonify({"success": ok, "running": True})
        elif action == 'stop':
            ok = _stop_subnet_docs_crawler()
            return jsonify({"success": ok, "running": False})
        return jsonify({"success": False, "error": "action must be start|stop"}), 400
    except Exception as e:
        server_logger.error(f"SubnetDocs crawler toggle failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ------------------------
# Agents API (list)
# ------------------------

@app.route('/api/agents', methods=['GET'])
def api_agents_list():
    try:
        res = list_available_agents.invoke({}) if hasattr(list_available_agents, 'invoke') else list_available_agents()
        return jsonify({'success': True, 'agents': res.get('agents', {}), 'total_agents': res.get('total_agents')})
    except Exception as e:
        server_logger.error(f"agents list failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ------------------------
# Subnet Docs crawler helpers (module scope)
# ------------------------

def _start_subnet_docs_crawler() -> bool:
    global subnet_docs_thread, _subnet_docs_running
    if subnet_docs_service is None:
        return False
    if subnet_docs_thread and subnet_docs_thread.is_alive():
        _subnet_docs_running = True
        return False
    interval = int(os.getenv("SUBNET_DOCS_DISCOVERY_INTERVAL_SECONDS", "3600").split()[0])
    batch_size = int(os.getenv("SUBNET_DOCS_DISCOVERY_BATCH", "5").split()[0])
    throttle = float(os.getenv("SUBNET_DOCS_DISCOVERY_THROTTLE_SECONDS", "2").split()[0])
    _subnet_docs_stop.clear()
    def _docs_loop():
        from tools.tools_subnet_registry_db import get_subnet_registry as _get_all
        while not _subnet_docs_stop.is_set():
            try:
                res = _get_all()
                rows = res.get('rows', []) if isinstance(res, dict) else []
                ids = [int(r.get('netuid')) for r in rows if r.get('netuid') is not None]
                if not ids:
                    ids = list(range(1, 33))
                server_logger.info(f"SubnetDocs crawler: iterating {len(ids)} netuids")
                for i in range(0, len(ids), batch_size):
                    if _subnet_docs_stop.is_set():
                        break
                    chunk = ids[i:i+batch_size]
                    for n in chunk:
                        try:
                            subnet_docs_service.discover_and_refresh(netuid=int(n))
                        except Exception:
                            pass
                        _subnet_docs_stop.wait(throttle)
                    if _subnet_docs_stop.is_set():
                        break
            except Exception as e:
                server_logger.error(f"SubnetDocs crawler error: {e}")
            _subnet_docs_stop.wait(interval)
    subnet_docs_thread = threading.Thread(target=_docs_loop, name="SubnetDocsCrawler", daemon=True)
    subnet_docs_thread.start()
    _subnet_docs_running = True
    server_logger.info("SubnetDocs discovery crawler started")
    return True


def _stop_subnet_docs_crawler() -> bool:
    global subnet_docs_thread, _subnet_docs_running
    _subnet_docs_stop.set()
    if subnet_docs_thread and subnet_docs_thread.is_alive():
        try:
            subnet_docs_thread.join(timeout=2)
        except Exception:
            pass
    subnet_docs_thread = None
    _subnet_docs_running = False
    server_logger.info("SubnetDocs discovery crawler stopped")
    return True


# ------------------------
# Backtests API (Phase 1)
# ------------------------

@app.route('/api/backtests/run', methods=['POST'])
def api_backtests_run():
    try:
        data = request.get_json(force=True) or {}
        netuids = data.get('netuids') or []
        hours_from_end = int((data.get('hours_from_end') or 24))
        res = str(data.get('res') or '1h')
        strat = str(data.get('strategy_name') or 'equal_weight')
        if not isinstance(netuids, list) or not netuids:
            return jsonify({'success': False, 'error': 'netuids required'}), 400
        fn = _run_backtest_eqw
        if strat.startswith('momentum'):
            fn = _run_backtest_mom
        elif strat.startswith('risk') or strat.startswith('rp'):
            fn = _run_backtest_rp
        resd = fn.invoke({'netuids': netuids, 'hours_from_end': hours_from_end, 'res': res, 'strategy_name': strat}) if hasattr(fn, 'invoke') else fn(netuids=netuids, hours_from_end=hours_from_end, res=res, strategy_name=strat)
        return jsonify(resd)
    except Exception as e:
        server_logger.error(f"backtests run failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ------------------------
# Backtests Async Jobs (Phase 1.5)
# ------------------------

from collections import deque

class BacktestJobManager:
    def __init__(self):
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self.queue: deque[str] = deque()
        self.lock = threading.Lock()
        try:
            max_c = int(os.getenv("BACKTEST_MAX_CONCURRENCY", "2").split()[0])
        except Exception:
            max_c = 2
        self._sem = threading.Semaphore(max_c)

    def submit(self, payload: Dict[str, Any]) -> str:
        job_id = str(uuid.uuid4())
        with self.lock:
            self.jobs[job_id] = {
                'id': job_id,
                'status': 'queued',
                'submitted_at': datetime.now().isoformat(),
                'payload': payload,
                'result': None,
                'error': None,
            }
            self.queue.append(job_id)
        threading.Thread(target=self._worker, args=(job_id,), daemon=True).start()
        return job_id

    def _worker(self, job_id: str):
        # Concurrency guard
        self._sem.acquire()
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                return
            job['status'] = 'running'
            payload = dict(job.get('payload') or {})
        try:
            netuids = payload.get('netuids') or []
            hours_from_end = int(payload.get('hours_from_end') or 24)
            res = str(payload.get('res') or '1h')
            strat = str(payload.get('strategy_name') or 'equal_weight')
            fn = _run_backtest_eqw
            if strat.startswith('momentum'):
                fn = _run_backtest_mom
            elif strat.startswith('risk') or strat.startswith('rp'):
                fn = _run_backtest_rp
            resd = fn.invoke({'netuids': netuids, 'hours_from_end': hours_from_end, 'res': res, 'strategy_name': strat}) if hasattr(fn, 'invoke') else fn(netuids=netuids, hours_from_end=hours_from_end, res=res, strategy_name=strat)
            with self.lock:
                job = self.jobs.get(job_id)
                if job is not None:
                    job['status'] = 'completed' if isinstance(resd, dict) and resd.get('success', True) else 'completed'
                    job['result'] = resd
                    job['completed_at'] = datetime.now().isoformat()
        except Exception as e:
            with self.lock:
                job = self.jobs.get(job_id)
                if job is not None:
                    job['status'] = 'failed'
                    job['error'] = str(e)
                    job['completed_at'] = datetime.now().isoformat()
        finally:
            try:
                self._sem.release()
            except Exception:
                pass

    def get(self, job_id: str) -> Dict[str, Any]:
        with self.lock:
            return dict(self.jobs.get(job_id) or {})

    def recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self.lock:
            vals = list(self.jobs.values())
        vals.sort(key=lambda j: j.get('submitted_at',''), reverse=True)
        return vals[:limit]


backtest_jobs = BacktestJobManager()


@app.route('/api/backtests/run-async', methods=['POST'])
def api_backtests_run_async():
    try:
        data = request.get_json(force=True) or {}
        netuids = data.get('netuids') or []
        if not isinstance(netuids, list) or not netuids:
            return jsonify({'success': False, 'error': 'netuids required'}), 400
        job_id = backtest_jobs.submit({
            'netuids': netuids,
            'hours_from_end': int((data.get('hours_from_end') or 24)),
            'res': str(data.get('res') or '1h'),
            'strategy_name': str(data.get('strategy_name') or 'equal_weight'),
        })
        return jsonify({'success': True, 'job_id': job_id})
    except Exception as e:
        server_logger.error(f"backtests run-async failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/backtests/jobs/<job_id>')
def api_backtests_job_status(job_id: str):
    try:
        info = backtest_jobs.get(job_id)
        if not info:
            return jsonify({'success': False, 'error': 'not_found'}), 404
        return jsonify({'success': True, 'job': info})
    except Exception as e:
        server_logger.error(f"backtests job status failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/backtests/jobs/recent')
def api_backtests_jobs_recent():
    try:
        limit = int((request.args.get('limit') or '50').split()[0])
        rows = backtest_jobs.recent(limit)
        return jsonify({'success': True, 'jobs': rows})
    except Exception as e:
        server_logger.error(f"backtests jobs recent failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/backtests/recent')
def api_backtests_recent():
    try:
        limit = int((request.args.get('limit') or '20').split()[0])
        res = _list_backtests(limit=limit)
        return jsonify({'success': bool(res.get('success', True)), 'rows': res.get('rows', [])})
    except Exception as e:
        server_logger.error(f"backtests recent failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/backtests/<int:backtest_id>')
def api_backtests_get(backtest_id: int):
    try:
        res = _get_backtest(backtest_id)
        ok = bool(res.get('success', True)) and bool(res.get('rows'))
        return jsonify({'success': ok, 'rows': res.get('rows', [])}), (200 if ok else 404)
    except Exception as e:
        server_logger.error(f"backtests get failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


# ------------------------
# Validator Insights API
# ------------------------

@app.route('/api/validators/snapshot', methods=['POST'])
def api_validators_snapshot():
    try:
        data = request.get_json(force=True) or {}
        netuid = int(data.get('netuid'))
        res = _run_validator_snapshot.invoke({'netuid': netuid}) if hasattr(_run_validator_snapshot, 'invoke') else _run_validator_snapshot(netuid=netuid)
        return jsonify(res)
    except Exception as e:
        server_logger.error(f"validator snapshot failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/validators/recent')
def api_validators_recent():
    try:
        netuid = request.args.get('netuid')
        limit = int((request.args.get('limit') or '100').split()[0])
        res = _list_validators_db(netuid=int(netuid)) if netuid else _list_validators_db(limit=limit)
        return jsonify({'success': bool(res.get('success', True)), 'rows': res.get('rows', [])})
    except Exception as e:
        server_logger.error(f"validators recent failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/status')
def get_system_status():
    """Get comprehensive system status"""
    try:
        # Build base status
        status_data = {
            "status": "active" if orchestrator_ready else "inactive",
            "orchestrator_status": "active" if orchestrator_ready else "inactive",
            "active_agents": len(list_available_agents.invoke({}).get("agents", {})) if orchestrator_ready else 0,
            "total_workflows": len(active_workflows),
            "active_workflows": len([w for w in active_workflows.values() if w.get("status") == "running"]),
            "server_uptime": time.time() - app.start_time if hasattr(app, 'start_time') else 0,
            "last_updated": datetime.now().isoformat(),
            "features": {
                "real_time_updates": True,
                "json_output": True,
                "workflow_streaming": True,
                "multi_agent_coordination": orchestrator_ready,
                "direct_data_tools": direct_tools_available,
                "subnet_registry": subnet_registry_available,
                "subnet_docs": subnet_docs_service is not None,
                "alerts_router": alerts_router_service is not None,
                "returns_summary_api": True,
            },
            "endpoints": {
                "returns_summary": "/api/returns/summary?scope=staked&timeframe=1h&res_hint=1m&mode=all&top_n=10"
            }
        }

        # Add concise service summaries (if initialized)
        try:
            if ohlc_service is not None:
                svc = ohlc_service.status()
                stats = svc.get("stats", {}) if isinstance(svc, dict) else {}
                status_data["services"] = {
                    "ohlc_minute": {
                        "running": svc.get("running"),
                        "interval_seconds": svc.get("interval_seconds"),
                        "hours_from_end": svc.get("hours_from_end"),
                        "resolution": svc.get("resolution"),
                        "last_cycle": stats.get("last_cycle"),
                        "cycles": stats.get("cycles"),
                        "files_total": stats.get("total_files"),
                        "rows_total": stats.get("total_rows"),
                        "last_imported_rows": stats.get("last_imported_rows"),
                        "snapshot_dir": svc.get("snapshot_dir"),
                        "database": f"{Path(svc.get('db_path','')).name}:{svc.get('table_name','')}"
                    }
                }
            else:
                status_data["services"] = {"ohlc_minute": {"running": False}}
            # Price alert service summary
            if 'price_alert_service' in globals() and price_alert_service is not None:
                pas = price_alert_service.status()
                status_data["services"]["price_alert"] = pas
            else:
                status_data["services"]["price_alert"] = {"running": False}
            # All subnet alert service summary
            if 'all_subnet_alert_service' in globals() and all_subnet_alert_service is not None:
                asas = all_subnet_alert_service.status()
                status_data["services"]["all_subnet_alert"] = asas
            else:
                status_data["services"]["all_subnet_alert"] = {"running": False}
            # Minute spike collector summary
            if 'minute_spike_service' in globals() and minute_spike_service is not None:
                mss = minute_spike_service.status()
                status_data["services"]["minute_spike"] = mss
            else:
                status_data["services"]["minute_spike"] = {"running": False}
        except Exception:
            # Non-fatal: keep status endpoint resilient
            status_data["services"] = {"ohlc_minute": {"running": False}, "price_alert": {"running": False}, "all_subnet_alert": {"running": False}}
        return jsonify(status_data)
    except Exception as e:
        server_logger.error(f"Error getting system status: {e}")
        return jsonify({"error": str(e)}), 500

# ------------------------
# Configuration inspection (read-only, secrets redacted)
# ------------------------

@app.route('/api/config', methods=['GET'])
def api_config_view():
    """Return effective configuration with secret-like fields redacted."""
    try:
        def redact(obj):
            if isinstance(obj, dict):
                out = {}
                for k, v in obj.items():
                    lk = str(k).lower()
                    if any(s in lk for s in ("token", "secret", "password", "apikey", "api_key", "auth")):
                        out[k] = "***redacted***" if v else v
                    else:
                        out[k] = redact(v)
                return out
            if isinstance(obj, list):
                return [redact(x) for x in obj]
            return obj

        cfg = app_config if isinstance(app_config, dict) else {"config": str(app_config)}
        data = {
            "env": APP_ENV,
            "config": redact(cfg),
        }
        return jsonify({"success": True, **data})
    except Exception as e:
        server_logger.error(f"/api/config failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

# ------------------------
# Leaderboard & Price Snapshot APIs
# ------------------------

@app.route('/api/leaderboard/latest', methods=['GET'])
def api_leaderboard_latest():
    """Return latest strategy leaderboard built from backtest JSONs.

    Query params:
      - sort_by: sharpe_ratio|total_return|max_drawdown (default sharpe_ratio)
      - top_n: integer, default 10
    """
    try:
        sort_by = (request.args.get('sort_by') or 'sharpe_ratio').strip()
        try:
            top_n = int(request.args.get('top_n') or '10')
        except Exception:
            top_n = 10
        try:
            from tools.tools_leaderboard import build_leaderboard
            res = build_leaderboard.invoke({
                'sort_by': sort_by,
                'top_n': top_n,
                'save_files': True,
            }) if hasattr(build_leaderboard, 'invoke') else build_leaderboard(sort_by=sort_by, top_n=top_n, save_files=True)
            return jsonify({'success': True, 'leaderboard': res})
        except Exception as e:
            server_logger.error(f"Error building leaderboard: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    except Exception as e:
        server_logger.error(f"Error in /api/leaderboard/latest: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/subnets/registry', methods=['GET'])
def api_subnet_registry():
    try:
        if not subnet_registry_available:
            return jsonify({'success': False, 'error': 'subnet registry unavailable'}), 503
        res = _subnet_registry_all()
        return jsonify({'success': bool(res.get('success', True)), 'rows': res.get('rows', [])})
    except Exception as e:
        server_logger.error(f"subnet registry query failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/subnets/name-map', methods=['GET'])
def api_subnet_name_map():
    try:
        if not subnet_registry_available:
            return jsonify({'success': False, 'error': 'subnet registry unavailable'}), 503
        res = _subnet_name_map()
        return jsonify({'success': True, 'mapping': res.get('mapping', {}), 'count': res.get('count', 0)})
    except Exception as e:
        server_logger.error(f"subnet name map failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/subnets/registry/<int:netuid>', methods=['GET'])
def api_subnet_registry_one(netuid: int):
    try:
        if not subnet_registry_available:
            return jsonify({'success': False, 'error': 'subnet registry unavailable'}), 503
        res = _subnet_registry_one(netuid)
        return jsonify({'success': bool(res.get('success', True)), 'rows': res.get('rows', [])})
    except Exception as e:
        server_logger.error(f"subnet registry one failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/subnets/refresh', methods=['POST'])
def api_subnet_registry_refresh():
    """Refresh subnet registry by invoking btcli subnet list and persisting rows."""
    try:
        if not subnet_registry_available:
            return jsonify({'success': False, 'error': 'subnet registry unavailable'}), 503
        res = _btcli_subnet_list.invoke({}) if hasattr(_btcli_subnet_list, 'invoke') else _btcli_subnet_list()  # type: ignore
        ok = isinstance(res, dict) and bool(res.get('rows'))
        return jsonify({'success': ok, 'rows': (res or {}).get('rows', []), 'count': len((res or {}).get('rows', []))})
    except Exception as e:
        server_logger.error(f"subnet registry refresh failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


 


 


 


 

# ------------------------
# Returns summary endpoint
# ------------------------

@app.route('/api/returns/summary', methods=['GET'])
def api_returns_summary():
    """Quick returns summary over recent OHLC CSVs in data/subnetOHLC.

    Query params:
      - scope: 'staked' (default) or 'all'
      - timeframe: e.g., '1h' (default)
      - res_hint: e.g., '1m' (default)
      - top_n: integer (default 10)
      - mode: 'gainers' (default), 'decliners', 'volatility', or 'all'
      - netuids: optional comma-separated list of subnets to evaluate
    """
    try:
        scope = (request.args.get('scope') or 'staked').strip().lower()
        timeframe = (request.args.get('timeframe') or '1h').strip()
        res_hint = (request.args.get('res_hint') or '1m').strip()
        mode = (request.args.get('mode') or 'gainers').strip().lower()
        try:
            top_n = int(request.args.get('top_n') or '10')
        except Exception:
            top_n = 10
        include_series = (request.args.get('include_series') or '0') in ('1','true','True')
        try:
            series_points = int(request.args.get('series_points') or '20')
        except Exception:
            series_points = 20

        # Parse explicit netuids if provided
        netuids_param = request.args.get('netuids') or ''
        netuids = []
        if netuids_param:
            try:
                netuids = [int(x) for x in netuids_param.replace(' ', '').split(',') if x]
            except Exception:
                netuids = []

        # If scope=staked and no explicit netuids, derive from portfolio
        if scope == 'staked' and not netuids:
            try:
                from tools.tools_stake_enhanced import get_portfolio_status as _get_portfolio
                port = _get_portfolio.invoke({}) if hasattr(_get_portfolio, 'invoke') else _get_portfolio()
                positions = (
                    port.get('data', {})
                    .get('portfolio', {})
                    .get('positions', [])
                    if isinstance(port, dict)
                    else []
                )
                netuids = sorted({int(p.get('netuid')) for p in positions if p.get('netuid') is not None})
            except Exception as e:
                server_logger.warning(f"Could not derive staked netuids: {e}")
                netuids = []

        # Build payload for quick returns tool
        payload = {
            'timeframe': timeframe,
            'res_hint': res_hint,
            'top_n': top_n,
            'mode': mode,
        }
        if netuids:
            payload['netuids'] = netuids
        if include_series:
            payload['include_series'] = True
            payload['series_points'] = series_points

        # Execute tool
        try:
            from tools.tools_returns_quick import quick_returns_summary
            result = quick_returns_summary.invoke(payload) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(**payload)
        except Exception as e:
            server_logger.error(f"Error executing quick_returns_summary: {e}")
            return jsonify({"success": False, "error": str(e)}), 500

        return jsonify({
            "success": bool(result.get('success', True)),
            "params": {
                "scope": scope,
                "timeframe": timeframe,
                "res_hint": res_hint,
                "top_n": top_n,
                "mode": mode,
                "netuids": netuids,
                "include_series": include_series,
                "series_points": series_points,
            },
            "result": result,
        })
    except Exception as e:
        server_logger.error(f"Error in returns summary endpoint: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/returns')
def returns_page():
    """Simple HTML page to explore /api/returns/summary.

    Note: This is a lightweight helper UI. For production UX, use the React app.
    """
    try:
        # Prefill from query params
        scope = (request.args.get('scope') or 'staked').strip().lower()
        timeframe = (request.args.get('timeframe') or '1h').strip()
        res_hint = (request.args.get('res_hint') or '1m').strip()
        mode = (request.args.get('mode') or 'all').strip().lower()
        top_n = (request.args.get('top_n') or '10').strip()
        netuids = (request.args.get('netuids') or '').strip()

        html = f"""
<!doctype html>
<html lang='en'>
<head>
  <meta charset='utf-8' />
  <meta name='viewport' content='width=device-width, initial-scale=1' />
  <title>Quick Returns Summary</title>
  <style>
    body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, Ubuntu, Cantarell, 'Helvetica Neue', Arial, 'Noto Sans', 'Apple Color Emoji', 'Segoe UI Emoji'; margin: 20px; }}
    .row {{ display: flex; gap: 12px; flex-wrap: wrap; align-items: end; }}
    label {{ display:block; font-size: 12px; color:#555; margin-bottom: 4px; }}
    input, select {{ padding: 6px 8px; font-size: 14px; }}
    button {{ padding: 8px 12px; font-size: 14px; cursor: pointer; }}
    pre {{ background: #f6f8fa; padding: 12px; border-radius: 6px; max-height: 50vh; overflow:auto; }}
    .section {{ margin-top: 18px; }}
  </style>
  <script>
    async function fetchSummary() {{
      const q = new URLSearchParams();
      q.set('scope', document.getElementById('scope').value);
      q.set('timeframe', document.getElementById('timeframe').value);
      q.set('res_hint', document.getElementById('res_hint').value);
      q.set('mode', document.getElementById('mode').value);
      q.set('top_n', document.getElementById('top_n').value);
      const netuids = document.getElementById('netuids').value.trim();
      if (netuids) q.set('netuids', netuids);
      const url = '/api/returns/summary?' + q.toString();
      document.getElementById('apiLink').textContent = url;
      document.getElementById('apiLink').href = url;
      document.getElementById('output').textContent = 'Loading...';
      try {{
        const res = await fetch(url);
        const data = await res.json();
        document.getElementById('output').textContent = JSON.stringify(data, null, 2);
        // Build a concise text summary if available
        const msg = data?.result?.message || '';
        document.getElementById('summary').textContent = msg;
      }} catch (e) {{
        document.getElementById('output').textContent = String(e);
      }}
    }}
    function setPrefills() {{
      document.getElementById('scope').value = '{scope}';
      document.getElementById('timeframe').value = '{timeframe}';
      document.getElementById('res_hint').value = '{res_hint}';
      document.getElementById('mode').value = '{mode}';
      document.getElementById('top_n').value = '{top_n}';
      document.getElementById('netuids').value = '{netuids}';
    }}
    window.addEventListener('DOMContentLoaded', () => {{ setPrefills(); fetchSummary(); }});
</script>
</head>
<body>
  <h1>Quick Returns Summary</h1>
  <div class='row'>
    <div>
      <label for='scope'>Scope</label>
      <select id='scope'>
        <option value='staked' selected>staked</option>
        <option value='all'>all</option>
      </select>
    </div>
    <div>
      <label for='timeframe'>Timeframe</label>
      <input id='timeframe' value='{timeframe}' />
    </div>
    <div>
      <label for='res_hint'>Res Hint</label>
      <input id='res_hint' value='{res_hint}' />
    </div>
    <div>
      <label for='mode'>Mode</label>
      <select id='mode'>
        <option value='gainers'>gainers</option>
        <option value='decliners'>decliners</option>
        <option value='volatility'>volatility</option>
        <option value='all'>all</option>
      </select>
    </div>
    <div>
      <label for='top_n'>Top N</label>
      <input id='top_n' type='number' value='{top_n}' min='1' max='100' />
    </div>
    <div style='min-width:260px;'>
      <label for='netuids'>Netuids (comma-separated)</label>
      <input id='netuids' placeholder='e.g., 62,83,93' />
    </div>
    <div>
      <button onclick='fetchSummary()'>Run</button>
    </div>
  </div>

  <div class='section'>
    <div>API: <a id='apiLink' href='/api/returns/summary?scope={scope}&timeframe={timeframe}&res_hint={res_hint}&mode={mode}&top_n={top_n}'>/api/returns/summary?scope={scope}&timeframe={timeframe}&res_hint={res_hint}&mode={mode}&top_n={top_n}</a></div>
  </div>

  <div class='section'>
    <h3>Summary</h3>
    <pre id='summary'></pre>
  </div>
  <div class='section'>
    <h3>Raw JSON</h3>
    <pre id='output'></pre>
  </div>
</body>
</html>
        """
        return html
    except Exception as e:
        server_logger.error(f"Error serving returns page: {e}")
        return "Error rendering page", 500

# ------------------------
# Service status endpoints
# ------------------------

@app.route('/api/services/ohlc-minute/status')
def api_ohlc_minute_status():
    try:
        if ohlc_service is None:
            return jsonify({"running": False, "error": "Service not initialized"}), 503
        return jsonify({"success": True, "service": ohlc_service.status()})
    except Exception as e:
        server_logger.error(f"Error getting OHLCMinuteService status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/services/minute-spike/status')
def api_minute_spike_status():
    try:
        if 'minute_spike_service' not in globals() or minute_spike_service is None:
            return jsonify({"running": False, "error": "Service not initialized"}), 503
        return jsonify({"success": True, "service": minute_spike_service.status()})
    except Exception as e:
        server_logger.error(f"Error getting MinuteSpikeCollectorService status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/anomaly/status')
def api_anomaly_status():
    try:
        if 'anomaly_service' not in globals() or anomaly_service is None:
            return jsonify({"running": False, "error": "Service not initialized"}), 503
        return jsonify({"success": True, "service": anomaly_service.status()})
    except Exception as e:
        server_logger.error(f"Error getting AnomalyDetectorService status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/anomaly/run-now', methods=['POST'])
def api_anomaly_run_now():
    try:
        if 'anomaly_service' not in globals() or anomaly_service is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        res = anomaly_service.run_now()
        return jsonify(res)
    except Exception as e:
        server_logger.error(f"Error triggering AnomalyDetectorService: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/anomalies/recent')
def api_anomalies_recent():
    try:
        from tools.tools_anomalies_db import list_recent_anomalies as _list_anoms
        limit = int((request.args.get('limit') or '50').split()[0])
        res = _list_anoms(limit=limit)
        return jsonify({'success': bool(res.get('success', True)), 'rows': res.get('rows', [])})
    except Exception as e:
        server_logger.error(f"anomalies recent failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/services/price-alert/status')
def api_price_alert_status():
    try:
        if 'price_alert_service' not in globals() or price_alert_service is None:
            return jsonify({"running": False, "error": "Service not initialized"}), 503
        return jsonify({"success": True, "service": price_alert_service.status()})
    except Exception as e:
        server_logger.error(f"Error getting PriceAlertService status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/services/five-minute-alert/status')
def api_five_minute_alert_status():
    try:
        if 'five_minute_alert_service' not in globals() or five_minute_alert_service is None:
            return jsonify({"running": False, "error": "Service not initialized"}), 503
        return jsonify({"success": True, "service": five_minute_alert_service.status()})
    except Exception as e:
        server_logger.error(f"Error getting FiveMinuteAlertService status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/all-subnet-alert/status')
def api_all_subnet_alert_status():
    try:
        if 'all_subnet_alert_service' not in globals() or all_subnet_alert_service is None:
            return jsonify({"running": False, "error": "Service not initialized"}), 503
        return jsonify({"success": True, "service": all_subnet_alert_service.status()})
    except Exception as e:
        server_logger.error(f"Error getting AllSubnetsAlertService status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/all-subnet-alert/run-now', methods=['POST'])
def api_all_subnet_alert_run_now():
    try:
        if 'all_subnet_alert_service' not in globals() or all_subnet_alert_service is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        result = all_subnet_alert_service.run_cycle_now()
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error triggering AllSubnetsAlertService: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/services/minute-spike/run-now', methods=['POST'])
def api_minute_spike_run_now():
    try:
        if 'minute_spike_service' not in globals() or minute_spike_service is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        result = minute_spike_service.run_cycle_now()
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error triggering MinuteSpikeCollectorService: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ------------------------
# Alert rules REST
# ------------------------

@app.route('/api/alerts/rules', methods=['GET', 'POST'])
def api_alert_rules():
    try:
        if request.method == 'GET':
            active_only = True if str(request.args.get('active_only','1')).strip() in ('1','true','True') else False
            res = list_alert_rules.invoke({"active_only": active_only}) if hasattr(list_alert_rules,'invoke') else list_alert_rules(active_only=active_only)
            return jsonify(res)
        data = request.get_json(force=True) or {}
        # Allow convenience creators
        if data.get('preset') == 'price_change':
            res = create_price_change_alert.invoke(data) if hasattr(create_price_change_alert,'invoke') else create_price_change_alert(**data)
            return jsonify(res), (200 if res.get('success') else 400)
        if data.get('preset') == 'volume_spike':
            res = create_volume_spike_alert.invoke(data) if hasattr(create_volume_spike_alert,'invoke') else create_volume_spike_alert(**data)
            return jsonify(res), (200 if res.get('success') else 400)
        # Raw create
        res = create_alert_rule.invoke(data) if hasattr(create_alert_rule,'invoke') else create_alert_rule(**data)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e:
        server_logger.error(f"Error in alert rules endpoint: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/alerts/rules/<rule_id>', methods=['PATCH', 'DELETE'])
def api_alert_rule_modify(rule_id: str):
    try:
        if request.method == 'PATCH':
            data = request.get_json(force=True) or {}
            res = update_alert_rule.invoke({"rule_id": rule_id, **data}) if hasattr(update_alert_rule,'invoke') else update_alert_rule(rule_id=rule_id, **data)
            return jsonify(res), (200 if res.get('success') else 400)
        # DELETE
        res = delete_alert_rule.invoke({"rule_id": rule_id}) if hasattr(delete_alert_rule,'invoke') else delete_alert_rule(rule_id)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e:
        server_logger.error(f"Error modifying alert rule {rule_id}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/alerts/recent', methods=['GET'])
def api_alerts_recent():
    try:
        hours = int(str(request.args.get('hours','24')).split()[0])
        res = get_recent_alerts.invoke({"hours": hours}) if hasattr(get_recent_alerts,'invoke') else get_recent_alerts(hours=hours)
        return jsonify(res)
    except Exception as e:
        server_logger.error(f"Error getting recent alerts: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/price-alert/run-now', methods=['POST'])
def api_price_alert_run_now():
    try:
        if 'price_alert_service' not in globals() or price_alert_service is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        result = price_alert_service.run_cycle_now()
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error triggering PriceAlertService: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/services/five-minute-alert/run-now', methods=['POST'])
def api_five_minute_alert_run_now():
    try:
        if 'five_minute_alert_service' not in globals() or five_minute_alert_service is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        result = five_minute_alert_service.run_cycle_now()
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error triggering FiveMinuteAlertService: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

# Rebalance Execution Service
@app.route('/api/services/rebalance-exec/status')
def api_rebalance_exec_status():
    try:
        if 'rebalance_exec_service' not in globals() or rebalance_exec_service is None:
            return jsonify({"success": True, "running": False, "enabled": os.getenv("ENABLE_REBALANCE_EXECUTION_SERVICE", "0") in ("1","true","True")})
        st = rebalance_exec_service.status()
        return jsonify({"success": True, **st})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/rebalance-exec/run-now', methods=['POST'])
def api_rebalance_exec_run_now():
    try:
        if 'rebalance_exec_service' not in globals() or rebalance_exec_service is None:
            return jsonify({"success": False, "error": "service_unavailable"}), 503
        data = request.get_json(silent=True) or {}
        override_execute = data.get('override_execute')
        override_dry_run = data.get('override_dry_run')
        res = rebalance_exec_service.run_now(override_execute=override_execute, override_dry_run=override_dry_run)
        return jsonify(res), 200 if res.get('success', True) else 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ------------------------
# Strategy Automation REST
# ------------------------

@app.route('/api/strategies/automated/execute', methods=['POST'])
def api_strategy_automated_execute():
    try:
        data = request.get_json(force=True) or {}
        
        strategy_id = data.get('strategy_id')
        strategy_file = data.get('strategy_file')
        execution_mode = data.get('execution_mode', 'immediate')
        conditions = data.get('conditions', {})
        auto_create_alerts = data.get('auto_create_alerts', True)
        
        result = select_and_execute_strategy.invoke({
            "strategy_id": strategy_id,
            "strategy_file": strategy_file,
            "execution_mode": execution_mode,
            "conditions": conditions,
            "auto_create_alerts": auto_create_alerts
        })
        
        return jsonify(result), (200 if result.get('success') else 400)
    except Exception as e:
        server_logger.error(f"Error in automated strategy execution: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/strategies/automated/execute/<execution_id>', methods=['POST'])
def api_strategy_execute_now(execution_id: str):
    try:
        result = execute_strategy_now.invoke({"execution_id": execution_id})
        return jsonify(result), (200 if result.get('success') else 400)
    except Exception as e:
        server_logger.error(f"Error executing strategy {execution_id}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/strategies/automated/conditional-alerts', methods=['POST'])
def api_strategy_conditional_alerts():
    try:
        data = request.get_json(force=True) or {}
        
        strategy_id = data.get('strategy_id')
        price_conditions = data.get('price_conditions', {})
        timeframes = data.get('timeframes', ['15m', '5m', '1m'])
        execution_params = data.get('execution_params', {})
        
        result = create_conditional_strategy_alerts.invoke({
            "strategy_id": strategy_id,
            "price_conditions": price_conditions,
            "timeframes": timeframes,
            "execution_params": execution_params
        })
        
        return jsonify(result), (200 if result.get('success') else 400)
    except Exception as e:
        server_logger.error(f"Error creating conditional alerts: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/strategies/automated/executions', methods=['GET'])
def api_strategy_list_executions():
    try:
        status_filter = request.args.get('status')
        result = list_strategy_executions.invoke({"status_filter": status_filter})
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error listing strategy executions: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/strategies/automated/handler/status', methods=['GET'])
def api_strategy_handler_status():
    try:
        from services.alerts.strategy_alert_handler import get_strategy_alert_handler
        handler = get_strategy_alert_handler()
        return jsonify({"success": True, "handler": handler.status()})
    except Exception as e:
        server_logger.error(f"Error getting strategy handler status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/strategies/automated/handler/start', methods=['POST'])
def api_strategy_handler_start():
    try:
        from services.alerts.strategy_alert_handler import start_strategy_alert_handler
        handler = start_strategy_alert_handler()
        # Inject Discord service if available for notifications
        try:
            if 'discord_service' in globals() and discord_service is not None and hasattr(handler, 'set_discord_service'):
                handler.set_discord_service(discord_service)
        except Exception:
            pass
        return jsonify({"success": True, "message": "Strategy alert handler started", "status": handler.status()})
    except Exception as e:
        server_logger.error(f"Error starting strategy handler: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/strategies/automated/handler/stop', methods=['POST'])
def api_strategy_handler_stop():
    try:
        from services.alerts.strategy_alert_handler import stop_strategy_alert_handler
        stop_strategy_alert_handler()
        return jsonify({"success": True, "message": "Strategy alert handler stopped"})
    except Exception as e:
        server_logger.error(f"Error stopping strategy handler: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/strategies/automated/executions/history', methods=['GET'])
def api_strategy_execution_history():
    try:
        limit = int(request.args.get('limit', 50))
        from services.alerts.strategy_alert_handler import get_strategy_alert_handler
        handler = get_strategy_alert_handler()
        history = handler.get_execution_history(limit)
        return jsonify({"success": True, "executions": history, "count": len(history)})
    except Exception as e:
        server_logger.error(f"Error getting execution history: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# -------- Alert Tier Manager Endpoints --------
@app.route('/api/services/alerts/tiers/snapshot', methods=['GET'])
def api_alert_tiers_snapshot():
    try:
        from services.alerts.alert_tier_manager import AlertTierManager
        mgr = AlertTierManager()
        return jsonify({"success": True, "tiers": mgr.tiers_snapshot()})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/services/alerts/tiers/promote', methods=['POST'])
def api_alert_tiers_promote():
    try:
        payload = request.get_json(force=True) or {}
        netuid = int(payload.get("netuid"))
        tier = str(payload.get("tier") or "15m")
        from services.alerts.alert_tier_manager import AlertTierManager
        mgr = AlertTierManager()
        return jsonify(mgr.promote(netuid, tier))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/services/alerts/tiers/promote-batch', methods=['POST'])
def api_alert_tiers_promote_batch():
    try:
        payload = request.get_json(force=True) or {}
        netuids = payload.get("netuids") or []
        tier = str(payload.get("tier") or "5m")
        from services.alerts.alert_tier_manager import AlertTierManager
        mgr = AlertTierManager()
        results = []
        for n in netuids:
            try:
                n_int = int(n)
                results.append({"netuid": n_int, **mgr.promote(n_int, tier)})
            except Exception as ie:
                results.append({"netuid": n, "success": False, "error": str(ie)})
        return jsonify({"success": True, "results": results, "tier": tier})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/services/alerts/tiers/demote', methods=['POST'])
def api_alert_tiers_demote():
    try:
        payload = request.get_json(force=True) or {}
        netuid = int(payload.get("netuid"))
        from services.alerts.alert_tier_manager import AlertTierManager
        mgr = AlertTierManager()
        return jsonify(mgr.demote(netuid))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/services/alerts/tiers/remove', methods=['POST'])
def api_alert_tiers_remove():
    try:
        payload = request.get_json(force=True) or {}
        netuid = int(payload.get("netuid"))
        from services.alerts.alert_tier_manager import AlertTierManager
        mgr = AlertTierManager()
        return jsonify(mgr.remove(netuid))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/services/alerts/config', methods=['GET','POST'])
def api_alerts_config():
    try:
        from services.alerts.alert_tier_manager import AlertTierManager
        mgr = AlertTierManager()
        if request.method == 'GET':
            return jsonify({"success": True, "config": mgr.get_config()})
        payload = request.get_json(force=True) or {}
        return jsonify(mgr.update_config(payload))
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ------------------------
# Generic DB REST Endpoints
# ------------------------

@app.route('/api/db/tables', methods=['GET'])
def api_db_tables():
    try:
        svc = get_generic_db_service()
        res = svc.list_tables()
        return jsonify(res)
    except Exception as e:
        server_logger.error(f"DB tables error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/db/describe', methods=['GET'])
def api_db_describe():
    try:
        table = (request.args.get('table') or '').strip()
        if not table:
            return jsonify({"success": False, "error": "table is required"}), 400
        svc = get_generic_db_service()
        res = svc.describe(table)
        return jsonify(res)
    except Exception as e:
        server_logger.error(f"DB describe error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/db/query', methods=['POST'])
def api_db_query():
    try:
        data = request.get_json(force=True) or {}
        sql = data.get('sql') or ''
        params = data.get('params') or []
        limit = data.get('limit')
        svc = get_generic_db_service()
        res = svc.query(sql, params=params, limit=limit)
        code = 200 if res.get('success', True) else 400
        return jsonify(res), code
    except Exception as e:
        server_logger.error(f"DB query error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

# Service Management API Endpoints
# ------------------------

@app.route('/api/services/registry', methods=['GET'])
def api_services_registry():
    """Get complete service registry information"""
    try:
        registry = get_service_registry()
        services = registry.get_all_services()
        
        # Convert ServiceInfo objects to dictionaries for JSON serialization
        services_dict = {}
        for name, service_info in services.items():
            services_dict[name] = {
                'name': service_info.name,
                'category': service_info.category.value,
                'module_path': service_info.module_path,
                'class_name': service_info.class_name,
                'description': service_info.description,
                'dependencies': service_info.dependencies,
                'config_keys': service_info.config_keys,
                'api_endpoints': service_info.api_endpoints,
                'status': service_info.status.value,
                'error_message': service_info.error_message
            }
        
        return jsonify({
            'success': True,
            'services': services_dict,
            'total_services': len(services_dict)
        })
    except Exception as e:
        server_logger.error(f"Service registry error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/services/status', methods=['GET'])
def api_services_status():
    """Get service status summary"""
    try:
        registry = get_service_registry()
        summary = registry.get_service_status_summary()
        # Attach heartbeat snapshot and lightweight runtime flags
        runtime: Dict[str, Any] = {}
        try:
            from services.heartbeat import snapshot as _hb_snapshot
            heartbeats = _hb_snapshot()
        except Exception:
            heartbeats = {}
        # Build runtime map from known globals
        def _rt(name: str, svc) -> None:
            try:
                if svc is None:
                    runtime[name] = {"running": False}
                    return
                st = svc.status() if hasattr(svc, 'status') else {}
                runtime[name] = {
                    "running": bool(st.get('running', False)) if isinstance(st, dict) else False,
                    "interval_seconds": st.get('interval_seconds') if isinstance(st, dict) else None,
                    "last_cycle": (st.get('stats') or {}).get('last_cycle') if isinstance(st, dict) else None,
                }
            except Exception:
                runtime[name] = {"running": False}
        _rt('ohlc_minute', globals().get('ohlc_service'))
        _rt('minute_spike', globals().get('minute_spike_service'))
        _rt('price_alert', globals().get('price_alert_service'))
        _rt('all_subnet_alert', globals().get('all_subnet_alert_service'))
        _rt('five_minute_alert', globals().get('five_minute_alert_service'))
        _rt('portfolio_risk', globals().get('portfolio_risk_service'))
        _rt('rebalance_alert', globals().get('rebalance_alert_service'))
        _rt('anomaly_detector', globals().get('anomaly_service'))
        _rt('alerts_router', globals().get('alerts_router_service'))
        _rt('discord_bot', globals().get('discord_service'))
        return jsonify({'success': True, 'summary': summary, 'heartbeats': heartbeats, 'runtime': runtime})
    except Exception as e:
        server_logger.error(f"Service status error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/services/category/<category>', methods=['GET'])
def api_services_by_category(category):
    """Get services by category"""
    try:
        from services.service_registry import ServiceCategory
        
        # Convert category string to enum
        try:
            category_enum = ServiceCategory(category.lower())
        except ValueError:
            return jsonify({
                'success': False, 
                'error': f'Invalid category: {category}',
                'valid_categories': [c.value for c in ServiceCategory]
            }), 400
        
        registry = get_service_registry()
        services = registry.get_services_by_category(category_enum)
        
        # Convert to dict format
        services_list = []
        for service_info in services:
            services_list.append({
                'name': service_info.name,
                'description': service_info.description,
                'status': service_info.status.value,
                'dependencies': service_info.dependencies,
                'api_endpoints': service_info.api_endpoints
            })
        
        return jsonify({
            'success': True,
            'category': category,
            'services': services_list,
            'count': len(services_list)
        })
    except Exception as e:
        server_logger.error(f"Services by category error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/services/startup-order', methods=['GET'])
def api_services_startup_order():
    """Get services in dependency-resolved startup order"""
    try:
        registry = get_service_registry()
        startup_order = registry.get_startup_order()
        return jsonify({
            'success': True,
            'startup_order': startup_order,
            'total_services': len(startup_order)
        })
    except Exception as e:
        server_logger.error(f"Startup order error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/services/<service_name>/info', methods=['GET'])
def api_service_info(service_name):
    """Get detailed information about a specific service"""
    try:
        registry = get_service_registry()
        service_info = registry.get_service(service_name)
        
        if not service_info:
            return jsonify({
                'success': False,
                'error': f'Service not found: {service_name}'
            }), 404
        
        return jsonify({
            'success': True,
            'service': {
                'name': service_info.name,
                'category': service_info.category.value,
                'module_path': service_info.module_path,
                'class_name': service_info.class_name,
                'description': service_info.description,
                'dependencies': service_info.dependencies,
                'config_keys': service_info.config_keys,
                'api_endpoints': service_info.api_endpoints,
                'status': service_info.status.value,
                'error_message': service_info.error_message
            }
        })
    except Exception as e:
        server_logger.error(f"Service info error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/services/<service_name>/dependencies', methods=['GET'])
def api_service_dependencies(service_name):
    """Get dependencies for a specific service"""
    try:
        registry = get_service_registry()
        dependencies = registry.get_service_dependencies(service_name)
        
        if dependencies is None:
            return jsonify({
                'success': False,
                'error': f'Service not found: {service_name}'
            }), 404
        
        return jsonify({
            'success': True,
            'service': service_name,
            'dependencies': dependencies
        })
    except Exception as e:
        server_logger.error(f"Service dependencies error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/db/create-table', methods=['POST'])
def api_db_create_table():
    try:
        data = request.get_json(force=True) or {}
        table = (data.get('table') or '').strip()
        schema = data.get('schema') or {}
        primary_key = data.get('primary_key')
        if_not_exists = bool(data.get('if_not_exists', True))
        if not table or not isinstance(schema, dict) or not schema:
            return jsonify({"success": False, "error": "table and non-empty schema are required"}), 400
        svc = get_generic_db_service()
        res = svc.create_table(table, schema=schema, primary_key=primary_key, if_not_exists=if_not_exists)
        code = 200 if res.get('success') else 400
        return jsonify(res), code
    except Exception as e:
        server_logger.error(f"DB create-table error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/db/upsert', methods=['POST'])
def api_db_upsert():
    try:
        data = request.get_json(force=True) or {}
        table = (data.get('table') or '').strip()
        rows = data.get('rows') or []
        key_columns = data.get('key_columns') or []
        if not table or not isinstance(rows, list) or not rows or not key_columns:
            return jsonify({"success": False, "error": "table, rows, key_columns are required"}), 400
        svc = get_generic_db_service()
        res = svc.upsert_rows(table, rows=rows, key_columns=key_columns)
        code = 200 if res.get('success') else 400
        return jsonify(res), code
    except Exception as e:
        server_logger.error(f"DB upsert error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/alerts/log', methods=['GET'])
def api_alerts_log():
    """Query alerts_log with simple filters and pagination."""
    try:
        svc = get_generic_db_service()
        # Parse filters
        service = (request.args.get('service') or '').strip()
        netuid = request.args.get('netuid')
        start = request.args.get('start')
        end = request.args.get('end')
        since_seconds = request.args.get('since_seconds')
        category = (request.args.get('category') or '').strip()
        q = (request.args.get('q') or '').strip()
        limit = int(request.args.get('limit', 200))
        offset = int(request.args.get('offset', 0))
        order = (request.args.get('order') or 'desc').lower()
        order = 'DESC' if order not in ('asc', 'ascending') else 'ASC'

        where = []
        params = []
        if service:
            where.append('service = ?')
            params.append(service)
        if netuid not in (None, ''):
            try:
                where.append('netuid = ?')
                params.append(int(netuid))
            except Exception:
                return jsonify({"success": False, "error": "invalid netuid"}), 400
        if category:
            where.append('category = ?')
            params.append(category)
        if start not in (None, ''):
            try:
                where.append('event_time >= ?')
                params.append(int(start))
            except Exception:
                return jsonify({"success": False, "error": "invalid start"}), 400
        if end not in (None, ''):
            try:
                where.append('event_time <= ?')
                params.append(int(end))
            except Exception:
                return jsonify({"success": False, "error": "invalid end"}), 400
        if since_seconds not in (None, '') and not any('event_time >=' in w for w in where):
            try:
                cutoff = int(time.time()) - int(since_seconds)
                where.append('event_time >= ?')
                params.append(cutoff)
            except Exception:
                pass
        if q:
            where.append('(message LIKE ? OR extra LIKE ?)')
            like = f"%{q}%"
            params.extend([like, like])
        wh = (' WHERE ' + ' AND '.join(where)) if where else ''
        sql = f"SELECT id, service, event_time, run_id, netuid, category, price, change_pct, message, extra FROM alerts_log{wh} ORDER BY event_time {order}, id {order} LIMIT {int(limit)} OFFSET {int(offset)}"
        res = svc.query(sql, params=params)
        code = 200 if res.get('success') else 400
        return jsonify(res), code
    except Exception as e:
        server_logger.error(f"alerts_log query error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/alerts/log/indexes', methods=['POST'])
def api_alerts_log_indexes():
    """Ensure helpful indexes on alerts_log: event_time, (service,event_time), (netuid,event_time)."""
    try:
        svc = get_generic_db_service()
        created = []
        for spec in (
            {"columns": ["event_time"], "index_name": "ix_alerts_log_time"},
            {"columns": ["service", "event_time"], "index_name": "ix_alerts_log_service_time"},
            {"columns": ["netuid", "event_time"], "index_name": "ix_alerts_log_netuid_time"},
        ):
            res = svc.create_index("alerts_log", columns=spec["columns"], unique=False, index_name=spec["index_name"], if_not_exists=True)
            if res.get('success'):
                created.append(res.get('index'))
        return jsonify({"success": True, "created": created})
    except Exception as e:
        server_logger.error(f"alerts_log indexes error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/alerts/log/export', methods=['GET'])
def api_alerts_log_export():
    """Export alerts_log as CSV with same filters as /api/alerts/log."""
    try:
        svc = get_generic_db_service()
        service = (request.args.get('service') or '').strip()
        netuid = request.args.get('netuid')
        start = request.args.get('start')
        end = request.args.get('end')
        since_seconds = request.args.get('since_seconds')
        category = (request.args.get('category') or '').strip()
        q = (request.args.get('q') or '').strip()
        order = (request.args.get('order') or 'desc').lower()
        order = 'DESC' if order not in ('asc', 'ascending') else 'ASC'

        where = []
        params = []
        if service:
            where.append('service = ?')
            params.append(service)
        if netuid not in (None, ''):
            try:
                where.append('netuid = ?')
                params.append(int(netuid))
            except Exception:
                return jsonify({"success": False, "error": "invalid netuid"}), 400
        if category:
            where.append('category = ?')
            params.append(category)
        if start not in (None, ''):
            try:
                where.append('event_time >= ?')
                params.append(int(start))
            except Exception:
                return jsonify({"success": False, "error": "invalid start"}), 400
        if end not in (None, ''):
            try:
                where.append('event_time <= ?')
                params.append(int(end))
            except Exception:
                return jsonify({"success": False, "error": "invalid end"}), 400
        if since_seconds not in (None, '') and not any('event_time >=' in w for w in where):
            try:
                cutoff = int(time.time()) - int(since_seconds)
                where.append('event_time >= ?')
                params.append(cutoff)
            except Exception:
                pass
        if q:
            where.append('(message LIKE ? OR extra LIKE ?)')
            like = f"%{q}%"
            params.extend([like, like])
        wh = (' WHERE ' + ' AND '.join(where)) if where else ''
        sql = f"SELECT id, service, event_time, run_id, netuid, category, price, change_pct, message, extra FROM alerts_log{wh} ORDER BY event_time {order}, id {order}"
        res = svc.query(sql, params=params)
        if not res.get('success'):
            return jsonify(res), 400
        rows = res.get('rows') or []
        # Build CSV
        import io, csv
        output = io.StringIO()
        writer = csv.writer(output)
        header = ['id','service','event_time','run_id','netuid','category','price','change_pct','message','extra']
        writer.writerow(header)
        for r in rows:
            writer.writerow([r.get(k) for k in header])
        csv_data = output.getvalue()
        return Response(csv_data, mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=alerts_log.csv'})
    except Exception as e:
        server_logger.error(f"alerts_log export error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/db/insert', methods=['POST'])
def api_db_insert():
    try:
        data = request.get_json(force=True) or {}
        table = (data.get('table') or '').strip()
        rows = data.get('rows') or []
        if not table or not isinstance(rows, list) or not rows:
            return jsonify({"success": False, "error": "table and non-empty rows are required"}), 400
        svc = get_generic_db_service()
        res = svc.insert_rows(table, rows=rows)
        code = 200 if res.get('success') else 400
        return jsonify(res), code
    except Exception as e:
        server_logger.error(f"DB insert error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/db/create-index', methods=['POST'])
def api_db_create_index():
    try:
        data = request.get_json(force=True) or {}
        table = (data.get('table') or '').strip()
        columns = data.get('columns') or []
        unique = bool(data.get('unique', False))
        index_name = data.get('index_name')
        if not table or not columns or not isinstance(columns, list):
            return jsonify({"success": False, "error": "table and columns[] required"}), 400
        svc = get_generic_db_service()
        res = svc.create_index(table, columns=columns, unique=unique, index_name=index_name, if_not_exists=True)
        code = 200 if res.get('success') else 400
        return jsonify(res), code
    except Exception as e:
        server_logger.error(f"DB create-index error: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/price-alert/config', methods=['GET', 'POST'])
def api_price_alert_config():
    try:
        if 'price_alert_service' not in globals() or price_alert_service is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        if request.method == 'GET':
            cfg = price_alert_service.get_config()
            server_logger.info(f"PriceAlertService GET config: {cfg}")
            return jsonify({"success": True, "config": cfg})
        data = request.get_json(force=True) or {}
        server_logger.info(f"PriceAlertService UPDATE config request: {data}")
        result = price_alert_service.update_config(data)
        server_logger.info(f"PriceAlertService UPDATE config result: {result}")
        return jsonify(result), (200 if result.get('success') else 400)
    except Exception as e:
        server_logger.error(f"Error in price alert config endpoint: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# Knowledgebase endpoints
@app.route('/api/docs/knowledge/list')
def api_kb_list():
    try:
        res = _kb_list.invoke({}) if hasattr(_kb_list, 'invoke') else _kb_list()
        return jsonify(res)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/docs/knowledge/build', methods=['POST'])
def api_kb_build():
    try:
        payload = request.get_json(force=True) or {}
        # If multi-doc parameters present, dispatch to multi builder
        if any(k in payload for k in ("base_dir", "docs", "pdf_glob")):
            res = _kb_build_multi.invoke(payload) if hasattr(_kb_build_multi, 'invoke') else _kb_build_multi(**payload)
        else:
            res = _kb_build.invoke(payload) if hasattr(_kb_build, 'invoke') else _kb_build(**payload)
        return jsonify(res)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/docs/knowledge/search')
def api_kb_search():
    try:
        q = request.args.get('query') or ''
        doc_ids_raw = request.args.get('doc_ids') or ''
        payload = {"query": q}
        if doc_ids_raw:
            payload["doc_ids"] = [s.strip() for s in doc_ids_raw.split(',') if s.strip()]
        res = _kb_search.invoke(payload) if hasattr(_kb_search, 'invoke') else _kb_search(**payload)
        return jsonify(res)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/docs/knowledge/context')
def api_kb_context():
    try:
        q = request.args.get('query') or ''
        doc_ids_raw = request.args.get('doc_ids') or ''
        payload = {"query": q}
        if doc_ids_raw:
            payload["doc_ids"] = [s.strip() for s in doc_ids_raw.split(',') if s.strip()]
        res = _kb_context.invoke(payload) if hasattr(_kb_context, 'invoke') else _kb_context(**payload)
        return jsonify(res)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/chat/status/<session_id>')
def api_chat_status(session_id: str):
    """Return compact chat status for a Discord/CLI session."""
    try:
        from tools.tools_orchestrator import get_session_memory as _get_session_memory
        sess = _get_session_memory.invoke({"session_id": session_id}) if hasattr(_get_session_memory, 'invoke') else _get_session_memory(session_id=session_id)
        if isinstance(sess, dict) and 'error' not in sess:
            data = sess.get('data', {}) if isinstance(sess.get('data'), dict) else {}
            events = sess.get('events', []) if isinstance(sess.get('events'), list) else []
            last_event = events[-1] if events else None
            return jsonify({
                "success": True,
                "session_id": session_id,
                "events": events[-10:],  # last 10
                "count": len(events),
                "last_event": last_event,
                "data": data,
            })
        return jsonify({"success": False, "error": sess.get('error', 'no session data')}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/docs/<path:subpath>')
def serve_docs(subpath: str):
    try:
        base = project_root / 'docs'
        target = base / subpath
        if not target.exists():
            return jsonify({"success": False, "error": "Not found"}), 404
        directory = str(base)
        filename = subpath
        return send_from_directory(directory, filename)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# Portfolio Risk Alert Service endpoints
@app.route('/api/services/portfolio-risk/status')
def api_portfolio_risk_status():
    try:
        if 'portfolio_risk_service' not in globals() or portfolio_risk_service is None:
            return jsonify({"success": False, "running": False, "error": "Service not initialized"}), 503
        return jsonify({"success": True, "service": portfolio_risk_service.status()})
    except Exception as e:
        server_logger.error(f"Error getting PortfolioRiskAlertService status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/portfolio-risk/config', methods=['GET','POST'])
def api_portfolio_risk_config():
    try:
        if 'portfolio_risk_service' not in globals() or portfolio_risk_service is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        if request.method == 'GET':
            return jsonify({"success": True, "config": portfolio_risk_service.get_config()})
        data = request.get_json(force=True) or {}
        res = portfolio_risk_service.update_config(data)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e:
        server_logger.error(f"Error in portfolio risk config endpoint: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/portfolio-risk/run-now')
def api_portfolio_risk_run_now():
    try:
        if 'portfolio_risk_service' not in globals() or portfolio_risk_service is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        res = portfolio_risk_service.run_now()
        return jsonify(res)
    except Exception as e:
        server_logger.error(f"Error triggering PortfolioRiskAlertService: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/discord-bot/status')
def api_discord_bot_status():
    try:
        if 'discord_service' not in globals() or discord_service is None:
            return jsonify({"running": False, "error": "Service not initialized"}), 503
        return jsonify({"success": True, "service": discord_service.status()})
    except Exception as e:
        server_logger.error(f"Error getting DiscordBotService status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/ohlc-minute/run-now', methods=['POST'])
def api_ohlc_minute_run_now():
    """Trigger an immediate OHLC cycle using the service's configured parameters."""
    try:
        if ohlc_service is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        result = ohlc_service.run_cycle()
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error triggering OHLCMinuteService: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/services/ohlc/backfill', methods=['POST'])
def api_ohlc_backfill():
    """Manual backfill endpoint: fetch OHLC for specific subnets or all, with optional DB merge and snapshot copy.

    Body JSON:
      - netuids: optional list[int]; if omitted, runs for all up to max_subnet_id
      - hours_from_end: int (default 1)
      - res: str (default '1m')
      - max_subnet_id: int (default from service or 128)
      - parallelism: int (default 4) when using netuids list
      - merge_to_db: bool (default True)
      - snapshot: bool (default True)
    """
    if not direct_tools_available:
        return jsonify({"success": False, "error": "Direct tools not available"}), 503
    try:
        from tools.tools_subnet import save_multi_subnet_ohlc_last_hours_csv, save_all_subnets_ohlc_data
        from tools.tools_database import merge_csv_files_to_database
        import shutil

        data = request.get_json(force=True) or {}
        netuids = data.get('netuids')
        hours = int(data.get('hours_from_end') or 1)
        res = str(data.get('res') or '1m')
        parallelism = int(data.get('parallelism') or 4)
        merge_to_db = bool(data.get('merge_to_db', True))
        snapshot = bool(data.get('snapshot', True))

        # Resolve defaults from running service if available
        default_max = ohlc_service.max_subnet_id if ohlc_service else 128
        default_db = ohlc_service.db_path if ohlc_service else str(project_root / 'data' / 'market_data.db')
        default_snapshot_dir = ohlc_service.snapshot_dir if ohlc_service else str(project_root / 'data' / 'servicesnapshots')
        max_subnet_id = int(data.get('max_subnet_id') or default_max)
        db_path = str(data.get('db_path') or default_db)
        snapshot_dir = str(data.get('snapshot_dir') or default_snapshot_dir)

        # Run fetch
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        file_paths = []
        total_rows = 0
        if isinstance(netuids, list) and netuids:
            filename_template = data.get('filename_template') or f'manual_subnet_{{netuid}}_ohlc_{res}_{hours}h_{ts}.csv'
            payload = {
                'netuids': netuids,
                'hours_from_end': hours,
                'res': res,
                'filename_template': filename_template,
                'parallelism': parallelism,
                'window_seconds': 7*24*3600,
            }
            result = save_multi_subnet_ohlc_last_hours_csv.invoke(payload) if hasattr(save_multi_subnet_ohlc_last_hours_csv, 'invoke') else save_multi_subnet_ohlc_last_hours_csv(**payload)
            if not result.get('success', True):
                return jsonify({'success': False, 'error': result.get('error', 'backfill failed')}), 500
            # Collect files from results
            for r in result.get('results', []) or []:
                if r.get('file_path'):
                    file_paths.append(r['file_path'])
                total_rows += int(r.get('rows_written') or 0)
        else:
            payload = {
                'hours_from_end': hours,
                'res': res,
                'max_subnet_id': max_subnet_id,
                'filename_prefix': 'manual',
                'batch_size': int(data.get('batch_size') or 20),
                'enable_retry_logic': True,
            }
            # Direct function call since LangChain decorator was removed
            result = save_all_subnets_ohlc_data(**payload)
            if not result.get('success', True):
                return jsonify({'success': False, 'error': result.get('error', 'backfill failed')}), 500
            file_paths = result.get('collection_summary', {}).get('file_paths', []) or []
            total_rows = int(result.get('total_rows_collected') or 0)

        imported_rows = 0
        if merge_to_db and file_paths:
            merge_res = merge_csv_files_to_database.invoke({
                "csv_files": file_paths,
                "db_path": db_path,
                "table_name": "subnet_ohlc_minute",
                "merge_strategy": "append"
            })
            if not merge_res.get('success', True):
                server_logger.warning(f"Backfill DB merge failed: {merge_res.get('error')}")
            else:
                imported_rows = int(merge_res.get('total_rows') or 0)

        if snapshot and file_paths:
            base = Path(snapshot_dir)
            base.mkdir(parents=True, exist_ok=True)
            out_dir = base / f"manual_ohlc_{ts}"
            out_dir.mkdir(parents=True, exist_ok=True)
            for fp in file_paths:
                try:
                    shutil.copy2(fp, out_dir / Path(fp).name)
                except Exception as e:
                    server_logger.warning(f"Backfill snapshot copy failed for {fp}: {e}")

        return jsonify({
            'success': True,
            'parameters': {
                'netuids': netuids,
                'hours_from_end': hours,
                'res': res,
                'max_subnet_id': max_subnet_id,
                'merge_to_db': merge_to_db,
                'snapshot': snapshot,
                'db_path': db_path,
                'snapshot_dir': snapshot_dir,
            },
            'files': len(file_paths),
            'rows': total_rows,
            'imported_rows': imported_rows,
            'file_paths': file_paths,
        })
    except Exception as e:
        server_logger.error(f"Error in OHLC backfill endpoint: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/services/ohlc/backfill/preset', methods=['POST'])
def api_ohlc_backfill_preset():
    """Backfill using a named preset. Presets:
      - last_1h_1m
      - last_24h_1h
      - last_7d_4h
      - last_30d_1d
    """
    if not direct_tools_available:
        return jsonify({"success": False, "error": "Direct tools not available"}), 503
    try:
        data = request.get_json(force=True) or {}
        preset = str(data.get('preset', '')).strip()
        mapping = {
            'last_1h_1m': {"hours_from_end": 1, "res": '1m'},
            'last_24h_1h': {"hours_from_end": 24, "res": '1h'},
            'last_7d_4h': {"hours_from_end": 7*24, "res": '4h'},
            'last_30d_1d': {"hours_from_end": 30*24, "res": '1d'},
        }
        if preset not in mapping:
            return jsonify({"success": False, "error": f"Unknown preset '{preset}'"}), 400
        # Reuse backfill endpoint logic by forwarding
        fwd = {
            'hours_from_end': mapping[preset]['hours_from_end'],
            'res': mapping[preset]['res'],
            'merge_to_db': True,
            'snapshot': True,
        }
        # Allow optional narrowed list
        if isinstance(data.get('netuids'), list):
            fwd['netuids'] = data['netuids']
        # Call the same internal function via tools
        with app.test_request_context('/api/services/ohlc/backfill', method='POST', json=fwd):
            return api_ohlc_backfill()
    except Exception as e:
        server_logger.error(f"Error in OHLC preset backfill: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/services/ohlc/backfill/presets', methods=['GET'])
def api_ohlc_backfill_presets():
    """List available OHLC backfill presets and their definitions."""
    try:
        presets = {
            'last_1h_1m': {"hours_from_end": 1, "res": '1m', "description": "Last 1 hour at 1-minute resolution"},
            'last_24h_1h': {"hours_from_end": 24, "res": '1h', "description": "Last 24 hours at 1-hour resolution"},
            'last_7d_4h': {"hours_from_end": 7*24, "res": '4h', "description": "Last 7 days at 4-hour resolution"},
            'last_30d_1d': {"hours_from_end": 30*24, "res": '1d', "description": "Last 30 days at 1-day resolution"},
        }
        return jsonify({"success": True, "presets": presets, "count": len(presets)})
    except Exception as e:
        server_logger.error(f"Error listing OHLC presets: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ------------------------
# Subnet and TAO preview REST endpoints
# ------------------------

@app.route('/api/subnets/ohlc/preview', methods=['GET'])
def api_subnet_ohlc_preview():
    """Preview recent subnet OHLC rows as JSON (no CSV write)."""
    if not direct_tools_available:
        return jsonify({"success": False, "error": "Direct tools not available"}), 503
    try:
        netuid = request.args.get('netuid', type=int)
        hours = request.args.get('hours_from_end', default=24, type=int)
        res = request.args.get('res', default='1h', type=str)
        if netuid is None:
            return jsonify({"success": False, "error": "'netuid' is required"}), 400
        tool = fetch_subnet_ohlc_last_hours
        result = tool.invoke({
            "netuid": int(netuid),
            "hours_from_end": int(hours),
            "res": res,
        }) if hasattr(tool, 'invoke') else tool(int(netuid), int(hours), res)
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error in subnet OHLC preview: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/subnets/history/preview', methods=['GET'])
def api_subnet_history_preview():
    """Preview recent subnet pool history rows as JSON (no CSV write)."""
    if not direct_tools_available:
        return jsonify({"success": False, "error": "Direct tools not available"}), 503
    try:
        netuid = request.args.get('netuid', type=int)
        limit = request.args.get('limit', default=200, type=int)
        before_block = request.args.get('before_block', default=None, type=int)
        if netuid is None:
            return jsonify({"success": False, "error": "'netuid' is required"}), 400
        tool = fetch_subnet_pool_history
        rows = tool.invoke({
            "netuid": int(netuid),
            "limit": int(limit),
            "before_block": before_block,
        }) if hasattr(tool, 'invoke') else tool(int(netuid), int(limit), before_block)
        return jsonify({
            "success": True,
            "netuid": int(netuid),
            "count": len(rows) if isinstance(rows, list) else 0,
            "rows": rows,
        })
    except Exception as e:
        server_logger.error(f"Error in subnet history preview: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/subnets/live/preview', methods=['GET'])
def api_subnets_live_preview():
    """Preview current live subnet snapshot as JSON (no CSV write)."""
    if not direct_tools_available:
        return jsonify({"success": False, "error": "Direct tools not available"}), 503
    try:
        limit = request.args.get('limit', default=None, type=int)
        tool = fetch_subnets_live
        rows = tool.invoke({}) if hasattr(tool, 'invoke') else tool()
        if isinstance(limit, int) and limit > 0:
            rows = rows[:limit]
        return jsonify({"success": True, "count": len(rows), "rows": rows})
    except Exception as e:
        server_logger.error(f"Error in subnets live preview: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/tao/ohlc/preview', methods=['GET'])
def api_tao_ohlc_preview():
    """Preview recent TAO OHLC candles as JSON (no CSV write)."""
    if not direct_tools_available:
        return jsonify({"success": False, "error": "Direct tools not available"}), 503
    try:
        hours = request.args.get('hours_from_end', default=168, type=int)
        period = request.args.get('period', default='1h', type=str)
        limit = request.args.get('limit', default=200, type=int)
        tool = fetch_tao_ohlc_last_hours
        rows = tool.invoke({
            "hours_from_end": int(hours),
            "period": period,
            "limit": int(limit),
        }) if hasattr(tool, 'invoke') else tool(int(hours), period, int(limit))
        return jsonify({"success": True, "count": len(rows) if isinstance(rows, list) else 0, "rows": rows})
    except Exception as e:
        server_logger.error(f"Error in TAO OHLC preview: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/tao/live/preview', methods=['GET'])
def api_tao_live_preview():
    """Preview current TAO price data as JSON (no CSV write)."""
    if not direct_tools_available:
        return jsonify({"success": False, "error": "Direct tools not available"}), 503
    try:
        tool = fetch_tao_live
        data = tool.invoke({}) if hasattr(tool, 'invoke') else tool()
        return jsonify({"success": True, "data": data})
    except Exception as e:
        server_logger.error(f"Error in TAO live preview: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

# ------------------------
# Subnet data REST endpoints
# ------------------------

@app.route('/api/subnets/ohlc/batch_last_hours', methods=['POST'])
def api_subnets_ohlc_batch_last_hours():
    """Save OHLC for multiple subnets over the last N hours. One CSV per subnet."""
    if not direct_tools_available:
        return jsonify({"success": False, "error": "Direct tools not available"}), 503
    try:
        data = request.get_json(force=True) or {}
        netuids = data.get('netuids') or []
        hours = int(data.get('hours_from_end') or 24)
        res = data.get('res', '1h')
        filename_template = data.get('filename_template')
        parallelism = int(data.get('parallelism') or 4)
        window_seconds = int(data.get('window_seconds') or 7*24*3600)

        if not isinstance(netuids, list) or not netuids:
            return jsonify({"success": False, "error": "'netuids' must be a non-empty list"}), 400

        tool = save_multi_subnet_ohlc_last_hours_csv
        result = tool.invoke({
            "netuids": netuids,
            "hours_from_end": hours,
            "res": res,
            "filename_template": filename_template,
            "parallelism": parallelism,
            "window_seconds": window_seconds,
        }) if hasattr(tool, 'invoke') else tool(
            netuids=netuids,
            hours_from_end=hours,
            res=res,
            filename_template=filename_template,
            parallelism=parallelism,
            window_seconds=window_seconds,
        )
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error in OHLC batch endpoint: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/subnets/history/batch', methods=['POST'])
def api_subnets_history_batch():
    """Save pool history for multiple subnets. One CSV per subnet."""
    if not direct_tools_available:
        return jsonify({"success": False, "error": "Direct tools not available"}), 503
    try:
        data = request.get_json(force=True) or {}
        netuids = data.get('netuids') or []
        per_page = int(data.get('per_page') or 200)
        max_pages = int(data.get('max_pages') or 50)
        start_before_block = data.get('start_before_block')
        resolve_latest = bool(data.get('resolve_latest') or False)
        filename_template = data.get('filename_template')
        parallelism = int(data.get('parallelism') or 4)
        per_call_delay = float(data.get('per_call_delay') or 0.0)

        if not isinstance(netuids, list) or not netuids:
            return jsonify({"success": False, "error": "'netuids' must be a non-empty list"}), 400

        tool = save_multi_subnet_pool_history_csv
        result = tool.invoke({
            "netuids": netuids,
            "per_page": per_page,
            "max_pages": max_pages,
            "start_before_block": start_before_block,
            "resolve_latest": resolve_latest,
            "filename_template": filename_template,
            "parallelism": parallelism,
            "per_call_delay": per_call_delay,
        }) if hasattr(tool, 'invoke') else tool(
            netuids=netuids,
            per_page=per_page,
            max_pages=max_pages,
            start_before_block=start_before_block,
            resolve_latest=resolve_latest,
            filename_template=filename_template,
            parallelism=parallelism,
            per_call_delay=per_call_delay,
        )
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error in history batch endpoint: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/orchestrator/templates')
def get_workflow_templates():
    """Get available workflow templates"""
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    
    try:
        templates_response = list_workflow_templates.invoke({})
        log_api_call("/api/orchestrator/templates", {}, len(str(templates_response)), 0.1)
        return jsonify(templates_response)
    except Exception as e:
        server_logger.error(f"Error getting workflow templates: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/orchestrator/agents')
def get_agent_info():
    """Get agent registry information"""
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    
    try:
        agents_response = get_agent_registry.invoke({})
        return jsonify(agents_response)
    except Exception as e:
        app.logger.error(f"Error getting agent info: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/orchestrator/agent/<agent_name>/info')
def get_specific_agent_info(agent_name: str):
    """Get detailed info for a specific agent"""
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    
    try:
        agents_response = get_agent_registry.invoke({})
        agent_info = agents_response.get("agents", {}).get(agent_name)
        
        if not agent_info:
            return jsonify({
                "success": False,
                "error": f"Agent '{agent_name}' not found"
            }), 404
        
        # Add additional agent-specific details
        # Provide a practical list of invokable commands per agent for UI/Discord autocompletes
        default_commands = {
            'analysis_agent': ['quick_returns_summary', 'describe_dataset', 'analyze_performance'],
            'data_loader_agent': ['list_data_folder_contents', 'load_file_data', 'combine_subnet_histories', 'ohlc_backfill_preset_tool', 'ohlc_backfill_tool'],
            'strategy_agent': ['generate_strategy', 'update_strategy_params', 'save_strategy', 'load_strategy', 'execute_investment_strategy'],
            'subnet_data_agent': ['export_subnet', 'export_subnet_data', 'get_live_data', 'ohlc_run_now_tool'],
            'decision_agent': ['create_execution_plan'],
            'database_agent': ['list_available_databases', 'inspect_database', 'query_database', 'export_table_to_csv', 'import_csv_to_database'],
            'stake_agent': ['get_portfolio_status', 'get_portfolio_status_with_risk_metrics', 'validate_batch_risk_limits', 'auto_rebalance_portfolio_dry_run'],
            'alert_agent': ['quick_returns_summary', 'alert_format_embed'],
            'knowledge_agent': ['knowledge_list_documents', 'build_pdf_knowledge', 'build_multi_pdf_knowledge', 'knowledge_search', 'knowledge_context_for_agents'],
            'mcp_agent': ['list_tools', 'list_tools_full', 'run', 'use_tool'],
            'taostats_agent': ['taostats_discover_subnets', 'taostats_scrape_subnets', 'taostats_write_csv']
        }

        enhanced_info = {
            **agent_info,
            "status": "active" if orchestrator_ready else "inactive",
            "last_updated": datetime.now().isoformat(),
            "available_commands": default_commands.get(agent_name, agent_info.get("capabilities", [])),
            "complexity": "complex" if agent_name in ["analysis_agent", "strategy_agent", "decision_agent", "stake_agent"] else "simple"
        }
        
        return jsonify({
            "success": True,
            "agent": enhanced_info
        })
        
    except Exception as e:
        server_logger.error(f"Error getting specific agent info for {agent_name}: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/portfolio/rebalance_suggestions')
def api_portfolio_rebalance_suggestions():
    """Compute risk-aware target allocations and return a dry-run rebalance plan."""
    try:
        # Use stake agent live status to identify current positions and netuids
        from tools.tools_stake_enhanced import get_portfolio_status as _get_port
        port_res = _get_port.invoke({"include_risk_metrics": False}) if hasattr(_get_port, 'invoke') else _get_port()
        if not isinstance(port_res, dict) or not port_res.get("success"):
            return jsonify({"success": False, "error": port_res.get("error", "failed to load portfolio")}), 500
        portfolio = port_res.get("portfolio") or {}
        positions = portfolio.get("positions", [])
        netuids = [int(p.get("netuid")) for p in positions if p.get("tao_value", 0.0) > 0]
        total_balance = float(portfolio.get("total_balance", 0.0))
        if not netuids or total_balance <= 0:
            return jsonify({"success": False, "error": "No positions to rebalance"}), 400
        # Compute target TAO allocations using inverse-vol correlation-aware sizing
        size_res = _risk_size.invoke({
            "total_amount": total_balance,
            "netuids": netuids,
            "timeframe": "24h",
            "res_hint": "5m",
            "max_weight": 0.5,
            "min_stake": 0.1,
            "risk_tolerance": "moderate",
        }) if hasattr(_risk_size, 'invoke') else _risk_size(total_amount=total_balance, netuids=netuids)
        if not isinstance(size_res, dict) or not size_res.get("success"):
            return jsonify({"success": False, "error": size_res.get("error", "sizing failed")}), 500
        alloc_map = size_res.get("allocation", {}) or {}
        # Convert to percentage targets
        targets_pct = {}
        for n, amt in alloc_map.items():
            try:
                pct = (float(amt) / total_balance) * 100.0
                targets_pct[int(n)] = round(pct, 4)
            except Exception:
                continue
        # Build dry-run rebalance plan
        plan = _auto_rebalance.invoke({
            "target_allocations": targets_pct,
            "dry_run": True,
            "rebalance_threshold": 2.5,
        }) if hasattr(_auto_rebalance, 'invoke') else _auto_rebalance(target_allocations=targets_pct, dry_run=True)
        return jsonify(plan)
    except Exception as e:
        server_logger.error(f"Error creating rebalance suggestions: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/orchestrator/workflow/create', methods=['POST'])
def create_workflow():
    """Create enhanced workflow with JSON output"""
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    
    try:
        data = request.get_json()
        workflow_name = data.get('workflow_name')
        parameters = data.get('parameters', {})
        output_format = data.get('output_format', 'json')
        enable_real_time_updates = data.get('enable_real_time_updates', True)
        
        if not workflow_name:
            return jsonify({"error": "workflow_name is required"}), 400
        
        # Create workflow using enhanced orchestrator
        workflow_response = create_workflow_state_enhanced.invoke({
            "workflow_name": workflow_name,
            "parameters": parameters,
            "output_format": output_format,
            "enable_real_time_updates": enable_real_time_updates
        })
        
        if "error" in workflow_response:
            return jsonify(workflow_response), 400
        
        # Store workflow in active workflows
        workflow_id = workflow_response["workflow_id"]
        active_workflows[workflow_id] = workflow_response
        
        # Start progress streaming if enabled
        if enable_real_time_updates:
            start_workflow_streaming(workflow_id)
        
        return jsonify(workflow_response)
        
    except Exception as e:
        app.logger.error(f"Error creating workflow: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/orchestrator/workflow/execute-step', methods=['POST'])
def execute_workflow_step():
    """Execute a workflow step"""
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    
    try:
        data = request.get_json()
        workflow_id = data.get('workflow_id')
        step_number = data.get('step_number')
        
        if not workflow_id:
            return jsonify({"error": "workflow_id is required"}), 400
        
        # Execute workflow step
        step_response = execute_workflow_step_enhanced.invoke({
            "workflow_id": workflow_id,
            "step_number": step_number
        })
        
        # Update active workflow state
        if workflow_id in active_workflows and "workflow_state" in step_response:
            active_workflows[workflow_id].update(step_response["workflow_state"])
            
            # Emit progress update via WebSocket
            socketio.emit('workflow_progress', {
                "workflow_id": workflow_id,
                "progress": step_response["workflow_state"],
                "timestamp": datetime.now().isoformat()
            })
        
        return jsonify(step_response)
        
    except Exception as e:
        app.logger.error(f"Error executing workflow step: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/api/workflows/plan/adjust', methods=['POST'])
def api_workflow_plan_adjust():
    try:
        data = request.get_json(force=True) or {}
        workflow_id = data.get('workflow_id')
        adjustments_text = data.get('adjustments_text')
        if not workflow_id or not adjustments_text:
            return jsonify({'success': False, 'error': 'workflow_id and adjustments_text required'}), 400
        res = execute_agent_command.invoke({
            'agent_name': 'orchestrator',
            'command': 'apply_plan_adjustments',
            'parameters': { 'workflow_id': workflow_id, 'adjustments_text': adjustments_text },
            'timeout': 60,
        })
        return jsonify(res)
    except Exception as e:
        server_logger.error(f"plan adjust failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/orchestrator/workflow/<workflow_id>/status')
def get_workflow_status(workflow_id: str):
    """Get workflow status and progress"""
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    
    try:
        status_response = get_workflow_status_enhanced.invoke({
            "workflow_id": workflow_id
        })
        
        # Update local cache
        if "error" not in status_response and workflow_id in active_workflows:
            active_workflows[workflow_id].update(status_response)
        
        return jsonify(status_response)
        
    except Exception as e:
        app.logger.error(f"Error getting workflow status: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/orchestrator/workflows/active')
def get_active_workflows():
    """Get all active workflows"""
    try:
        # Convert to list and add metadata
        workflows_list = []
        for workflow_id, workflow in active_workflows.items():
            workflow_info = {
                "workflow_id": workflow_id,
                **workflow,
                "last_updated": datetime.now().isoformat()
            }
            workflows_list.append(workflow_info)
        
        return jsonify({
            "success": True,
            "workflows": workflows_list,
            "total_count": len(workflows_list)
        })
        
    except Exception as e:
        app.logger.error(f"Error getting active workflows: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/orchestrator/workflow/stop', methods=['POST'])
def stop_workflow():
    """Stop a running workflow"""
    try:
        data = request.get_json()
        workflow_id = data.get('workflow_id')
        
        if not workflow_id:
            return jsonify({"error": "workflow_id is required"}), 400
        
        # Stop workflow streaming
        if workflow_id in workflow_streams:
            # In a real implementation, you'd signal the thread to stop
            workflow_streams[workflow_id].join(timeout=1)
            del workflow_streams[workflow_id]
        
        # Update workflow status
        if workflow_id in active_workflows:
            active_workflows[workflow_id]["status"] = "stopped"
            active_workflows[workflow_id]["stopped_at"] = datetime.now().isoformat()
            
            # Emit status update
            socketio.emit('workflow_progress', {
                "workflow_id": workflow_id,
                "status": "stopped",
                "timestamp": datetime.now().isoformat()
            })
        
        return jsonify({"success": True, "message": "Workflow stopped"})
        
    except Exception as e:
        app.logger.error(f"Error stopping workflow: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/orchestrator/agent/execute', methods=['POST'])
def execute_agent_command_endpoint():
    """Execute direct agent command"""
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    
    try:
        data = request.get_json()
        agent_name = data.get('agent_name')
        command = data.get('command')
        parameters = data.get('parameters') if isinstance(data, dict) else None
        if parameters is None:
            # Backward-compat: accept 'params' as alias
            parameters = data.get('params', {})
        
        if not agent_name or not command:
            return jsonify({"error": "agent_name and command are required"}), 400
        
        # Execute agent command
        command_response = execute_agent_command.invoke({
            "agent_name": agent_name,
            "command": command,
            "parameters": parameters
        })
        
        # Emit agent activity via WebSocket
        socketio.emit('agent_activity', {
            "agent_name": agent_name,
            "command": command,
            "parameters": parameters,
            "response": command_response,
            "timestamp": datetime.now().isoformat()
        })
        
        return jsonify(command_response)
        
    except Exception as e:
        app.logger.error(f"Error executing agent command: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/orchestrator/format', methods=['POST'])
def format_for_frontend():
    """Format data for frontend consumption"""
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    
    try:
        data = request.get_json()
        format_response = format_output_for_frontend.invoke(data)
        return jsonify(format_response)
        
    except Exception as e:
        app.logger.error(f"Error formatting data: {e}")
        return jsonify({"error": str(e)}), 500


## Risk endpoints moved to server/routes/risk.py

# --- Config status API ---
@app.route('/api/config/status', methods=['GET'])
def api_config_status():
    """Return non-sensitive configuration status for operators"""
    try:
        from config.config import config_manager, get_taostats_header_name, is_taostats_auth_configured
        from utils import get_api_metrics
        status = config_manager.validate_configuration()
        taostats_ok = bool(is_taostats_auth_configured())
        header_name = get_taostats_header_name()
        metrics = get_api_metrics(reset=False) or {}
        return jsonify({
            "success": True,
            "env": {
                "missing_required": status.get("summary", {}).get("missing_required", 0),
                "config_errors": status.get("summary", {}).get("config_errors", 0),
            },
            "taostats": {
                "configured": taostats_ok,
                "header_name": header_name,
            },
            "api_rate_limits": {
                "qps": metrics.get("qps"),
                "burst": metrics.get("burst"),
            }
        })
    except Exception as e:
        server_logger.error(f"config status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

## Risk endpoints moved to server/routes/risk.py

## Risk endpoints moved to server/routes/risk.py

## Risk endpoints moved to server/routes/risk.py

## Risk endpoints moved to server/routes/risk.py

@app.route('/api/risk/profiles/<name>', methods=['DELETE'])
def api_risk_delete_profile(name: str):
    try:
        from tools import tools_stake_enhanced as _tse
        fn = _tse.delete_risk_profile
        res = fn.invoke({"name": name}) if hasattr(fn, 'invoke') else fn(name=name)
        return jsonify(res)
    except Exception as e:
        server_logger.error(f"risk delete_profile failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/orchestrator/workflow/quick-run', methods=['POST'])
def api_workflow_quick_run():
    """Create a workflow, execute N steps, and return status in one call.

    Body: {
      "workflow_name": "llm_research_validate_only",
      "parameters": {...},
      "steps": 4
    }
    """
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    try:
        data = request.get_json(force=True) or {}
        workflow_name = data.get('workflow_name') or 'llm_research_validate_only'
        params = data.get('parameters') or {}
        steps = int(data.get('steps') or 4)

        # Create workflow
        create_res = execute_agent_command.invoke({
            "agent_name": "orchestrator",
            "command": "create_workflow_state_enhanced",
            "parameters": {
                "workflow_name": workflow_name,
                "parameters": params,
                "output_format": "json",
                "enable_real_time_updates": True,
            }
        })
        def _unwrap(resp):
            if isinstance(resp, dict):
                data = resp.get('data')
                if isinstance(data, dict):
                    raw = data.get('raw_result')
                    if isinstance(raw, dict):
                        return raw
            return resp or {}
        create_raw = _unwrap(create_res)
        wf_id = (create_raw or {}).get('workflow_id')
        if not wf_id:
            return jsonify({"success": False, "error": create_raw.get('error') or 'Failed to create workflow', "response": create_res}), 500

        # Execute steps best-effort
        completed = 0
        step_errors = []
        for i in range(1, max(1, steps) + 1):
            try:
                sr = execute_agent_command.invoke({
                    "agent_name": "orchestrator",
                    "command": "execute_workflow_step_enhanced",
                    "parameters": {"workflow_id": wf_id, "step_number": i}
                })
                if isinstance(sr, dict) and sr.get('error'):
                    step_errors.append({"step": i, "error": sr.get('error')})
                    break
                completed += 1
            except Exception as e:
                step_errors.append({"step": i, "error": str(e)})
                break

        # Status
        status_wrapped = execute_agent_command.invoke({
            "agent_name": "orchestrator",
            "command": "get_workflow_status_enhanced",
            "parameters": {"workflow_id": wf_id}
        })
        status_raw = _unwrap(status_wrapped)
        return jsonify({
            "success": True,
            "workflow_id": wf_id,
            "steps_completed": completed,
            "step_errors": step_errors,
            "status": status_raw
        })
    except Exception as e:
        app.logger.error(f"Quick-run workflow failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/portfolio/snapshots')
def get_portfolio_snapshots():
    """Get list of all available portfolio snapshots"""
    try:
        server_logger.info("Fetching portfolio snapshots list")
        snapshots = get_portfolio_snapshots_list()
        
        return jsonify({
            "success": True,
            "snapshots": snapshots,
            "total_count": len(snapshots),
            "latest": snapshots[0] if snapshots else None
        })
        
    except Exception as e:
        server_logger.error(f"Error getting portfolio snapshots: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/snapshot/latest')
def get_latest_portfolio_snapshot():
    """Get the most recent portfolio snapshot formatted for dashboard"""
    try:
        server_logger.info("Fetching latest portfolio snapshot")
        
        # Load the most recent snapshot
        portfolio_data = load_portfolio_snapshot()
        
        if not portfolio_data:
            # Graceful empty response for better UX
            empty_formatted = format_portfolio_for_dashboard({})
            return jsonify({
                "success": True,
                "data": empty_formatted,
                "snapshot_info": None
            })
        
        # Format for dashboard
        formatted_data = format_portfolio_for_dashboard(portfolio_data)
        
        server_logger.info(f"Successfully loaded latest portfolio snapshot: {formatted_data['_metadata'].get('filename', 'unknown')}")
        
        return jsonify({
            "success": True,
            "data": formatted_data,
            "snapshot_info": {
                "filename": formatted_data['_metadata']['filename'],
                "timestamp": portfolio_data.get('timestamp'),
                "wallet_name": portfolio_data.get('wallet_name'),
                "positions_count": len(formatted_data['positions'])
            }
        })
        
    except Exception as e:
        server_logger.error(f"Error getting latest portfolio snapshot: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/live-status')
def get_live_portfolio_status():
    """Get real-time portfolio status with live performance metrics"""
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    
    try:
        server_logger.info("Fetching live portfolio status")
        
        # Execute stake agent command for live portfolio data
        command_response = execute_agent_command.invoke({
            "agent_name": "stake_agent",
            "command": "get_portfolio_status",
            "parameters": {
                "include_performance": True,
                "include_risk_metrics": True
            }
        })
        
        if not command_response.get("success", True):
            return jsonify({
                "success": False,
                "error": "Failed to get live portfolio status"
            }), 500
        
        # Extract portfolio data from agent response
        resp_data = command_response.get("data", {}) if isinstance(command_response, dict) else {}
        formatted_data = None
        # Prefer standardized frontend payload if provided by stake tool
        try:
            fe = resp_data.get("frontend")
            if isinstance(fe, dict) and fe.get("output_type") == "portfolio_status" and isinstance(fe.get("data"), dict):
                # Normalize frontend payload to dashboard format the UI expects
                fed = fe.get("data")
                ps = fed.get("portfolio_summary", {}) if isinstance(fed, dict) else {}
                positions = fed.get("positions", []) if isinstance(fed, dict) else []
                norm_positions = []
                for position in positions:
                    try:
                        pct = float(position.get("allocation_pct", 0))
                    except Exception:
                        pct = 0.0
                    risk = 0.3 if pct < 15 else (0.6 if pct < 25 else 0.8)
                    norm_positions.append({
                        "subnet_id": position.get("netuid"),
                        "stake_amount": position.get("tao_value", 0),
                        "percentage": pct,
                        "alpha_amount": position.get("alpha_amount", 0),
                        "hotkey": (position.get("hotkey", "")[:8] + "...") if position.get("hotkey") else "",
                        "performance_24h": "N/A",
                        "risk_score": risk,
                    })
                formatted_data = {
                    "total_value": ps.get("total_value", 0),
                    "total_stake": ps.get("total_staked", 0),
                    "available_balance": ps.get("available_balance", 0),
                    "positions": norm_positions,
                    "performance": fed.get("performance", {}),
                    "risk_metrics": fed.get("risk_metrics", {}),
                    "_metadata": {"data_source": "live_stake_agent", "timestamp": datetime.now().isoformat()},
                }
        except Exception:
            pass
        # Fallback: if portfolio dict is present, adapt minimal fields
        if formatted_data is None and isinstance(resp_data.get("portfolio"), dict):
            p = resp_data.get("portfolio")
            summary = p.get("portfolio_summary", {})
            formatted_data = {
                "total_value": summary.get("total_value", 0),
                "total_stake": summary.get("total_staked", 0),
                "available_balance": summary.get("available_balance", 0),
                "positions": p.get("positions", []),
                "performance": p.get("performance", {}),
                "risk_metrics": p.get("risk_metrics", {}),
                "_metadata": {"data_source": "live_stake_agent", "timestamp": datetime.now().isoformat()},
            }
        # Last resort: try legacy formatter with raw result shape
        if formatted_data is None:
            formatted_data = format_live_portfolio_for_dashboard(resp_data)
        
        server_logger.info("Successfully retrieved live portfolio status")
        
        return jsonify({
            "success": True,
            "data": formatted_data,
            "live_info": {
                "timestamp": datetime.now().isoformat(),
                "data_source": "live_stake_agent",
                "positions_count": len(formatted_data.get('positions', []))
            }
        })
        
    except Exception as e:
        server_logger.error(f"Error getting live portfolio status: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/snapshot/<filename>')
def get_portfolio_snapshot_by_filename(filename: str):
    """Get a specific portfolio snapshot by filename"""
    try:
        server_logger.info(f"Fetching portfolio snapshot: {filename}")
        
        # Validate filename format
        if not re.match(r'^portfolio_snapshot_\d{8}_\d{6}\.json$', filename):
            return jsonify({
                "success": False,
                "error": "Invalid filename format"
            }), 400
        
        # Load specific snapshot
        portfolio_data = load_portfolio_snapshot(filename)
        
        if not portfolio_data:
            empty_formatted = format_portfolio_for_dashboard({})
            return jsonify({
                "success": True,
                "data": empty_formatted,
                "snapshot_info": None
            })
        
        # Format for dashboard
        formatted_data = format_portfolio_for_dashboard(portfolio_data)
        
        server_logger.info(f"Successfully loaded portfolio snapshot: {filename}")
        
        return jsonify({
            "success": True,
            "data": formatted_data,
            "snapshot_info": {
                "filename": filename,
                "timestamp": portfolio_data.get('timestamp'),
                "wallet_name": portfolio_data.get('wallet_name'),
                "positions_count": len(formatted_data['positions'])
            }
        })
        
    except Exception as e:
        server_logger.error(f"Error getting portfolio snapshot {filename}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/portfolio/comparison')
def compare_portfolio_snapshots():
    """Compare multiple portfolio snapshots"""
    try:
        # Get query parameters for snapshot filenames to compare
        snapshot1 = request.args.get('snapshot1')
        snapshot2 = request.args.get('snapshot2', None)
        
        if not snapshot1:
            return jsonify({
                "success": False,
                "error": "At least one snapshot filename is required"
            }), 400
        
        server_logger.info(f"Comparing portfolio snapshots: {snapshot1} vs {snapshot2 or 'latest'}")
        
        # Load snapshots
        data1 = load_portfolio_snapshot(snapshot1)
        data2 = load_portfolio_snapshot(snapshot2) if snapshot2 else load_portfolio_snapshot()
        
        if not data1 or not data2:
            return jsonify({
                "success": False,
                "error": "One or more snapshots could not be loaded"
            }), 404
        
        # Calculate differences
        comparison = {
            "snapshot1": {
                "filename": data1['_metadata']['filename'],
                "timestamp": data1.get('timestamp'),
                "total_balance": data1.get('total_balance', 0),
                "staked_amount": data1.get('staked_amount', 0),
                "positions_count": len(data1.get('positions', []))
            },
            "snapshot2": {
                "filename": data2['_metadata']['filename'],
                "timestamp": data2.get('timestamp'),
                "total_balance": data2.get('total_balance', 0),
                "staked_amount": data2.get('staked_amount', 0),
                "positions_count": len(data2.get('positions', []))
            },
            "differences": {
                "total_balance_change": data2.get('total_balance', 0) - data1.get('total_balance', 0),
                "staked_amount_change": data2.get('staked_amount', 0) - data1.get('staked_amount', 0),
                "positions_change": len(data2.get('positions', [])) - len(data1.get('positions', []))
            }
        }
        
        return jsonify({
            "success": True,
            "comparison": comparison
        })
        
    except Exception as e:
        server_logger.error(f"Error comparing portfolio snapshots: {e}")
        return jsonify({"error": str(e)}), 500

# ------------------------
# Portfolio DB-backed Endpoints
# ------------------------

@app.route('/api/portfolio/positions/active', methods=['GET'])
def api_portfolio_active_positions():
    """Return active positions from the shared DB as a dashboard-friendly payload.

    Optional query params:
      - wallet_name: filter by wallet
    """
    try:
        from tools.tools_portfolio_db import get_active_positions
        wallet_name = request.args.get('wallet_name')
        res = get_active_positions(wallet_name)
        rows = res.get('rows', []) if isinstance(res, dict) else []
        # Aggregate to dashboard format
        total_stake = sum(float(r.get('tao_value') or 0.0) for r in rows)
        positions = []
        for r in rows:
            positions.append({
                'subnet_id': r.get('netuid'),
                'stake_amount': r.get('tao_value', 0.0),
                'percentage': r.get('percentage', 0.0),
                'alpha_amount': r.get('alpha_amount', 0.0),
                'hotkey': (r.get('hotkey') or '')[:8] + '...' if r.get('hotkey') else '',
                'performance_24h': 'N/A',
                'risk_score': 0.0,
            })
        payload = {
            'success': True,
            'data': {
                'total_value': total_stake,
                'total_stake': total_stake,
                'available_balance': 0.0,
                'positions': positions,
                'performance': {},
                'risk_metrics': {},
                '_metadata': {
                    'data_source': 'db_active_positions',
                    'timestamp': datetime.now().isoformat(),
                    'wallet_name': wallet_name,
                }
            }
        }
        return jsonify(payload)
    except Exception as e:
        server_logger.error(f"api_portfolio_active_positions failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

# ------------------------
# Rebalance Endpoints
# ------------------------

@app.route('/api/rebalance/status', methods=['GET'])
def api_rebalance_status():
    try:
        from agents.rebalance_agent import rebalance_status
        from tools.tools_database import list_rebalance_targets, get_alert_settings
        payload = rebalance_status.invoke({}) if hasattr(rebalance_status, 'invoke') else rebalance_status()

        # Attach active snapshot and targets map for convenience
        try:
            aset = get_alert_settings.invoke({"keys": ["profit_targets_snapshot_id"]}) if hasattr(get_alert_settings, 'invoke') else get_alert_settings(keys=["profit_targets_snapshot_id"])
            active_sid = (aset.get('settings') or {}).get('profit_targets_snapshot_id') if isinstance(aset, dict) else None
            wallet = os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')
            lt_payload = {"wallet_name": wallet}
            if active_sid:
                lt_payload["snapshot_id"] = active_sid
            t = list_rebalance_targets.invoke(lt_payload) if hasattr(list_rebalance_targets, 'invoke') else list_rebalance_targets(**lt_payload)
            targets_map = {}
            if isinstance(t, dict):
                for row in (t.get('targets') or []):
                    try:
                        targets_map[str(int(row.get('netuid')))] = float(row.get('target_pct'))
                    except Exception:
                        continue
            payload = dict(payload or {})
            payload['active_snapshot_id'] = active_sid
            payload['targets'] = targets_map
        except Exception:
            pass

        return jsonify(payload), 200 if payload.get('success', True) else 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/rebalance/run-now', methods=['POST'])
def api_rebalance_run_now():
    try:
        data = request.get_json(silent=True) or {}
        snapshot_id = data.get('snapshot_id')
        dry_run = bool(data.get('dry_run', True))
        from agents.rebalance_agent import rebalance_now
        payload = {"dry_run": dry_run}
        if snapshot_id is not None:
            payload["snapshot_id"] = snapshot_id
        res = rebalance_now.invoke(payload) if hasattr(rebalance_now, 'invoke') else rebalance_now(**payload)
        return jsonify(res), 200 if res.get('success', True) else 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/rebalance/rules', methods=['GET', 'POST'])
def api_rebalance_rules():
    try:
        from tools.tools_database import list_rebalance_rules, upsert_rebalance_rule
        if request.method == 'GET':
            res = list_rebalance_rules.invoke({}) if hasattr(list_rebalance_rules, 'invoke') else list_rebalance_rules()
            return jsonify(res), 200 if res.get('success', True) else 500
        data = request.get_json(silent=True) or {}
        payload = {
            "wallet_name": data.get('wallet_name') or os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid'),
            "drift_threshold_pct": float(data.get('drift_threshold_pct', 5.0)),
            "min_trade_tao": float(data.get('min_trade_tao', 0.05)),
            "execute_auto": bool(data.get('execute_auto', False)),
            "dry_run": bool(data.get('dry_run', True)),
            "snapshot_id": data.get('snapshot_id') or '',
        }
        # Ensure schema exists
        try:
            from tools.tools_database import init_trading_schema as _init
            _ = _init.invoke({}) if hasattr(_init, 'invoke') else _init()
        except Exception:
            pass
        res = upsert_rebalance_rule.invoke(payload) if hasattr(upsert_rebalance_rule, 'invoke') else upsert_rebalance_rule(**payload)
        return jsonify(res), 200 if res.get('success', True) else 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/rebalance/targets', methods=['GET', 'POST'])
def api_rebalance_targets():
    try:
        from tools.tools_database import list_rebalance_targets, upsert_rebalance_target
        if request.method == 'GET':
            wallet = request.args.get('wallet_name') or os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')
            snapshot_id = request.args.get('snapshot_id')
            payload = {"wallet_name": wallet}
            if snapshot_id is not None:
                payload["snapshot_id"] = snapshot_id
            res = list_rebalance_targets.invoke(payload) if hasattr(list_rebalance_targets, 'invoke') else list_rebalance_targets(**payload)
            return jsonify(res), 200 if res.get('success', True) else 500
        # POST: upsert one or many
        data = request.get_json(silent=True) or {}
        wallet = data.get('wallet_name') or os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')
        snapshot_id = data.get('snapshot_id')
        items = data.get('targets') or []
        results = []
        for it in items:
            try:
                payload = {
                    "wallet_name": wallet,
                    "netuid": int(it.get('netuid')),
                    "target_pct": float(it.get('target_pct')),
                    "snapshot_id": snapshot_id,
                }
                res = upsert_rebalance_target.invoke(payload) if hasattr(upsert_rebalance_target, 'invoke') else upsert_rebalance_target(**payload)
                results.append(res)
            except Exception as e:
                results.append({"success": False, "error": str(e)})
        ok = all(r.get('success', False) for r in results) if results else False
        return jsonify({"success": ok, "results": results}), 200 if ok else 207
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/rebalance/active-snapshot', methods=['GET', 'POST'])
def api_rebalance_active_snapshot():
    """Get or set the active snapshot id used by agents when resolving targets.

    GET → { success, snapshot_id }
    POST body: { snapshot_id }
    """
    try:
        from tools.tools_database import get_alert_settings, set_alert_setting
        if request.method == 'GET':
            res = get_alert_settings.invoke({"keys": ["profit_targets_snapshot_id"]}) if hasattr(get_alert_settings, 'invoke') else get_alert_settings(keys=["profit_targets_snapshot_id"])
            sid = (res.get('settings') or {}).get('profit_targets_snapshot_id') if isinstance(res, dict) else None
            return jsonify({"success": True, "snapshot_id": sid or ""})
        data = request.get_json(silent=True) or {}
        snapshot_id = str(data.get('snapshot_id') or '')
        # ensure schema exists before writing
        try:
            from tools.tools_database import init_trading_schema as _init
            _ = _init.invoke({}) if hasattr(_init, 'invoke') else _init()
        except Exception:
            pass
        res = set_alert_setting.invoke({"key": "profit_targets_snapshot_id", "value": snapshot_id}) if hasattr(set_alert_setting, 'invoke') else set_alert_setting(key="profit_targets_snapshot_id", value=snapshot_id)
        return jsonify(res), 200 if res.get('success', True) else 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
    except Exception as e:
        server_logger.error(f"Error reading active positions: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/portfolio/trades/recent', methods=['GET'])
def api_portfolio_recent_trades():
    """Return recent trades from the shared DB.

    Query params:
      - wallet_name: filter by wallet
      - limit: max rows (default 50)
    """
    try:
        from tools.tools_portfolio_db import get_recent_trades
        wallet_name = request.args.get('wallet_name')
        try:
            limit = int(request.args.get('limit') or '50')
        except Exception:
            limit = 50
        res = get_recent_trades(wallet_name, limit)
        return jsonify({'success': True, 'trades': res.get('rows', [])})
    except Exception as e:
        server_logger.error(f"Error reading recent trades: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/api/portfolio/positions/refresh', methods=['GET'])
def api_portfolio_refresh_active_positions():
    """Force-refresh active positions by calling btcli stake list and returning
    a dashboard-ready payload from the DB.

    Optional query params:
      - wallet_name: override wallet
    """
    try:
        wallet_name = request.args.get('wallet_name')
        if not wallet_name:
            try:
                from config.config import get_default_wallet_name
                wallet_name = get_default_wallet_name()
            except Exception:
                wallet_name = None

        # Call btcli stake list to populate DB (best-effort)
        try:
            from tools.tools_btcli import btcli_stake_list
            if hasattr(btcli_stake_list, 'invoke'):
                _ = btcli_stake_list.invoke({"wallet_name": wallet_name})
            else:
                _ = btcli_stake_list(wallet_name=wallet_name)
        except Exception as e:
            server_logger.warning(f"btcli_stake_list failed during refresh: {e}")

        # Return current DB snapshot
        from tools.tools_portfolio_db import get_active_positions
        res = get_active_positions(wallet_name)
        rows = res.get('rows', []) if isinstance(res, dict) else []
        total_stake = sum(float(r.get('tao_value') or 0.0) for r in rows)
        positions = []
        for r in rows:
            positions.append({
                'subnet_id': r.get('netuid'),
                'stake_amount': r.get('tao_value', 0.0),
                'percentage': r.get('percentage', 0.0),
                'alpha_amount': r.get('alpha_amount', 0.0),
                'hotkey': (r.get('hotkey') or '')[:8] + '...' if r.get('hotkey') else '',
                'performance_24h': 'N/A',
                'risk_score': 0.0,
            })
        return jsonify({
            'success': True,
            'data': {
                'total_value': total_stake,
                'total_stake': total_stake,
                'available_balance': 0.0,
                'positions': positions,
                'performance': {},
                'risk_metrics': {},
                '_metadata': {
                    'data_source': 'btcli_refresh+db',
                    'timestamp': datetime.now().isoformat(),
                    'wallet_name': wallet_name,
                }
            }
        })
    except Exception as e:
        server_logger.error(f"Error refreshing active positions: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/data/folder-contents')
def get_data_folder_contents():
    """Get data folder contents using fast tree command"""
    try:
        server_logger.info("Fetching data folder contents")
        
        # Use fast tree command instead of slow agent operation
        from tools.tools_data_fast import fast_directory_summary
        
        result = fast_directory_summary.invoke({})
        
        if result['success']:
            server_logger.info(f"Successfully retrieved data folder contents: {result['total_files']} files")
            
            # Format response for frontend consumption
            formatted_response = {
                "success": True,
                "data": {
                    "summary": {
                        "total_files": result['total_files'],
                        "total_size": result['total_size_mb'],
                        "total_size_human": f"{result['total_size_mb']} MB",
                        "file_types": result['file_types'],
                        "base_directory": "data",
                        "directories": result['directories']
                    },
                    "metadata": {
                        "timestamp": result['generated_at'],
                        "data_source": "fast_tree_command",
                        "scan_depth": "optimized"
                    }
                }
            }
            
            return jsonify(formatted_response)
        else:
            server_logger.error(f"Failed to get data folder contents: {result.get('error', 'Unknown error')}")
            return jsonify({
                "success": False,
                "error": result.get('error', 'Unknown error')
            }), 500
        
    except Exception as e:
        server_logger.error(f"Error getting data folder contents: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/data/file-info/<path:file_path>')
def get_file_info(file_path: str):
    """Get detailed information about a specific file in the data folder"""
    if not orchestrator_ready:
        return jsonify({"error": "Orchestrator not available"}), 503
    
    try:
        server_logger.info(f"Fetching file info for: {file_path}")
        
        # Execute data loader agent command to load file data
        command_response = execute_agent_command.invoke({
            "agent_name": "data_loader_agent", 
            "command": "load_file_data",
            "parameters": {
                "file_path": file_path,
                "base_dir": "data"
            }
        })
        
        if not command_response.get("success", True):
            return jsonify({
                "success": False,
                "error": "Failed to retrieve file information"
            }), 500
        
        # Extract file data from agent response
        file_data = command_response.get("result", {})
        
        if not file_data.get("success", True):
            return jsonify({
                "success": False,
                "error": file_data.get("error", "File not found or could not be loaded")
            }), 404
        
        # Format response for frontend
        formatted_response = {
            "success": True,
            "data": {
                "file_info": {
                    "path": file_data.get("file_path"),
                    "type": file_data.get("file_type"),
                    "size": file_data.get("file_size", 0),
                    "size_human": file_data.get("file_size_human", "0 B"),
                    "modified": file_data.get("modified_time"),
                    "encoding": file_data.get("encoding", "utf-8")
                },
                "content_preview": {
                    "sample_data": file_data.get("sample_data", []),
                    "columns": file_data.get("columns", []),
                    "row_count": file_data.get("row_count", 0),
                    "summary": file_data.get("summary", {})
                },
                "metadata": {
                    "timestamp": datetime.now().isoformat(),
                    "data_source": "data_loader_agent"
                }
            }
        }
        
        server_logger.info(f"Successfully retrieved file info for: {file_path}")
        
        return jsonify(formatted_response)
        
    except Exception as e:
        server_logger.error(f"Error getting file info for {file_path}: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/data/download/<path:rel_path>')
def download_data_file(rel_path: str):
    """Securely download a file from the data directory.

    Only serves files within the project's `data/` folder. Rejects path traversal and
    missing files with appropriate status codes.
    """
    try:
        base_dir = (project_root / 'data').resolve()
        requested_path = (base_dir / rel_path).resolve()

        # Prevent path traversal by enforcing base prefix
        if not str(requested_path).startswith(str(base_dir)):
            server_logger.warning(f"Blocked path traversal attempt: {requested_path}")
            return jsonify({"error": "Invalid path"}), 400

        if not requested_path.exists() or not requested_path.is_file():
            return jsonify({"error": "File not found"}), 404

        # Use send_from_directory with relative path to base_dir
        rel_to_base = str(requested_path.relative_to(base_dir))
        server_logger.info(f"Serving download: {rel_to_base}")
        return send_from_directory(str(base_dir), rel_to_base, as_attachment=True)

    except Exception as e:
        server_logger.error(f"Error downloading file '{rel_path}': {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/services/discord/send-file', methods=['POST'])
def api_discord_send_file():
    """Request the Discord bot to send a file from data/ to its default channel.

    Body: { "path": "analysis_ready/combined_data.csv" | "combined/subnets_82_94.csv", "channel_id": 1234567890? }
    Only allows files under data/. Enforces a size cap via DISCORD_MAX_ATTACHMENT_BYTES.
    """
    try:
        if 'discord_service' not in globals() or discord_service is None:
            return jsonify({"success": False, "error": "Discord service not available"}), 503

        payload = request.get_json(force=True) or {}
        rel_path = str(payload.get('path', '')).strip()
        channel_id = payload.get('channel_id')

        if not rel_path:
            return jsonify({"success": False, "error": "path is required"}), 400

        base_dir = (project_root / 'data').resolve()
        requested_path = (base_dir / rel_path).resolve()

        if not str(requested_path).startswith(str(base_dir)):
            return jsonify({"success": False, "error": "Invalid path"}), 400
        if not requested_path.exists() or not requested_path.is_file():
            return jsonify({"success": False, "error": "File not found"}), 404

        # Queue the file send on the bot's outbound queue
        try:
            discord_service.notify_file(str(requested_path), channel_id=channel_id)
            return jsonify({"success": True, "queued": True})
        except Exception as e:
            server_logger.error(f"Failed to queue discord file send: {e}")
            return jsonify({"success": False, "error": str(e)}), 500
    except Exception as e:
        server_logger.error(f"Error in discord send-file API: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/chat', methods=['POST'])
def chat_with_orchestrator():
    """Chat interface with orchestrator agent - CLI-like experience"""
    if not orchestrator_ready:
        error_msg = "The orchestrator system is not available. Please check the backend configuration."
        server_logger.error("Chat request failed - orchestrator not ready")
        return jsonify({"error": "Orchestrator not available", "response": error_msg}), 503
    
    try:
        start_time = time.time()
        data = request.get_json()
        user_message = data.get('message', '')
        session_id = data.get('session_id', str(uuid.uuid4()))
        
        if not user_message:
            return jsonify({"error": "Message is required"}), 400
        
        server_logger.info(f"Processing chat message from session {session_id}: {user_message[:100]}...")
        
        # Log the interaction
        log_agent_interaction(user_message, "Processing with orchestrator agent...", [])

        # Process message with actual orchestrator agent
        try:
            from agents.orchestrator_agent import OrchestratorState
            # Load session memory (for multi-interface continuity)
            try:
                from tools.tools_orchestrator import get_session_memory as _get_session_memory
                sess = _get_session_memory.invoke({"session_id": session_id}) if hasattr(_get_session_memory, 'invoke') else _get_session_memory(session_id=session_id)
                session_memory = (sess.get('data') if isinstance(sess, dict) else {}) or {}
            except Exception:
                session_memory = {}
            
            # Create orchestrator state
            initial_state = OrchestratorState(
                messages=[{"role": "user", "content": user_message}],
                workflow_context={"session_id": session_id, "session_memory": session_memory},
                agent_results={},
                execution_history=[]
            )
            
            # Invoke orchestrator agent with timeout protection
            orchestrator_logger.info(f"Invoking orchestrator for: {user_message}")
            
            import threading
            import queue
            
            # Use threading-based timeout instead of signal (which doesn't work in Flask threads)
            result_queue = queue.Queue()
            exception_queue = queue.Queue()
            
            def orchestrator_worker():
                try:
                    result = orchestrator_agent.invoke(initial_state, orchestrator_config)
                    result_queue.put(result)
                except Exception as e:
                    exception_queue.put(e)
            
            # Start orchestrator in separate thread
            worker_thread = threading.Thread(target=orchestrator_worker, daemon=True)
            worker_thread.start()
            # Configurable chat timeout (env ORCHESTRATOR_CHAT_TIMEOUT_SECONDS, default 120)
            try:
                chat_timeout = int(os.getenv("ORCHESTRATOR_CHAT_TIMEOUT_SECONDS", "120"))
            except Exception:
                chat_timeout = 120
            worker_thread.join(timeout=chat_timeout)
            
            # Check if thread completed or timed out
            if worker_thread.is_alive():
                raise TimeoutError(f"Orchestrator request timed out after {chat_timeout} seconds")
            
            # Get result or exception
            if not exception_queue.empty():
                raise exception_queue.get()
            
            if not result_queue.empty():
                result = result_queue.get()
            else:
                raise RuntimeError("Orchestrator completed but returned no result")
            
            # Extract response from agent result
            if result and "messages" in result:
                last_message = result["messages"][-1]
                if hasattr(last_message, 'content'):
                    response = last_message.content
                else:
                    response = str(last_message)
            else:
                response = "I processed your request successfully. The orchestrator has coordinated the necessary agents to handle your query."
            
            # Curated suggested commands for the UI (optional)
            suggested_commands = [
                "stake list",
                "portfolio status",
                "workflow: stake_by_timeframe_returns",
                "workflow: complete_portfolio_analysis",
                "open returns",
                "run anomaly detection now",
            ]

            # Log successful interaction
            duration = time.time() - start_time
            log_agent_interaction(user_message, response, [])
            log_api_call("/api/chat", {"message_length": len(user_message)}, len(response), duration)
            # Append session event for continuity
            try:
                from tools.tools_orchestrator import append_session_event as _append_session_event
                _ = _append_session_event.invoke({
                    "session_id": session_id,
                    "event": {
                        "type": "chat",
                        "request_preview": user_message[:200],
                        "response_preview": (response or "")[:200],
                        "duration_s": round(duration, 3)
                    }
                })
            except Exception:
                pass
            
            # Extract workflow_id if present, or optionally synthesize one
            workflow_id = None
            try:
                if isinstance(result, dict):
                    # Common locations the orchestrator might set
                    workflow_id = (
                        result.get("workflow_id")
                        or (result.get("agent_results", {}) or {}).get("workflow_id")
                    )
            except Exception:
                workflow_id = None
            if not workflow_id and os.getenv("ORCHESTRATOR_ALWAYS_RETURN_WORKFLOW_ID", "0") in ("1","true","True"):
                workflow_id = f"adhoc_{uuid.uuid4().hex[:8]}"

            # Emit chat activity via WebSocket
            socketio.emit('chat_message', {
                "user_message": user_message,
                "assistant_response": response,
                "session_id": session_id,
                "orchestrator_result": result.get("agent_results", {}) if isinstance(result, dict) else {},
                "workflow_id": workflow_id,
                "timestamp": datetime.now().isoformat()
            })
            
            server_logger.info(f"Chat response generated successfully in {duration:.2f}s")
            
            return jsonify({
                "success": True,
                "response": response,
                "session_id": session_id,
                "orchestrator_result": result.get("agent_results", {}) if isinstance(result, dict) else {},
                "workflow_id": workflow_id,
                "commands": suggested_commands,
                "available_commands": suggested_commands,
                "processing_time": duration,
                "timestamp": datetime.now().isoformat()
            })
            
        except Exception as orchestrator_error:
            # Enhanced error handling for specific error types
            error_str = str(orchestrator_error)
            
            if "error parsing tool call" in error_str or "invalid character" in error_str:
                error_msg = "I encountered a parsing issue while generating tool calls. This may be due to context length limits. Please try rephrasing your request or breaking it into smaller parts."
                server_logger.error(f"JSON parsing error in orchestrator: {orchestrator_error}")
            elif "timeout" in error_str.lower() or "timed out" in error_str.lower():
                error_msg = "The request timed out while coordinating with agents. Please try again or simplify your request."
                server_logger.error(f"Orchestrator timeout: {orchestrator_error}")
            else:
                error_msg = f"I encountered an issue while coordinating with the agents: {str(orchestrator_error)}"
                server_logger.error(f"Orchestrator invocation failed: {orchestrator_error}")
            
            orchestrator_logger.error(f"Failed to process user message: {orchestrator_error}")
            
            # Provide suggestions even on error
            return jsonify({
                "success": False,
                "response": error_msg,
                "error": str(orchestrator_error),
                "session_id": session_id,
                "commands": [
                    "stake list",
                    "portfolio status",
                    "run anomaly detection now"
                ],
                "timestamp": datetime.now().isoformat()
            })
        
    except Exception as e:
        server_logger.error(f"Error in chat endpoint: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/orchestrator/workflow/<workflow_id>/context', methods=['GET','POST'])
def api_workflow_context(workflow_id: str):
    if request.method == 'GET':
        try:
            from tools.tools_orchestrator import get_shared_context
            res = get_shared_context.invoke({"workflow_id": workflow_id})
            return jsonify(res)
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    else:
        try:
            payload = request.get_json(force=True) or {}
            from tools.tools_orchestrator import update_shared_context
            res = update_shared_context.invoke({
                "workflow_id": workflow_id,
                "updates": payload.get("updates", {}),
                "mode": payload.get("mode", "merge")
            })
            return jsonify(res)
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/orchestrator/workflow/<workflow_id>/artifacts', methods=['GET','POST'])
def api_workflow_artifacts(workflow_id: str):
    if request.method == 'GET':
        try:
            from tools.tools_orchestrator import list_artifacts
            res = list_artifacts.invoke({"workflow_id": workflow_id})
            return jsonify(res)
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500
    else:
        try:
            payload = request.get_json(force=True) or {}
            from tools.tools_orchestrator import attach_artifact
            res = attach_artifact.invoke({
                "workflow_id": workflow_id,
                "label": payload.get("label", "artifact"),
                "path": payload.get("path", ""),
                "metadata": payload.get("metadata", {})
            })
            return jsonify(res)
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/orchestrator/workflow/<workflow_id>/search', methods=['GET'])
def api_workflow_search(workflow_id: str):
    try:
        q = request.args.get('q', '')
        from tools.tools_orchestrator import search_context
        res = search_context.invoke({"workflow_id": workflow_id, "query": q})
        return jsonify(res)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/sessions/<session_id>', methods=['GET','POST'])
def api_sessions(session_id: str):
    try:
        if request.method == 'GET':
            from tools.tools_orchestrator import get_session_memory
            res = get_session_memory.invoke({"session_id": session_id})
            return jsonify(res)
        else:
            payload = request.get_json(force=True) or {}
            from tools.tools_orchestrator import update_session_memory
            res = update_session_memory.invoke({
                "session_id": session_id,
                "updates": payload.get("updates", {}),
                "mode": payload.get("mode", "merge")
            })
            return jsonify(res)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

def start_workflow_streaming(workflow_id: str):
    """Start real-time workflow progress streaming"""
    def stream_progress():
        """Stream workflow progress updates"""
        try:
            while workflow_id in active_workflows:
                # Get current workflow status
                status = active_workflows[workflow_id]
                
                if status.get("status") in ["completed", "failed", "stopped"]:
                    break
                
                # Emit progress update
                socketio.emit('workflow_progress', {
                    "workflow_id": workflow_id,
                    "progress": status,
                    "logs": [
                        {
                            "timestamp": datetime.now().isoformat(),
                            "level": "info",
                            "message": f"Workflow {workflow_id} progressing...",
                            "agent": status.get("current_step_agent", "system")
                        }
                    ],
                    "timestamp": datetime.now().isoformat()
                })
                
                time.sleep(2)  # Update every 2 seconds
                
        except Exception as e:
            server_logger.error(f"Error in workflow streaming: {e}")
    
    # Start streaming thread
    if workflow_id not in workflow_streams:
        stream_thread = threading.Thread(target=stream_progress, daemon=True)
        workflow_streams[workflow_id] = stream_thread
        stream_thread.start()

## WebSocket handlers moved to server/sockets/events.py

# Error handlers
@app.errorhandler(404)
def not_found(error):
    """Serve React app for client-side routing; avoid 500 on missing static."""
    try:
        # Special-case favicon to avoid noisy 500s when no static assets exist
        from flask import request
        if request.path.endswith("/favicon.ico"):
            # Empty 204 keeps logs clean when no favicon is provided
            return ("", 204)

        if app.static_folder:
            return send_from_directory(app.static_folder, 'index.html')
    except Exception:
        pass
    from flask import jsonify
    return jsonify({"error": "Not Found"}), 404

@app.errorhandler(500)
def handle_server_error(error):
    return jsonify({"error": "Internal server error"}), 500

if __name__ == '__main__':
    # Set startup time
    app.start_time = time.time()
    
    # Logging is configured via config/logging_config.py
    server_logger.info("Enhanced server starting up...")
    # Force-disable Flask debug to avoid /dev/shm permission issues in constrained envs
    # Normalize environment to avoid werkzeug debug/reloader edge cases
    for key in ['FLASK_DEBUG', 'FLASK_ENV', 'WERKZEUG_USE_DEBUGGER', 'WERKZEUG_RUN_MAIN', 'WERKZEUG_SERVER_FD']:
        try:
            os.environ.pop(key, None)
        except Exception:
            pass
    app.debug = False
    app.config['DEBUG'] = False
    app.config['ENV'] = 'production'
    
    startup_msg = "\n" + "="*60 + "\n"
    startup_msg += "🚀 ENHANCED BITTENSOR FRONTEND & API SERVER\n"
    startup_msg += "="*60 + "\n"
    startup_msg += f"✅ Orchestrator Ready: {orchestrator_ready}\n"
    startup_msg += f"📊 React Frontend: http://localhost:5001\n"
    startup_msg += f"🔌 WebSocket Support: Enabled\n"
    startup_msg += f"🌐 API Endpoints: /api/*\n"
    startup_msg += f"📈 Real-time Updates: Enabled\n"
    startup_msg += f"📝 Logging: Enhanced with logs/logger.py\n"
    startup_msg += "="*60
    
    print(startup_msg)
    server_logger.info("Enhanced Bittensor server starting")
    # Log active risk profile for staking at startup
    try:
        from tools import tools_stake_enhanced as _tse
        rc = _tse.get_risk_config.invoke({}) if hasattr(_tse.get_risk_config, 'invoke') else _tse.get_risk_config()
        active_profile = (rc or {}).get("active_profile", "unknown")
        server_logger.info(f"Active risk profile: {active_profile}")
    except Exception as _e:
        server_logger.warning(f"Could not determine active risk profile at startup: {_e}")
    # Warn when Taostats auth is not configured to avoid 401 spam
    try:
        from config.config import is_taostats_auth_configured
        if not is_taostats_auth_configured():
            server_logger.warning(
                "Taostats API auth not configured (set TAOSTATS_API_KEY or TAOSTATS_AUTH in .env). "
                "Live data endpoints may return 401 until configured."
            )
    except Exception as _e:
        server_logger.warning(f"Could not check Taostats auth configuration: {_e}")
    orchestrator_logger.info(f"Orchestrator integration status: {orchestrator_ready}")
    # Start background services (delegated through bootstrap for hub wiring)
    try:
        from server.bootstrap.services import start_background_services_bootstrap
        start_background_services_bootstrap()
    except Exception:
        # Fallback to legacy starter
        start_background_services()

    # Start heartbeat watchdog to track background service liveness
    try:
        from services.heartbeat import register_service as _hb_register, update_heartbeat as _hb_update
        def start_heartbeat_watchdog():
            # Initial registration for known services
            try:
                if 'ohlc_service' in globals() and ohlc_service is not None:
                    st = ohlc_service.status()
                    _hb_register('ohlc_minute', True, st.get('interval_seconds'))
                    _hb_update('ohlc_minute')
                if 'minute_spike_service' in globals() and minute_spike_service is not None:
                    st = minute_spike_service.status()
                    _hb_register('minute_spike', True, st.get('interval_seconds'))
                    _hb_update('minute_spike')
                if 'price_alert_service' in globals() and price_alert_service is not None:
                    st = price_alert_service.status()
                    _hb_register('price_alert', True, st.get('interval_seconds'))
                    _hb_update('price_alert')
                if 'all_subnet_alert_service' in globals() and all_subnet_alert_service is not None:
                    st = all_subnet_alert_service.status()
                    _hb_register('all_subnet_alert', True, st.get('interval_seconds'))
                    _hb_update('all_subnet_alert')
                if 'five_minute_alert_service' in globals() and five_minute_alert_service is not None:
                    st = five_minute_alert_service.status()
                    _hb_register('five_minute_alert', True, st.get('interval_seconds'))
                    _hb_update('five_minute_alert')
                if 'portfolio_risk_service' in globals() and portfolio_risk_service is not None:
                    st = portfolio_risk_service.status()
                    _hb_register('portfolio_risk', True, st.get('interval_seconds'))
                    _hb_update('portfolio_risk')
                if 'rebalance_alert_service' in globals() and rebalance_alert_service is not None:
                    st = rebalance_alert_service.status()
                    _hb_register('rebalance_alert', True, st.get('interval_seconds'))
                    _hb_update('rebalance_alert')
                if 'anomaly_service' in globals() and anomaly_service is not None:
                    st = anomaly_service.status()
                    _hb_register('anomaly_detector', True, st.get('interval_seconds'))
                    _hb_update('anomaly_detector')
                if 'alerts_router_service' in globals() and alerts_router_service is not None:
                    _hb_register('alerts_router', True, None)
                    _hb_update('alerts_router')
                if 'discord_service' in globals() and discord_service is not None:
                    _hb_register('discord_bot', True, None)
                    _hb_update('discord_bot')
                if 'subnet_registry_thread' in globals() and subnet_registry_thread is not None:
                    _hb_register('subnet_registry', True, int(os.getenv('SUBNET_REGISTRY_REFRESH_SECONDS', '3600').split()[0]))
                    _hb_update('subnet_registry')
            except Exception:
                pass
            # Watchdog loop
            def _loop():
                from services.heartbeat import update_heartbeat as _upd, set_interval as _set
                while True:
                    try:
                        if 'ohlc_service' in globals() and ohlc_service is not None and ohlc_service.status().get('running'):
                            _upd('ohlc_minute'); _set('ohlc_minute', ohlc_service.status().get('interval_seconds'))
                        if 'minute_spike_service' in globals() and minute_spike_service is not None and minute_spike_service.status().get('running'):
                            _upd('minute_spike'); _set('minute_spike', minute_spike_service.status().get('interval_seconds'))
                        if 'price_alert_service' in globals() and price_alert_service is not None and price_alert_service.status().get('running'):
                            _upd('price_alert'); _set('price_alert', price_alert_service.status().get('interval_seconds'))
                        if 'all_subnet_alert_service' in globals() and all_subnet_alert_service is not None and all_subnet_alert_service.status().get('running'):
                            _upd('all_subnet_alert'); _set('all_subnet_alert', all_subnet_alert_service.status().get('interval_seconds'))
                        if 'five_minute_alert_service' in globals() and five_minute_alert_service is not None and five_minute_alert_service.status().get('running'):
                            _upd('five_minute_alert'); _set('five_minute_alert', five_minute_alert_service.status().get('interval_seconds'))
                        if 'portfolio_risk_service' in globals() and portfolio_risk_service is not None and portfolio_risk_service.status().get('running'):
                            _upd('portfolio_risk'); _set('portfolio_risk', portfolio_risk_service.status().get('interval_seconds'))
                        if 'rebalance_alert_service' in globals() and rebalance_alert_service is not None and rebalance_alert_service.status().get('running'):
                            _upd('rebalance_alert'); _set('rebalance_alert', rebalance_alert_service.status().get('interval_seconds'))
                        if 'anomaly_service' in globals() and anomaly_service is not None and anomaly_service.status().get('running'):
                            _upd('anomaly_detector'); _set('anomaly_detector', anomaly_service.status().get('interval_seconds'))
                        if 'alerts_router_service' in globals() and alerts_router_service is not None:
                            _upd('alerts_router')
                        if 'subnet_registry_thread' in globals() and subnet_registry_thread is not None and subnet_registry_thread.is_alive():
                            _upd('subnet_registry')
                        if 'discord_service' in globals() and discord_service is not None:
                            _upd('discord_bot')
                    except Exception:
                        pass
                    time.sleep(10.0)
            threading.Thread(target=_loop, name='HeartbeatWatchdog', daemon=True).start()

        # Fire it up
        start_heartbeat_watchdog()
    except Exception:
        pass

    # Trading Advisor API Endpoints
# ------------------------

@app.route('/api/trading-advisor', methods=['POST'])
def api_trading_advisor():
    """Get AI-powered trading advice"""
    try:
        data = request.get_json() or {}
        query = data.get('query', 'What should I trade today?')
        mode = data.get('mode', 'manual')
        
        result = get_trading_advice.invoke({'query': query, 'mode': mode})
        
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error in trading advisor API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/trading-advisor/quick-assessment', methods=['GET'])
def api_quick_market_assessment():
    """Get quick market assessment"""
    try:
        result = get_quick_market_assessment.invoke({})
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error in quick assessment API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/trading-advisor/portfolio-analysis', methods=['GET'])
def api_portfolio_analysis():
    """Analyze portfolio and get recommendations"""
    try:
        result = analyze_portfolio_recommendations.invoke({})
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error in portfolio analysis API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/trading-advisor/subnet-opportunities', methods=['POST'])
def api_subnet_opportunities():
    """Assess subnet trading opportunities"""
    try:
        data = request.get_json() or {}
        subnet_ids = data.get('subnet_ids', '')
        
        result = assess_subnet_opportunities.invoke({'subnet_ids': subnet_ids})
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error in subnet opportunities API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/trading-advisor/risk-adjusted', methods=['POST'])
def api_risk_adjusted_advice():
    """Get risk-adjusted trading advice"""
    try:
        data = request.get_json() or {}
        risk_tolerance = data.get('risk_tolerance', 'medium')
        
        result = get_risk_adjusted_advice.invoke({'risk_tolerance': risk_tolerance})
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error in risk-adjusted advice API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/trading-advisor/automated-plan', methods=['POST'])
def api_automated_trading_plan():
    """Create automated trading plan"""
    try:
        data = request.get_json() or {}
        investment_amount = float(data.get('investment_amount', 0.0))
        
        result = create_automated_trading_plan.invoke({'investment_amount': investment_amount})
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error in automated plan API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/trading-advisor/history', methods=['GET'])
def api_trading_advice_history():
    """Get trading advice history"""
    try:
        limit = int(request.args.get('limit', 10))
        result = load_trading_advice_history.invoke({'limit': limit})
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error in advice history API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/trading-advisor/save', methods=['POST'])
def api_save_trading_advice():
    """Save trading advice"""
    try:
        data = request.get_json() or {}
        advice_data = data.get('advice_data', {})
        filename = data.get('filename', '')
        
        result = save_trading_advice.invoke({'advice_data': advice_data, 'filename': filename})
        return jsonify(result)
    except Exception as e:
        server_logger.error(f"Error saving trading advice: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == '__main__':
    # Display final startup summary before running server
    try:
        from config.startup_config_display import get_critical_timeouts
        timeouts = get_critical_timeouts()
        server_logger.info("🚀 SERVER STARTING - Critical Timeouts Summary:")
        server_logger.info(f"   Discord Chat Timeout: {timeouts['discord_chat_timeout']}s")
        server_logger.info(f"   Orchestrator Timeout: {timeouts['orchestrator_timeout']}s")
        server_logger.info(f"   Rate Limit: {timeouts['rate_limit_seconds']}s")
        server_logger.info("📝 To adjust timeouts, edit config/services/services_config.yaml or set environment variables")
        server_logger.info("=" * 80)
    except Exception as e:
        server_logger.warning(f"Could not display timeout summary: {e}")
    
    # Run the server (avoid debug in restricted environments)
    debug_enabled = False
    host = os.getenv('FLASK_HOST', '127.0.0.1')
    server_logger.info(f"🌐 Starting Flask server on {host}:5001")
    socketio.run(
        app,
        host=host,
        port=5001,
        debug=debug_enabled,
        use_debugger=False,
        use_reloader=False,
        allow_unsafe_werkzeug=True
    )
