from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict


@dataclass
class Health:
    status: str  # ok | degraded | error
    message: str = ""
    details: Dict[str, Any] | None = None

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # Avoid None in JSON responses
        if d.get("details") is None:
            d["details"] = {}
        return d


OK = Health(status="ok")
DEGRADED = lambda msg, details=None: Health(status="degraded", message=msg, details=details)
ERROR = lambda msg, details=None: Health(status="error", message=msg, details=details)
