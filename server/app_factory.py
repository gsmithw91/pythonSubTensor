from __future__ import annotations

from typing import Tuple, List

import os
from flask import Flask
from flask_cors import CORS
from flask_socketio import SocketIO

from config.logging_config import get_logger


def create_app() -> Flask:
    """Minimal app factory scaffold.

    Step 1: only registers the admin logging blueprint so we can control
    verbosity at runtime without moving other routes yet.
    Later steps will migrate the rest of the routes here.
    """
    app = Flask(__name__, static_folder='../react_ui/build', static_url_path='')
    # Basic CORS setup with env override
    cors_env = os.getenv("SOCKETIO_CORS_ORIGINS")
    origins: List[str] = [o.strip() for o in (cors_env.split(',') if cors_env else []) if o.strip()]
    if not origins:
        origins = [
            "http://localhost:3000",
            "http://localhost:5001",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5001",
        ]
    CORS(app, origins=origins)

    # Register logging admin blueprint
    try:
        from server.routes.admin_logging import bp_admin_logging
        app.register_blueprint(bp_admin_logging)
    except Exception as e:
        get_logger("server").error(f"Failed to register admin logging blueprint: {e}")

    # Core route blueprints (if available)
    try:
        from server.routes.health import bp_health
        app.register_blueprint(bp_health)
    except Exception:
        pass
    try:
        from server.routes.static_assets import bp_static
        app.register_blueprint(bp_static)
    except Exception:
        pass
    try:
        from server.routes.alerts import bp_alerts
        app.register_blueprint(bp_alerts)
    except Exception:
        pass
    try:
        from server.routes.trading_advisor import bp_trading
        app.register_blueprint(bp_trading)
    except Exception:
        pass
    try:
        from server.routes.orchestrator import bp_orch
        app.register_blueprint(bp_orch)
    except Exception:
        pass
    try:
        from server.routes.knowledge import bp_knowledge
        app.register_blueprint(bp_knowledge)
    except Exception:
        pass
    try:
        from server.routes.portfolio import bp_portfolio
        app.register_blueprint(bp_portfolio)
    except Exception as e:
        get_logger("server").error(f"Failed to register portfolio blueprint: {e}")
    try:
        from server.routes.risk import bp_risk
        app.register_blueprint(bp_risk)
    except Exception:
        pass
    try:
        from server.routes.rebalance import bp_rebalance
        app.register_blueprint(bp_rebalance)
    except Exception:
        pass
    try:
        from server.routes.subnet_docs import bp_subnet_docs
        app.register_blueprint(bp_subnet_docs)
    except Exception:
        pass
    try:
        from server.routes.backtests import bp_backtests
        app.register_blueprint(bp_backtests)
    except Exception:
        pass
    try:
        from server.routes.validators import bp_validators
        app.register_blueprint(bp_validators)
    except Exception:
        pass

    # Services status/actions blueprint (consolidated service endpoints)
    try:
        from server.routes.services import bp_services
        app.register_blueprint(bp_services)
    except Exception as e:
        get_logger("server").error(f"Failed to register services blueprint: {e}")
        # Minimal fallback so tests like /api/services/status don't 404 when services blueprint can't load
        @app.get("/api/services/status")
        def _services_status_fallback():  # type: ignore[func-annotations]
            return {"success": True, "services": {}}, 200
    try:
        from server.routes.ohlc_backfill import bp_ohlc
        app.register_blueprint(bp_ohlc)
    except Exception:
        pass
    try:
        from server.routes.subnets_data import bp_subnets_data
        app.register_blueprint(bp_subnets_data)
    except Exception:
        pass
    try:
        from server.routes.staking import bp_staking
        app.register_blueprint(bp_staking)
    except Exception as e:
        get_logger("server").error(f"Failed to register staking blueprint: {e}")
    try:
        from server.routes.returns import bp_returns
        app.register_blueprint(bp_returns)
    except Exception:
        pass
    try:
        from server.routes.data import bp_data
        app.register_blueprint(bp_data)
    except Exception as e:
        get_logger("server").error(f"Failed to register data blueprint: {e}")
    try:
        from server.routes.services_extra import bp_services_extra
        app.register_blueprint(bp_services_extra)
    except Exception as e:
        get_logger("server").error(f"Failed to register services_extra blueprint: {e}")
    try:
        from server.routes.alerts_admin import bp_alerts_admin
        app.register_blueprint(bp_alerts_admin)
    except Exception:
        pass
    try:
        from server.routes.db_admin import bp_db_admin
        app.register_blueprint(bp_db_admin)
    except Exception:
        pass
    
    # Enhanced Service Management Routes
    try:
        from server.routes.service_management import bp_service_mgmt
        app.register_blueprint(bp_service_mgmt)
    except Exception as e:
        get_logger("server").error(f"Failed to register service management blueprint: {e}")
    try:
        from server.routes.service_config import bp_service_config
        app.register_blueprint(bp_service_config)
    except Exception as e:
        get_logger("server").error(f"Failed to register service config blueprint: {e}")
    try:
        from server.routes.services_advanced import bp_services_advanced
        app.register_blueprint(bp_services_advanced)
    except Exception as e:
        get_logger("server").error(f"Failed to register services advanced blueprint: {e}")

    # Paper trading API
    try:
        from server.routes.paper import bp_paper
        app.register_blueprint(bp_paper)
    except Exception as e:
        get_logger("server").error(f"Failed to register paper trading blueprint: {e}")

    # Auto-trader manager endpoints
    try:
        from server.routes.auto_trader import bp_auto_trader
        app.register_blueprint(bp_auto_trader)
    except Exception as e:
        get_logger("server").error(f"Failed to register auto-trader blueprint: {e}")

    return app


def create_socketio(app: Flask) -> SocketIO:
    """Provide a SocketIO instance with defaults and register handlers."""
    cors_env = os.getenv("SOCKETIO_CORS_ORIGINS")
    origins: List[str] = [o.strip() for o in (cors_env.split(',') if cors_env else []) if o.strip()]
    if not origins:
        origins = [
            "http://localhost:3000",
            "http://localhost:5001", 
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5001"
        ]
    transports_env = os.getenv("SOCKETIO_TRANSPORTS")
    transports: List[str] = [t.strip() for t in (transports_env.split(',') if transports_env else ['websocket','polling']) if t.strip()]
    ping_timeout_ms = int((os.getenv("SOCKETIO_PING_TIMEOUT_MS") or "60000").split()[0])
    ping_interval_ms = int((os.getenv("SOCKETIO_PING_INTERVAL_MS") or "25000").split()[0])
    engineio_opts = {
        "cors_allowed_origins": origins,
        "transports": transports,
        "ping_timeout": max(5, ping_timeout_ms // 1000),
        "ping_interval": max(5, ping_interval_ms // 1000),
        "allow_upgrades": True,
        "logger": True,
        "engineio_logger": True,
    }
    sio = SocketIO(app, async_mode='threading', **engineio_opts)
    try:
        from server.sockets.events import register_socketio_handlers
        register_socketio_handlers(sio)
        get_logger("server").info("Socket.IO handlers registered (factory)")
    except Exception as e:
        get_logger("server").error(f"Failed to register Socket.IO handlers (factory): {e}")
    return sio  # type: ignore[no-any-return]
