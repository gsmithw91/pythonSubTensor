import React, { useEffect, useState, useCallback } from 'react';
import backendRoutesApi from '../../services/backendRoutesApi';
import { Wallet } from 'lucide-react';

export default function LivePortfolioValueCard({ walletName }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const fetchLive = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const name = walletName || localStorage.getItem('active_wallet_name') || null;
      const res = await backendRoutesApi.getPortfolioLiveStatus(name);
      if (res && res.success) {
        setData(res.data);
        // Helpful console log for debugging totals (TAO-based)
        const tao = res?.data?.total_value ?? 0;
        const free = res?.data?.available_balance ?? 0;
        console.log('[LivePortfolioValue] Updated', { total_tao: tao, free_tao: free, wallet_name: name });
      } else {
        setError(res?.error || 'Failed to load live status');
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [walletName]);

  useEffect(() => {
    void fetchLive();
    const id = setInterval(() => { void fetchLive(); }, 30000);
    return () => clearInterval(id);
  }, [fetchLive]);

  const totalTAO = Number(data?.total_value ?? 0);
  const freeTAO = Number(data?.available_balance ?? 0);

  return (
    <div className="bg-white rounded-lg shadow p-6">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium text-gray-600">Portfolio Total (Live)</p>
          <p className="text-2xl font-bold text-gray-900">{totalTAO.toFixed(6)} TAO</p>
        </div>
        <div className="p-3 rounded-full bg-emerald-100 text-emerald-600">
          <Wallet className="w-5 h-5" />
        </div>
      </div>
      <p className="text-xs text-gray-500 mt-2">Free: {freeTAO.toFixed(6)} TAO</p>
      {loading && <p className="text-xs text-gray-400 mt-1">Refreshing…</p>}
      {error && <p className="text-xs text-red-600 mt-1">{error}</p>}
    </div>
  );
}
