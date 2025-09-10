import os, sys
from pathlib import Path

# Ensure project root on sys.path
root = Path(__file__).resolve().parent.parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

# Ensure deterministic, safe behavior during tests
os.environ.setdefault("APP_ENV", "testing")

# Force mock execution for btcli operations to avoid external calls
os.environ.setdefault("MOCK_STAKE_EXEC", "1")
# Enable CSV-baseline behavior for live returns in tests
os.environ.setdefault("RETURNS_USE_CSV_BASELINE_FOR_LIVE", "1")
