import orchestratorApi from '../services/orchestratorApi';

const cache = new Map(); // netuid -> { snippet, title, ts }

export async function fetchSubnetDocSnippet(netuid) {
  try {
    const res = await orchestratorApi.getSubnetDoc(netuid);
    if (res && res.success && res.rows && res.rows.length > 0) {
      const row = res.rows[0];
      const item = {
        snippet: row.snippet || '',
        title: row.title || `Subnet ${netuid}`,
        url: row.source_url || '',
        ts: row.last_fetched || new Date().toISOString(),
      };
      cache.set(String(netuid), item);
      return item;
    }
  } catch (_) {}
  return null;
}

export function getCachedSubnetDoc(netuid) {
  return cache.get(String(netuid)) || null;
}
