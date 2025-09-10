// Utility for subnet asset registration and lookup across the app
import { getBackendBase, buildBackendUrl } from './backendBase';

// Default mapping; you can extend this at runtime via setSubnetAsset()
const SUBNET_ASSET_MAP = {
  18: '/assets/subnets/18.png',
  36: '/assets/subnets/36.png',
  62: '/assets/subnets/62.png',
  83: '/assets/subnets/83.png',
  93: '/assets/subnets/93.png',
};

export function getSubnetAsset(netuid) {
  if (typeof netuid === 'string') {
    try { netuid = parseInt(netuid, 10); } catch (_) {}
  }
  // Prefer explicit mapping; otherwise fall back to conventional path
  return SUBNET_ASSET_MAP[netuid] || `/assets/subnets/${netuid}.png`;
}

export function setSubnetAsset(netuid, url) {
  SUBNET_ASSET_MAP[netuid] = url;
}

// Subnet display names and metadata
const SUBNET_INFO = {
  18: { name: 'Cortex.t', description: 'Text Prompting' },
  36: { name: 'Subnet 36', description: 'Specialized Network' },
  62: { name: 'Subnet 62', description: 'Data Processing' },
  83: { name: 'Subnet 83', description: 'AI Inference' },
  93: { name: 'Subnet 93', description: 'Machine Learning' },
};

// Dynamic name map fetched from backend subnet registry
let DYNAMIC_SUBNET_NAME_MAP = null;

export async function refreshSubnetNameMap() {
  try {
    const url = buildBackendUrl('/api/subnets/name-map');
    const res = await fetch(url);
    if (!res.ok) return false;
    const data = await res.json();
    if (data && data.success && data.mapping) {
      DYNAMIC_SUBNET_NAME_MAP = data.mapping;
      return true;
    }
  } catch (_) {}
  return false;
}

export function getSubnetDisplayName(netuid) {
  if (typeof netuid === 'string') {
    try { netuid = parseInt(netuid, 10); } catch (_) {}
  }
  // Prefer dynamic name when available
  if (DYNAMIC_SUBNET_NAME_MAP && DYNAMIC_SUBNET_NAME_MAP[String(netuid)]) {
    return DYNAMIC_SUBNET_NAME_MAP[String(netuid)];
  }
  const info = SUBNET_INFO[netuid];
  return info ? info.name : `Subnet ${netuid}`;
}

export function getSubnetDescription(netuid) {
  if (typeof netuid === 'string') {
    try { netuid = parseInt(netuid, 10); } catch (_) {}
  }
  const info = SUBNET_INFO[netuid];
  return info ? info.description : 'Bittensor Subnet';
}

export function getSubnetInfo(netuid) {
  if (typeof netuid === 'string') {
    try { netuid = parseInt(netuid, 10); } catch (_) {}
  }
  return SUBNET_INFO[netuid] || { name: `Subnet ${netuid}`, description: 'Bittensor Subnet' };
}

// Provide a list of candidate URLs for graceful fallback
export function getSubnetAssetCandidates(netuid) {
  if (typeof netuid === 'string') {
    try { netuid = parseInt(netuid, 10); } catch (_) {}
  }
  const primary = SUBNET_ASSET_MAP[netuid];
  const candidates = [];
  if (primary) candidates.push(primary);
  // Try the plain '<id>.png'
  candidates.push(`/assets/subnets/${netuid}.png`);
  // Also try backend-hosted absolute URLs (works in dev+prod)
  try {
    const base = getBackendBase();
    candidates.push(`${base}/assets/subnets/${netuid}.png`);
    candidates.push(`${base}/assets/subnets/coin.png`);
    candidates.push(`${base}/assets/coin.png`);
    candidates.push(`${base}/assets/subnets/default.png`);
  } catch (e) {
    // ignore if not available
  }
  // Also try a common shared coin asset
  candidates.push('/assets/subnets/coin.png');
  candidates.push('/assets/coin.png');
  // Add default icon as a final fallback
  candidates.push('/assets/subnets/default.png');
  // Deduplicate while preserving order
  return [...new Set(candidates)];
}
