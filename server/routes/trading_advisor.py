from __future__ import annotations

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

bp_trading = Blueprint("trading_advisor", __name__)
logger = get_logger("server.trading_advisor", extra={"service": "server"})


# Import tools lazily within handlers to avoid startup hard deps if not installed

@bp_trading.route('/api/trading-advisor', methods=['POST'])
def api_trading_advisor():
    try:
        from tools.tools_trading_advisor import get_trading_advice
        data = request.get_json() or {}
        query = data.get('query', 'What should I trade today?')
        mode = data.get('mode', 'manual')
        result = get_trading_advice.invoke({'query': query, 'mode': mode})
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error in trading advisor API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_trading.route('/api/trading-advisor/quick-assessment', methods=['GET'])
def api_quick_market_assessment():
    try:
        from tools.tools_trading_advisor import get_quick_market_assessment
        result = get_quick_market_assessment.invoke({})
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error in quick assessment API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_trading.route('/api/trading-advisor/portfolio-analysis', methods=['GET'])
def api_portfolio_analysis():
    try:
        from tools.tools_trading_advisor import analyze_portfolio_recommendations
        result = analyze_portfolio_recommendations.invoke({})
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error in portfolio analysis API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_trading.route('/api/trading-advisor/subnet-opportunities', methods=['POST'])
def api_subnet_opportunities():
    try:
        from tools.tools_trading_advisor import assess_subnet_opportunities
        data = request.get_json() or {}
        subnet_ids = data.get('subnet_ids', '')
        result = assess_subnet_opportunities.invoke({'subnet_ids': subnet_ids})
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error in subnet opportunities API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_trading.route('/api/trading-advisor/risk-adjusted', methods=['POST'])
def api_risk_adjusted_advice():
    try:
        from tools.tools_trading_advisor import get_risk_adjusted_advice
        data = request.get_json() or {}
        risk_tolerance = data.get('risk_tolerance', 'medium')
        result = get_risk_adjusted_advice.invoke({'risk_tolerance': risk_tolerance})
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error in risk-adjusted advice API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_trading.route('/api/trading-advisor/automated-plan', methods=['POST'])
def api_automated_trading_plan():
    try:
        from tools.tools_trading_advisor import create_automated_trading_plan
        data = request.get_json() or {}
        investment_amount = float(data.get('investment_amount', 0.0))
        result = create_automated_trading_plan.invoke({'investment_amount': investment_amount})
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error in automated plan API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_trading.route('/api/trading-advisor/history', methods=['GET'])
def api_trading_advice_history():
    try:
        from tools.tools_trading_advisor import load_trading_advice_history
        limit = int(request.args.get('limit', 10))
        result = load_trading_advice_history.invoke({'limit': limit})
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error in advice history API: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_trading.route('/api/trading-advisor/save', methods=['POST'])
def api_save_trading_advice():
    try:
        from tools.tools_trading_advisor import save_trading_advice
        data = request.get_json() or {}
        advice_data = data.get('advice_data', {})
        filename = data.get('filename', '')
        result = save_trading_advice.invoke({'advice_data': advice_data, 'filename': filename})
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error saving advice: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
