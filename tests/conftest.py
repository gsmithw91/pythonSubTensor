import os, sys
from pathlib import Path

# Ensure project root on sys.path
root = Path(__file__).resolve().parent.parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

# Prefer local 'services' package over any third-party package named 'services'
# by evicting any preloaded module so imports resolve against sys.path[0] (project root)
if 'services' in sys.modules:
    del sys.modules['services']

# Ensure deterministic, safe behavior during tests
os.environ.setdefault("APP_ENV", "testing")

# Force mock execution for btcli operations to avoid external calls
os.environ.setdefault("MOCK_STAKE_EXEC", "1")
# Enable CSV-baseline behavior for live returns in tests
os.environ.setdefault("RETURNS_USE_CSV_BASELINE_FOR_LIVE", "1")

# Prevent cross-test pollution from direct module attribute overrides
import importlib
import pytest

@pytest.fixture(autouse=True)
def _reload_btcli_between_tests():
    try:
        import tools.tools_btcli as _bt
        importlib.reload(_bt)
    except Exception:
        pass
    yield
