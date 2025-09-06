"""
Alert Bridge Tools

Helper tools for building Discord embed payloads from analysis sections and
bridging alert flows through the orchestrator.
"""

from __future__ import annotations

from typing import Dict, Any, List

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:
    def _lc_tool(f):
        return f


@_lc_tool
def alert_format_embed(title: str, sections: Dict[str, List[Dict[str, Any]]], timeframe: str = "1h", color: int = 0x22C55E) -> Dict[str, Any]:
    """Format a Discord embed dict from returns sections.

    Args:
      - title: embed title
      - sections: dict with keys like 'top_gainers', 'top_decliners', 'most_volatile'
      - timeframe: label to include in field titles
      - color: decimal RGB color value
    Returns: dict with keys {title, description, color, fields}
    """
    def fmt(rows, key):
        if not rows:
            return "(none)"
        out = []
        for r in rows:
            if key == "return_pct":
                out.append(f"{r.get('netuid')} — {r.get('return_pct',0):+.2f}%")
            else:
                out.append(f"{r.get('netuid')} — {r.get(key,0):.2f}%")
        return "\n".join(out)

    fields = []
    if sections.get("top_gainers"):
        fields.append({"name": f"Top Gainers ({timeframe})", "value": fmt(sections.get("top_gainers"), "return_pct"), "inline": True})
    if sections.get("top_decliners"):
        fields.append({"name": f"Top Decliners ({timeframe})", "value": fmt(sections.get("top_decliners"), "return_pct"), "inline": True})
    if sections.get("most_volatile"):
        fields.append({"name": f"Most Volatile ({timeframe})", "value": fmt(sections.get("most_volatile"), "stdev_pct"), "inline": True})

    return {
        "title": title,
        "description": "",
        "color": color,
        "fields": fields,
    }

