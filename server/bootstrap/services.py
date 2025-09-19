from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Any, Optional

from config.logging_config import get_logger
from server.service_hub import set_service

# Local service state (kept here to avoid app_enhanced bloat)
_logger = get_logger("bootstrap.services", extra={"service": "server"})
_project_root = Path(__file__).resolve().parents[1]

_subnet_registry_thread: Optional[threading.Thread] = None
_subnet_registry_stop = threading.Event()


def get_subnet_registry_thread() -> Optional[threading.Thread]:
    return _subnet_registry_thread


def start_subnet_registry_refresher(btcli_list_callable) -> bool:
    """Start background refresher for subnet registry using provided callable.

    btcli_list_callable: a callable that, when invoked, refreshes and persists subnet list.
    """
    global _subnet_registry_thread
    if _subnet_registry_thread and _subnet_registry_thread.is_alive():
        return False

    def _loop():
        interval = int(os.getenv("SUBNET_REGISTRY_REFRESH_SECONDS", "3600").split()[0])
        try:
            _logger.info("SubnetRegistryRefresher: initial refresh via btcli_subnet_list")
            try:
                btcli_list_callable.invoke({})  # type: ignore[attr-defined]
            except Exception:
                btcli_list_callable()
        except Exception as e:
            _logger.error(f"SubnetRegistryRefresher initial refresh failed: {e}")
        while not _subnet_registry_stop.is_set():
            _subnet_registry_stop.wait(interval)
            if _subnet_registry_stop.is_set():
                break
            try:
                _logger.info("SubnetRegistryRefresher: periodic refresh via btcli_subnet_list")
                try:
                    btcli_list_callable.invoke({})  # type: ignore[attr-defined]
                except Exception:
                    btcli_list_callable()
            except Exception as e:
                _logger.error(f"SubnetRegistryRefresher periodic refresh failed: {e}")

    _subnet_registry_thread = threading.Thread(target=_loop, name="SubnetRegistryRefresher", daemon=True)
    _subnet_registry_thread.start()
    return True


def register_services_in_hub(**services: Any) -> None:
    """Helper to register provided service instances into the hub."""
    for name, svc in services.items():
        try:
            set_service(name, svc)
        except Exception:
            pass


def start_all_services_delegate() -> dict:
    """Temporary delegate that starts services via app_enhanced, then registers to hub.

    This is an intermediate step to reduce server/app_enhanced.py responsibilities
    without rewriting the full startup logic in one pass. Next step will migrate
    the concrete startup code here and have app_enhanced call this function only.
    """
    import server.app_enhanced as mod
    try:
        # Start services using existing implementation
        mod.start_background_services()
    except Exception as e:
        _logger.error(f"start_background_services failed: {e}")

    # Snapshot references and register to hub
    svc_names = [
        "ohlc_service",
        "minute_spike_service",
        "alerts_router_service",
        "anomaly_service",
        "price_alert_service",
        "all_subnet_alert_service",
        "portfolio_risk_service",
        "rebalance_alert_service",
        "rebalance_exec_service",
        "discord_service",
        "subnet_docs_service",
        "price_snapshot_service",
    ]
    out: dict[str, Any] = {}
    for n in svc_names:
        try:
            val = getattr(mod, n, None)
            out[n] = val
            set_service(n, val)
        except Exception:
            out[n] = None
    return out


def start_background_services_bootstrap() -> dict:
    """Start key background services here and register them into the hub and module globals.

    This function gradually replaces app_enhanced.start_background_services.
    Currently starts: Discord bot (if enabled), OHLCMinuteService, MinuteSpikeCollectorService,
    AlertsRouterService, AnomalyDetectorService. Additional services can be migrated next.
    """
    import json as _json
    from pathlib import Path as _Path
    import server.app_enhanced as mod

    def _abs_path(value: str | None, default_rel: str) -> str:
        if not value:
            return str(_project_root / default_rel)
        p = _Path(value)
        return str(p if p.is_absolute() else (_project_root / p))

    # Discord
    try:
        enable_discord = os.getenv("ENABLE_DISCORD_BOT", "1") in ("1", "true", "True")
        discord_token = os.getenv("DISCORD_BOT_TOKEN") or os.getenv("DISCORD_TOKEN")
        if enable_discord and discord_token:
            from services.discord.discord_bot_service_enhanced import DiscordBotService
            mod.server_logger.info("Starting Discord bot service", extra={"extra": {"token_prefix": discord_token[:10]}})
            mod.discord_service = DiscordBotService(
                token=discord_token,
                orchestrator={"execute_agent_command": mod.execute_agent_command} if getattr(mod, 'orchestrator_ready', False) else None,
            )
            mod.discord_service.start()
            set_service("discord_service", mod.discord_service)
            mod.server_logger.info("✅ DiscordBotService started successfully")
        elif enable_discord and not discord_token:
            mod.server_logger.warning("Discord bot enabled but no DISCORD_TOKEN found")
    except Exception as e:
        mod.server_logger.error(f"Failed to start DiscordBotService: {e}")

    # OHLC Minute Service
    try:
        from services.monitoring.ohlc_minute_service import OHLCMinuteService
        interval_seconds = int(os.getenv("OHLC_SERVICE_INTERVAL_SECONDS", "3600"))
        hours_from_end = int(os.getenv("OHLC_SERVICE_HOURS_FROM_END", "1"))
        res = os.getenv("OHLC_SERVICE_RES", "1m")
        max_subnet_id = int(os.getenv("OHLC_SERVICE_MAX_SUBNET_ID", "128"))
        db_path = _abs_path(os.getenv("OHLC_DB_PATH", "data/market_data.db"), "data/market_data.db")
        snapshot_dir = _abs_path(os.getenv("OHLC_SNAPSHOT_DIR", "data/servicesnapshots"), "data/servicesnapshots")

        def _on_ohlc_complete(summary: dict):
            ds = getattr(mod, 'discord_service', None)
            if ds is not None:
                try:
                    ds.notify_ohlc_summary(summary)
                except Exception:
                    pass

        mod.ohlc_service = OHLCMinuteService(
            interval_seconds=interval_seconds,
            hours_from_end=hours_from_end,
            res=res,
            max_subnet_id=max_subnet_id,
            db_path=db_path,
            table_name="subnet_ohlc_minute",
            snapshot_dir=snapshot_dir,
            on_cycle_complete=_on_ohlc_complete if getattr(mod, 'discord_service', None) else None,
            align_to_hour=os.getenv("OHLC_ALIGN_TO_HOUR", "1") in ("1", "true", "True"),
            state_file=_abs_path(os.getenv("OHLC_STATE_PATH", "data/servicesnapshots/ohlc_minute_state.json"), "data/servicesnapshots/ohlc_minute_state.json"),
        )
        if mod.ohlc_service.start():
            mod.server_logger.info("OHLCMinuteService started successfully")
        else:
            mod.server_logger.warning("OHLCMinuteService was already running")
        set_service("ohlc_service", mod.ohlc_service)
    except Exception as e:
        mod.server_logger.error(f"Failed to start OHLCMinuteService: {e}")

    # OHLC Multi-Interval Scheduler (15m for staked, 1h for all)
    try:
        enable_multi = os.getenv("ENABLE_OHLC_MULTI_INTERVAL", "1") in ("1", "true", "True")
        if enable_multi:
            from services.monitoring.ohlc_multi_interval_service import OHLCMultiIntervalService
            staked_interval = int(os.getenv("STAKED_INTERVAL_SECONDS", "900").split()[0])
            all_interval = int(os.getenv("ALL_INTERVAL_SECONDS", "3600").split()[0])
            staked_hours = int(os.getenv("STAKED_HOURS_FROM_END", "24").split()[0])
            all_hours = int(os.getenv("ALL_HOURS_FROM_END", "48").split()[0])
            db_path_multi = _abs_path(os.getenv("OHLC_DB_PATH", "data/market_data.db"), "data/market_data.db")

            mod.ohlc_multi_interval_service = OHLCMultiIntervalService(
                staked_interval_seconds=staked_interval,
                all_interval_seconds=all_interval,
                staked_hours_from_end=staked_hours,
                all_hours_from_end=all_hours,
                db_path=db_path_multi,
            )
            if mod.ohlc_multi_interval_service.start():
                mod.server_logger.info("OHLCMultiIntervalService started successfully")
            else:
                mod.server_logger.warning("OHLCMultiIntervalService was already running")
            set_service("ohlc_multi_interval_service", mod.ohlc_multi_interval_service)
    except Exception as e:
        mod.server_logger.error(f"Failed to start OHLCMultiIntervalService: {e}")

    # Minute Spike Collector
    try:
        from services.monitoring.minute_spike_service import MinuteSpikeCollectorService
        ms_interval = int(os.getenv("MINUTE_SPIKE_INTERVAL_SECONDS", "300").split()[0])
        ms_hours = int(os.getenv("MINUTE_SPIKE_HOURS_FROM_END", "2").split()[0])

        def _on_ms_complete(summary: dict):
            try:
                hot = int(summary.get('evaluated', 0) or 0)
                ok = bool(summary.get('success', False))
                ds = getattr(mod, 'discord_service', None)
                if ds is not None and hot > 0:
                    fields = [
                        {"name": "Status", "value": "ok" if ok else "failed", "inline": True},
                        {"name": "Hot Count", "value": str(hot), "inline": True},
                    ]
                    ds.notify_embed({
                        "title": "⚡ Minute Spike Collector",
                        "description": "1m refresh for hot netuids",
                        "color": 0xf59e0b if ok else 0xef4444,
                        "fields": fields,
                        "buttons": []
                    })
                ars = getattr(mod, 'alerts_router_service', None)
                if ars is not None and hot > 0:
                    ars.emit_alert(
                        source="minute_spike",
                        severity="info" if ok else "warning",
                        message=f"Minute Spike cycle evaluated {hot} hot netuids",
                        payload={"hot_count": hot, "ok": ok},
                        channels=["discord"],
                    )
            except Exception:
                pass

        mod.minute_spike_service = MinuteSpikeCollectorService(
            interval_seconds=ms_interval,
            hours_from_end=ms_hours,
            res="1m",
            on_cycle_complete=_on_ms_complete if getattr(mod, 'discord_service', None) else None
        )
        if mod.minute_spike_service.start():
            mod.server_logger.info("MinuteSpikeCollectorService started successfully")
        set_service("minute_spike_service", mod.minute_spike_service)
    except Exception as e:
        mod.server_logger.error(f"Failed to start MinuteSpikeCollectorService: {e}")

    # Alerts Router + Anomaly Detector
    try:
        from services.notify.email_notifier import EmailNotifier
        from services.notify.slack_notifier import SlackNotifier
        from services.alerts.alerts_router_service import AlertsRouterService

        cooldown_seconds = 300
        try:
            cooldown_val = os.getenv("ALERTS_ROUTER_COOLDOWN", "300").strip()
            cooldown_seconds = int(cooldown_val) if cooldown_val else 300
        except Exception:
            pass
        per_source_cooldown = {}
        quota_limits = {}
        try:
            if os.getenv("ALERTS_PER_SOURCE_COOLDOWN"):
                per_source_cooldown = _json.loads(os.getenv("ALERTS_PER_SOURCE_COOLDOWN", "{}"))
        except Exception:
            pass
        try:
            if os.getenv("ALERTS_QUOTA_LIMITS"):
                quota_limits = _json.loads(os.getenv("ALERTS_QUOTA_LIMITS", "{}"))
        except Exception:
            pass

        mod.alerts_router_service = AlertsRouterService(
            discord_service=getattr(mod, 'discord_service', None),
            email_notifier=EmailNotifier(),
            slack_notifier=SlackNotifier(),
            cooldown_seconds=cooldown_seconds,
            per_source_cooldown=per_source_cooldown,
            quota_limits=quota_limits,
        )
        mod.alerts_router_service.start()
        set_service("alerts_router_service", mod.alerts_router_service)
        mod.server_logger.info("AlertsRouterService started")
    except Exception as e:
        mod.server_logger.error(f"Failed to start AlertsRouterService: {e}")

    try:
        from services.monitoring.anomaly_detector_service import AnomalyDetectorService
        mod.anomaly_service = AnomalyDetectorService(
            interval_seconds=int(os.getenv("ANOMALY_INTERVAL_SECONDS", "900")),
            threshold=float(os.getenv("ANOMALY_Z_THRESHOLD", "2.5")),
            alerts_router=getattr(mod, 'alerts_router_service', None),
        )
        mod.anomaly_service.start()
        set_service("anomaly_service", mod.anomaly_service)
        mod.server_logger.info("AnomalyDetectorService started")
    except Exception as e:
        mod.server_logger.error(f"Failed to start AnomalyDetectorService: {e}")

    # Initialize shared Generic DB Service (centralized)
    try:
        from services.core.generic_db_service import get_generic_db_service
        _ = get_generic_db_service()
        mod.server_logger.info("GenericDBService initialized")
    except Exception as e:
        mod.server_logger.error(f"Failed to initialize GenericDBService: {e}")

    # Subnet Docs Service
    try:
        from services.data.subnet_docs_service import SubnetDocsService
        mod.subnet_docs_service = SubnetDocsService()
        set_service("subnet_docs_service", mod.subnet_docs_service)
        mod.server_logger.info("SubnetDocsService ready")
        # Optional discovery crawler
        try:
            if os.getenv("SUBNET_DOCS_DISCOVERY_ENABLED", "0") in ("1","true","True"):
                if hasattr(mod, '_start_subnet_docs_crawler'):
                    mod._start_subnet_docs_crawler()
        except Exception as e:
            mod.server_logger.error(f"Failed to start SubnetDocs crawler: {e}")
    except Exception as e:
        mod.server_logger.error(f"Failed to init SubnetDocsService: {e}")

    # Price Snapshot loop (optional)
    try:
        if os.getenv("ENABLE_PRICE_SNAPSHOT_SERVICE", "0") in ("1","true","True"):
            from services.data.price_snapshot_service import PriceSnapshotService
            interval_ps = int((os.getenv("PRICE_SNAPSHOT_INTERVAL_SECONDS") or "900").split()[0])
            discord_notify = os.getenv("PRICE_SNAPSHOT_DISCORD_NOTIFY", "0") in ("1","true","True")
            mod.price_snapshot_service = PriceSnapshotService()
            mod._price_snapshot_stop = getattr(mod, '_price_snapshot_stop', threading.Event())
            def _ps_loop():
                try:
                    mod.price_snapshot_service.run_now(discord_notify=discord_notify)
                except Exception as _e:
                    mod.server_logger.error(f"PriceSnapshot initial run failed: {_e}")
                while not mod._price_snapshot_stop.is_set():
                    mod._price_snapshot_stop.wait(max(30, interval_ps))
                    if mod._price_snapshot_stop.is_set():
                        break
                    try:
                        mod.price_snapshot_service.run_now(discord_notify=discord_notify)
                    except Exception as _e:
                        mod.server_logger.error(f"PriceSnapshot periodic run failed: {_e}")
            mod._price_snapshot_thread = threading.Thread(target=_ps_loop, name="PriceSnapshotService", daemon=True)
            mod._price_snapshot_thread.start()
            set_service("price_snapshot_service", mod.price_snapshot_service)
            mod.server_logger.info("PriceSnapshotService loop started")
    except Exception as e:
        mod.server_logger.error(f"Failed to start PriceSnapshotService loop: {e}")

    # Price Alert Service (optional)
    try:
        if os.getenv("ENABLE_PRICE_ALERT_SERVICE", "1") in ("1","true","True"):
            from services.alerts.price_alert_service import PriceAlertService
            alert_interval = int((os.getenv("PRICE_ALERT_INTERVAL_SECONDS") or "900").split()[0])
            min_change = float((os.getenv("PRICE_ALERT_MIN_CHANGE_PCT") or "7").split()[0])
            chan_id = os.getenv("DISCORD_ALERTS_CHANNEL_ID") or os.getenv("DISCORD_CHANNEL_ID")
            mod.price_alert_service = PriceAlertService(
                interval_seconds=alert_interval,
                min_change_pct=min_change,
                alert_channel_id=chan_id,
                discord_service=getattr(mod, 'discord_service', None),
            )
            if mod.price_alert_service.start():
                mod.server_logger.info("PriceAlertService started successfully")
            else:
                mod.server_logger.warning("PriceAlertService was already running")
            set_service("price_alert_service", mod.price_alert_service)
            mod.server_logger.info(f"PriceAlertService config: interval={alert_interval}s min_change_pct={min_change} channel_id={chan_id}")
    except Exception as e:
        mod.server_logger.error(f"Failed to start PriceAlertService: {e}")

    # All Subnets Alert Service (optional)
    try:
        if os.getenv("ENABLE_ALL_SUBNET_ALERT_SERVICE", "1") in ("1","true","True"):
            from services.alerts.all_subnets_alert_service import AllSubnetsAlertService
            interval = int((os.getenv("ALL_SUBNET_ALERT_INTERVAL_SECONDS") or "3600").split()[0])
            topn = int((os.getenv("ALL_SUBNET_ALERT_TOP_N") or "10").split()[0])
            chan_id2 = os.getenv("DISCORD_ALERTS_CHANNEL_ID") or os.getenv("DISCORD_CHANNEL_ID")
            mod.all_subnet_alert_service = AllSubnetsAlertService(
                interval_seconds=interval,
                top_n=topn,
                alert_channel_id=chan_id2,
                discord_service=getattr(mod, 'discord_service', None),
            )
            if mod.all_subnet_alert_service.start():
                mod.server_logger.info("AllSubnetsAlertService started successfully")
            else:
                mod.server_logger.warning("AllSubnetsAlertService was already running")
            set_service("all_subnet_alert_service", mod.all_subnet_alert_service)
            mod.server_logger.info(f"AllSubnetsAlertService config: interval={interval}s top_n={topn} channel_id={chan_id2}")
    except Exception as e:
        mod.server_logger.error(f"Failed to start AllSubnetsAlertService: {e}")

    # Portfolio Risk Alert Service (optional)
    try:
        if os.getenv("ENABLE_PORTFOLIO_RISK_ALERT_SERVICE", "0") in ("1","true","True"):
            from services.alerts.portfolio_risk_alert_service import PortfolioRiskAlertService
            interval = int((os.getenv("PORTFOLIO_RISK_ALERT_INTERVAL_SECONDS") or "3600").split()[0])
            exposure_cap = float((os.getenv("PORTFOLIO_RISK_EXPOSURE_CAP_PCT") or "50").split()[0])
            var_cap = float((os.getenv("PORTFOLIO_RISK_VAR_CAP") or "0.15").split()[0])
            max_weight_cap = float((os.getenv("PORTFOLIO_RISK_MAX_WEIGHT_CAP") or "0.35").split()[0])
            mod.portfolio_risk_service = PortfolioRiskAlertService(
                interval_seconds=interval,
                exposure_cap_pct=exposure_cap,
                var_cap=var_cap,
                max_weight_cap=max_weight_cap,
                alerts_router=getattr(mod, 'alerts_router_service', None),
                discord_service=getattr(mod, 'discord_service', None),
            )
            if mod.portfolio_risk_service.start():
                mod.server_logger.info("PortfolioRiskAlertService started successfully")
            else:
                mod.server_logger.warning("PortfolioRiskAlertService was already running")
            set_service("portfolio_risk_service", mod.portfolio_risk_service)
            mod.server_logger.info(f"PortfolioRiskAlertService config: interval={interval}s exposure_cap={exposure_cap}% var_cap={var_cap} max_weight_cap={max_weight_cap}")
    except Exception as e:
        mod.server_logger.error(f"Failed to start PortfolioRiskAlertService: {e}")

    # Rebalance Alert Service (optional)
    try:
        if os.getenv("ENABLE_REBALANCE_ALERT_SERVICE", "0") in ("1","true","True"):
            from services.alerts.rebalance_alert_service import RebalanceAlertService
            interval = int((os.getenv("REBALANCE_ALERT_INTERVAL_SECONDS") or "1800").split()[0])
            chan_id = os.getenv("DISCORD_ALERTS_CHANNEL_ID") or os.getenv("DISCORD_CHANNEL_ID")
            mod.rebalance_alert_service = RebalanceAlertService(
                interval_seconds=interval,
                alert_channel_id=chan_id,
                discord_service=getattr(mod, 'discord_service', None),
                orchestrator={"execute_agent_command": getattr(mod, 'execute_agent_command', None)} if getattr(mod, 'orchestrator_ready', False) else None,
            )
            if mod.rebalance_alert_service.start():
                mod.server_logger.info("RebalanceAlertService started successfully")
            set_service("rebalance_alert_service", mod.rebalance_alert_service)
    except Exception as e:
        mod.server_logger.error(f"Failed to start RebalanceAlertService: {e}")

    # Rebalance Execution Service (optional)
    try:
        if os.getenv("ENABLE_REBALANCE_EXECUTION_SERVICE", "0") in ("1","true","True"):
            from services.execution.rebalance_execution_service import RebalanceExecutionService
            interval_exec = int((os.getenv("REBALANCE_EXECUTION_INTERVAL_SECONDS") or "1800").split()[0])
            mod.rebalance_exec_service = RebalanceExecutionService(interval_seconds=interval_exec)
            if mod.rebalance_exec_service.start():
                mod.server_logger.info("RebalanceExecutionService started successfully")
            else:
                mod.server_logger.warning("RebalanceExecutionService was already running")
            set_service("rebalance_exec_service", mod.rebalance_exec_service)
    except Exception as e:
        mod.server_logger.error(f"Failed to start RebalanceExecutionService: {e}")

    # Automated Trading Service (optional)
    try:
        if os.getenv("ENABLE_AUTOMATED_TRADER_SERVICE", "0") in ("1", "true", "True"):
            from services.execution.automated_trading_service import AutomatedTradingService
            # Instance picks up configuration from env (AUTO_TRADER_*), defaults sane
            mod.auto_trader_service = AutomatedTradingService()
            out = mod.auto_trader_service.start()
            if out.get("success"):
                mod.server_logger.info(
                    "AutomatedTradingService started | interval=%ss strategies=%s dry_run=%s",
                    getattr(mod.auto_trader_service, 'interval_seconds', None),
                    ",".join(getattr(mod.auto_trader_service, 'strategies', []) or []),
                    getattr(mod.auto_trader_service, 'dry_run', None),
                )
            else:
                mod.server_logger.warning(f"AutomatedTradingService did not start: {out}")
            set_service("automated_trading_service", mod.auto_trader_service)
    except Exception as e:
        mod.server_logger.error(f"Failed to start AutomatedTradingService: {e}")

    # Return snapshot
    keys = [
        "discord_service","ohlc_service","minute_spike_service","alerts_router_service","anomaly_service",
        "price_alert_service","all_subnet_alert_service","portfolio_risk_service","rebalance_alert_service","rebalance_exec_service",
        "subnet_docs_service","price_snapshot_service"
    ]
    # Optional: auto-start auto-trader instances flagged with auto_start
    try:
        if os.getenv("ENABLE_AUTO_TRADER_AUTO_START", "0") in ("1","true","True"):
            from services.execution.automated_trader_manager import get_auto_trader_manager
            mgr = get_auto_trader_manager()
            out = mgr.auto_start_instances()
            mod.server_logger.info(f"AutoTraderManager auto-started: {out}")
    except Exception as e:
        mod.server_logger.error(f"AutoTraderManager auto-start failed: {e}")

    return {k: getattr(mod, k, None) for k in keys}
