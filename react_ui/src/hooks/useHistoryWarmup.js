/**
 * useHistoryWarmup Hook
 * Triggers backend history warmup and exposes a simple progress UI.
 */
import { useState, useRef, useCallback } from 'react';
import { warmupHistory, historyStatus } from '../services/orchestratorApi';

const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

export const useHistoryWarmup = () => {
  const [inProgress, setInProgress] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState(null);
  const [summary, setSummary] = useState(null);
  const [lastRun, setLastRun] = useState(null);
  const tickRef = useRef(null);

  const reset = useCallback(() => {
    setProgress(0);
    setError(null);
    setSummary(null);
    setLastRun(null);
  }, []);

  const startWarmup = useCallback(async (opts = {}) => {
    if (inProgress) return;
    reset();
    setInProgress(true);
    setProgress(5);
    const payload = {
      days_back: opts.daysBack ?? 30,
      include_account: opts.includeAccount ?? true,
      include_stake: opts.includeStake ?? true,
      wallet_name: opts.walletName || undefined,
      network: opts.network || 'finney',
    };

    // Pseudo-progress while waiting for backend (increments up to 90%)
    tickRef.current = setInterval(() => {
      setProgress((p) => (p < 90 ? clamp(p + 3, 0, 90) : p));
    }, 500);
    try {
      // Optional: quick ping of status gives immediate feedback
      try { await historyStatus(); setProgress((p) => clamp(Math.max(p, 10), 0, 90)); } catch {}

      const res = await warmupHistory(payload);
      setSummary(res);
      setProgress(100);
      setLastRun(new Date().toISOString());
      setInProgress(false);
    } catch (e) {
      setError(e?.message || 'Warmup failed');
      setInProgress(false);
      setProgress((p) => clamp(Math.max(p, 30), 0, 95));
    } finally {
      if (tickRef.current) {
        clearInterval(tickRef.current);
        tickRef.current = null;
      }
    }
  }, [inProgress, reset]);

  return {
    inProgress,
    progress,
    error,
    summary,
    lastRun,
    startWarmup,
    reset,
  };
};

export default useHistoryWarmup;

