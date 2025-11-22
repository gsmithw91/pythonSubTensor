import React, { useEffect, useState } from 'react';
import realTimeApi from '../../services/realTimeApi';

export default function PaperTradingLivePanel() {
  const [connected, setConnected] = useState(false);
  const [trades, setTrades] = useState([]);
  const [wallets, setWallets] = useState({});

  useEffect(() => {
    let unsubTrade = null;
    let unsubWallet = null;
    let isMounted = true;

    async function init() {
      try {
        if (!realTimeApi.isConnected) {
          await realTimeApi.connect();
        }
        if (!isMounted) return;
        setConnected(true);
        unsubTrade = realTimeApi.subscribeToPaperTrades((evt) => {
          setTrades((prev) => [{ ts: evt?.ts || Date.now(), ...evt }, ...prev].slice(0, 50));
        });
        unsubWallet = realTimeApi.subscribeToWalletUpdates((evt) => {
          const { wallet_id, usd_balance, tao_balance } = evt || {};
          setWallets((prev) => ({ ...prev, [wallet_id]: { usd_balance, tao_balance } }));
        });
      } catch (_e) {
        setConnected(false);
      }
    }
    init();
    return () => {
      isMounted = false;
      try { if (unsubTrade) unsubTrade(); } catch (_) {}
      try { if (unsubWallet) unsubWallet(); } catch (_) {}
    };
  }, []);

  return (
    <div style={{ border: '1px solid #e5e7eb', borderRadius: 8, padding: 12 }}>
      <h3 style={{ marginTop: 0 }}>Paper Trading Live</h3>
      <div style={{ fontSize: 12, color: '#6b7280', marginBottom: 8 }}>
        WebSocket: {connected ? 'connected' : 'disconnected'}
      </div>
      <div style={{ display: 'flex', gap: 16 }}>
        <div style={{ flex: 1 }}>
          <h4>Recent Trades</h4>
          <ul style={{ maxHeight: 240, overflowY: 'auto', paddingLeft: 16 }}>
            {trades.map((t, i) => (
              <li key={i}>
                <code>#{t?.trade?.id || i}</code> wallet {t?.wallet_id} • {t?.trade?.asset_type} {t?.trade?.side}
                {' '}qty={t?.trade?.qty} price_tao={t?.trade?.price_tao}
              </li>
            ))}
            {trades.length === 0 && <li>No trades yet</li>}
          </ul>
        </div>
        <div style={{ flex: 1 }}>
          <h4>Wallets</h4>
          <ul style={{ maxHeight: 240, overflowY: 'auto', paddingLeft: 16 }}>
            {Object.entries(wallets).map(([wid, w]) => (
              <li key={wid}>wallet {wid}: USD {w.usd_balance} • TAO {w.tao_balance}</li>
            ))}
            {Object.keys(wallets).length === 0 && <li>No wallet updates yet</li>}
          </ul>
        </div>
      </div>
    </div>
  );
}

