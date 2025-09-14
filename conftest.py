import os
import sys
from pathlib import Path

# Ensure project root is first on sys.path so local packages win
ROOT = Path(__file__).resolve().parent
root_str = str(ROOT)
if not sys.path or sys.path[0] != root_str:
    if root_str in sys.path:
        sys.path.remove(root_str)
    sys.path.insert(0, root_str)

# Demote optional embedded project 'bootstrap_core' to avoid shadowing local packages
BC_PATH = ROOT / "bootstrap_core"
if str(BC_PATH) in sys.path:
    sys.path.remove(str(BC_PATH))
    sys.path.append(str(BC_PATH))

# Evict potentially preloaded modules so imports resolve against project root
for mod in ("config", "server", "tools", "logs"):
    if mod in sys.modules:
        del sys.modules[mod]

# Standard test environment defaults
os.environ.setdefault("APP_ENV", "testing")
os.environ.setdefault("MOCK_STAKE_EXEC", "1")
os.environ.setdefault("RETURNS_USE_CSV_BASELINE_FOR_LIVE", "1")

