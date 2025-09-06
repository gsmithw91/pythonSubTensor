// Utility to normalize standardized frontend payloads across responses

export function extractFrontendPayload(response) {
  if (!response || typeof response !== 'object') return null;
  if (response.frontend) return response.frontend;
  if (response.data && response.data.frontend) return response.data.frontend;
  return null;
}

export function routeFromOutputType(outputType) {
  if (!outputType) return null;
  if (outputType === 'portfolio_status') return 'dashboard';
  if (outputType === 'data_folder_contents') return 'data';
  if (outputType.startsWith('db_') || outputType.startsWith('analysis_')) return 'chat';
  if (outputType.startsWith('strategy_') || outputType.startsWith('decision_') || outputType.startsWith('rebalancing_')) return 'chat';
  return null;
}

export function summarizePayloadMessage(frontend) {
  if (!frontend) return '';
  try {
    const { output_type, data } = frontend;
    switch (output_type) {
      case 'portfolio_status':
        return `Portfolio: ${data?.portfolio_summary?.total_value ?? ''} TAO, positions: ${data?.position_count ?? data?.positions?.length ?? 0}`;
      case 'data_folder_contents':
        return `Data files: ${data?.total_files ?? 0}`;
      case 'strategy_summary':
        return `Strategy ${data?.strategy_type} (${data?.risk_tolerance}), recs: ${data?.recommendations?.length ?? 0}`;
      case 'strategy_comparison':
        return `Strategies compared: ${data?.strategies_compared ?? Object.keys(data?.metrics ?? {}).length}`;
      case 'decision_plan':
        return `Decision: ${data?.actions?.length ?? 0} actions, total stake: ${data?.summary?.total_tao_to_stake ?? 0}`;
      default:
        return output_type;
    }
  } catch (e) {
    return frontend.output_type || 'payload';
  }
}

