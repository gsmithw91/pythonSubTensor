import React, { useEffect, useState } from 'react';
import { getSubnetAsset, getSubnetDisplayName, getSubnetAssetCandidates } from '../../utils/subnetAssets';
import { getCachedSubnetDoc, fetchSubnetDocSnippet } from '../../utils/subnetDocsCache';

const SubnetIcon = ({ netuid, size = 32, className = '', badgeOnFallback = true }) => {
  const [candidateIndex, setCandidateIndex] = useState(0);
  const [failed, setFailed] = useState(false);
  const [hover, setHover] = useState(false);
  const candidates = getSubnetAssetCandidates(netuid);
  const src = candidates[candidateIndex] || getSubnetAsset(netuid);
  const [docSnippet, setDocSnippet] = useState('');
  const [docTitle, setDocTitle] = useState('');
  const [docUrl, setDocUrl] = useState('');
  const baseTitle = getSubnetDisplayName(netuid);

  useEffect(() => {
    let mounted = true;
    const cached = getCachedSubnetDoc(netuid);
    if (cached) {
      if (mounted) {
        setDocSnippet(cached.snippet || '');
        setDocTitle(cached.title || '');
        setDocUrl(cached.url || '');
      }
    } else {
      // Best-effort fetch; ignore errors
      fetchSubnetDocSnippet(netuid).then((item) => {
        if (mounted && item) {
          setDocSnippet(item.snippet || '');
          setDocTitle(item.title || '');
          setDocUrl(item.url || '');
        }
      }).catch(()=>{});
    }
    return () => { mounted = false; };
  }, [netuid]);

  const title = `${docTitle || baseTitle}${docSnippet ? ' — ' + String(docSnippet).slice(0, 160) : ''}`;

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

  const img = (
    <img
      src={src}
      alt={title}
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

  const usingFallback = candidateIndex > 0;
  const withFallbackBadge = (child) => (
    <div className="relative inline-block" style={{ width: size, height: size }}>
      {child}
      <div
        className="absolute -top-0.5 -right-0.5 w-3 h-3 bg-yellow-400 rounded-full border-2 border-white"
        title="Using fallback asset"
      />
    </div>
  );

  // Hover card
  const card = (
    <div className="absolute z-20 mt-1 left-1/2 -translate-x-1/2 min-w-[200px] max-w-[320px] bg-white border border-gray-200 shadow-lg rounded p-2"
         style={{ top: size + 4 }}>
      <div className="text-xs text-gray-800 font-medium mb-1">{docTitle || baseTitle} <span className="text-gray-400">(#{netuid})</span></div>
      {docSnippet ? (
        <div className="text-xs text-gray-600">{String(docSnippet).slice(0, 160)}</div>
      ) : (
        <div className="text-xs text-gray-400">No docs yet. Use Subnet Docs → Discover.</div>
      )}
      {docUrl && (
        <div className="mt-2">
          <a href={docUrl} target="_blank" rel="noreferrer" className="text-xs text-blue-600 hover:underline">Open doc</a>
        </div>
      )}
    </div>
  );

  const core = (
    <div className="relative inline-block"
         style={{ width: size, height: size }}
         onMouseEnter={() => setHover(true)}
         onMouseLeave={() => setHover(false)}
    >
      {img}
      {hover && card}
    </div>
  );

  if (badgeOnFallback && usingFallback) return withFallbackBadge(core);
  return core;
};

export default SubnetIcon;
