import React, { useState } from 'react';
import { getSubnetAsset, getSubnetDisplayName, getSubnetAssetCandidates } from '../utils/subnetAssets';

const SubnetIcon = ({ netuid, size = 32, className = '' }) => {
  const [candidateIndex, setCandidateIndex] = useState(0);
  const [failed, setFailed] = useState(false);
  const candidates = getSubnetAssetCandidates(netuid);
  const src = candidates[candidateIndex] || getSubnetAsset(netuid);
  const title = getSubnetDisplayName(netuid);

  if (failed || !src) {
    // Fallback pill with netuid
    return (
      <div
        title={title}
        className={`flex items-center justify-center rounded-full bg-gray-200 text-gray-800 font-semibold ${className}`}
        style={{ width: size, height: size, fontSize: Math.max(10, size * 0.4) }}
      >
        {String(netuid)}
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={title}
      title={title}
      className={`rounded-full object-cover ${className}`}
      style={{ width: size, height: size }}
      onError={() => {
        if (candidateIndex < candidates.length - 1) {
          setCandidateIndex(candidateIndex + 1);
        } else {
          setFailed(true);
        }
      }}
      loading="lazy"
    />
  );
};

export default SubnetIcon;
