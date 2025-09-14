"""
Test/runtime import stability tweaks.

Ensures the repository root is at the front of sys.path so that local
packages (e.g., `services`, `server`, `tools`) take precedence over any
similarly named third-party packages installed in the environment.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = str(Path(__file__).resolve().parent)

try:
    if not sys.path or sys.path[0] != ROOT:
        # Keep project root first to avoid shadowing by external packages
        if ROOT in sys.path:
            sys.path.remove(ROOT)
        sys.path.insert(0, ROOT)
except Exception:
    # Best-effort; failures here should not break the interpreter
    pass

# Force critical local service modules to win over similarly named packages
try:
    # Map of canonical module names we want to ensure resolve to this repo
    preferred = [
        "services.core.generic_db_service",
        "services.alerts.price_alert_service",
        "services.alerts.rebalance_alert_service",
        "services.alerts.alerts_router_service",
    ]
    for name in preferred:
        try:
            # Remove any preloaded variant
            if name in sys.modules:
                del sys.modules[name]
            # Import our local module and pin it in sys.modules
            __import__(name)
        except Exception:
            # Non-fatal: continue
            continue
except Exception:
    pass
