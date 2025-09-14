from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from flask import Blueprint, current_app, jsonify, send_from_directory, request

from config.logging_config import get_logger


bp_static = Blueprint("static_assets", __name__)
logger = get_logger("routes.static", extra={"service": "routes.static"})


def _project_root() -> Path:
    # server/routes -> server -> repo root
    return Path(__file__).resolve().parents[2]


@bp_static.route("/")
def serve_react_app():
    """Serve the React application index from the configured static folder."""
    return send_from_directory(current_app.static_folder, "index.html")


@bp_static.route("/assets/<path:filename>")
def serve_project_assets(filename: str):
    """Serve project assets exclusively from repo-root/assets.

    React components should reference paths like `/assets/subnets/18.png`.
    """
    try:
        safe = str(Path(filename).as_posix()).lstrip("/")
        base = _project_root() / "assets"
        full_path = base / safe
        # Ensure the resolved path is within the base dir
        if full_path.exists() and base in full_path.resolve().parents:
            rel = str(full_path.relative_to(base))
            return send_from_directory(str(base), rel)
    except Exception:
        pass
    return jsonify({"success": False, "error": "asset_not_found", "path": f"/assets/{filename}"}), 404


@bp_static.route("/api/assets/subnets/check")
def api_assets_subnets_check():
    """Check presence of subnet image assets. Query: netuids=83,62,18

    Returns mapping of netuid -> { exists, primary_path, suggested_paths }
    """
    try:
        raw = request.args.get("netuids") or ""
        netuids = []
        for tok in raw.split(","):
            tok = tok.strip()
            if not tok:
                continue
            try:
                netuids.append(int(tok))
            except Exception:
                pass
        assets_dir = _project_root() / "assets" / "subnets"
        result: Dict[str, Dict[str, Any]] = {}
        for n in netuids:
            fname = f"{n}.png"
            exists = (assets_dir / fname).exists()
            result[str(n)] = {
                "exists": exists,
                "primary_path": f"/assets/subnets/{n}.png",
                "suggested_paths": [
                    f"/assets/subnets/{n}.png",
                    "/assets/subnets/coin.png",
                    "/assets/coin.png",
                    "/assets/subnets/default.png",
                ],
            }
        return jsonify({"success": True, "assets": result})
    except Exception as e:  # noqa: BLE001
        logger.error(f"assets check failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

