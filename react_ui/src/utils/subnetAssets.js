// Utility for subnet asset registration and lookup across the app

// Default mapping; you can extend this at runtime via setSubnetAsset()
const SUBNET_ASSET_MAP = {
  // Default coin for Subnet 18
  18: '/assets/subnets/18.png',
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

export function getSubnetDisplayName(netuid) {
  return `Subnet ${netuid}`;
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
  // Deduplicate while preserving order
  return [...new Set(candidates)];
}
