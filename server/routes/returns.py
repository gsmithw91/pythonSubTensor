from __future__ import annotations

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger


bp_returns = Blueprint("returns", __name__, url_prefix="/api")
logger = get_logger("routes.returns", extra={"service": "routes.returns"})


@bp_returns.get("/returns/summary")
def returns_summary():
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

        netuids_param = request.args.get('netuids') or ''
        netuids = []
        if netuids_param:
            try:
                netuids = [int(x) for x in netuids_param.replace(' ', '').split(',') if x]
            except Exception:
                netuids = []

        if scope == 'staked' and not netuids:
            try:
                from tools.tools_stake_enhanced import get_portfolio_status as _get_portfolio
                port = _get_portfolio.invoke({}) if hasattr(_get_portfolio, 'invoke') else _get_portfolio()
                positions = (port.get('data', {}).get('portfolio', {}).get('positions', []) if isinstance(port, dict) else [])
                netuids = sorted({int(p.get('netuid')) for p in positions if p.get('netuid') is not None})
            except Exception as e:
                logger.warning(f"Could not derive staked netuids: {e}")
                netuids = []

        payload = {'timeframe': timeframe, 'res_hint': res_hint, 'top_n': top_n, 'mode': mode}
        if netuids:
            payload['netuids'] = netuids
        if include_series:
            payload['include_series'] = True
            payload['series_points'] = series_points

        from tools.tools_returns_quick import quick_returns_summary
        result = quick_returns_summary.invoke(payload) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(**payload)

        return jsonify({
            'success': bool(result.get('success', True)),
            'params': {
                'scope': scope,
                'timeframe': timeframe,
                'res_hint': res_hint,
                'top_n': top_n,
                'mode': mode,
                'netuids': netuids,
                'include_series': include_series,
                'series_points': series_points,
            },
            'result': result,
        })
    except Exception as e:  # noqa: BLE001
        logger.error(f"returns summary failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

