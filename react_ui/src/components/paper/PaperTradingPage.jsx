import React, { useEffect, useMemo, useState } from 'react';
import paperApi from '../../services/paperApi';

const Section = ({ title, children }) => (
  <div className="bg-white shadow-sm rounded-lg border p-4">
    <div className="flex items-center justify-between mb-3">
      <h2 className="text-lg font-semibold text-gray-800">{title}</h2>
    </div>
    {children}
  </div>
);

const Input = (props) => (
  <input {...props} className={`border rounded px-3 py-2 text-sm w-full ${props.className||''}`} />
);

const Select = (props) => (
  <select {...props} className={`border rounded px-3 py-2 text-sm w-full ${props.className||''}`} />
);

const numberOrEmpty = (v) => (v === '' || isNaN(Number(v)) ? '' : Number(v));

export default function PaperTradingPage() {
  // Global state
  const [userId, setUserId] = useState('');
  const [wallet, setWallet] = useState(null);
  const [walletIdInput, setWalletIdInput] = useState('');
  const walletId = useMemo(() => Number(wallet?.wallet?.id || wallet?.wallet_id || walletIdInput) || 0, [wallet, walletIdInput]);

  // Create wallet
  const [wName, setWName] = useState('');
  const [wUsd, setWUsd] = useState('');
  const [wTao, setWTao] = useState('');

  // Funding
  const [fUsd, setFUsd] = useState('');
  const [fTao, setFTao] = useState('');
  const [fNote, setFNote] = useState('');

  // Trading
  const [assetType, setAssetType] = useState('TAO');
  const [side, setSide] = useState('buy');
  const [assetId, setAssetId] = useState('');
  const [qty, setQty] = useState('');
  const [usdAmount, setUsdAmount] = useState('');
  const [taoAmount, setTaoAmount] = useState('');
  const [lastTrade, setLastTrade] = useState(null);

  // Simulation
  const [simNetuids, setSimNetuids] = useState('');
  const [simWeights, setSimWeights] = useState('');
  const [simStart, setSimStart] = useState('');
  const [simEnd, setSimEnd] = useState('');
  const [simFee, setSimFee] = useState('');
  const [simSlip, setSimSlip] = useState('');
  const [simResult, setSimResult] = useState(null);

  // Leaderboard
  const [leaderboard, setLeaderboard] = useState([]);

  const fetchWalletByUser = async () => {
    if (!userId) return;
    const res = await paperApi.getWalletByUser(userId);
    setWallet(res);
  };

  const fetchWallet = async (wid) => {
    if (!wid) return;
    const res = await paperApi.getWallet(wid);
    setWallet(res);
  };

  const refreshLeaderboard = async () => {
    try {
      const res = await paperApi.leaderboard();
      if (res?.success) setLeaderboard(res.leaderboard || []);
    } catch {}
  };

  useEffect(() => {
    refreshLeaderboard();
  }, []);

  const handleCreateWallet = async () => {
    if (!userId) return alert('Enter user ID');
    const res = await paperApi.createWallet({ user_id: userId, name: wName || undefined, initial_usd: Number(wUsd||0), initial_tao: Number(wTao||0) });
    if (res.success) {
      await fetchWallet(res.wallet_id);
      refreshLeaderboard();
    } else alert(res.error || 'Create failed');
  };

  const handleFund = async () => {
    if (!walletId) return alert('Enter wallet ID or load by user');
    const res = await paperApi.fundWallet({ wallet_id: walletId, usd_amount: Number(fUsd||0), tao_amount: Number(fTao||0), note: fNote });
    if (res.success) {
      setWallet(res);
      refreshLeaderboard();
    } else alert(res.error || 'Funding failed');
  };

  const handleTrade = async () => {
    if (!walletId) return alert('Enter wallet ID or load by user');
    const payload = {
      wallet_id: walletId,
      asset_type: assetType,
      side,
    };
    if (assetType === 'SUBNET') payload.asset_id = Number(assetId||0);
    if (qty !== '') payload.qty = Number(qty);
    if (usdAmount !== '') payload.usd_amount = Number(usdAmount);
    if (taoAmount !== '') payload.tao_amount = Number(taoAmount);
    const res = await paperApi.trade(payload);
    if (res.success) {
      setLastTrade(res);
      setWallet(res.portfolio);
      refreshLeaderboard();
    } else alert(res.error || 'Trade failed');
  };

  const handleSimulate = async () => {
    if (!walletId) return alert('Enter wallet ID or load by user');
    const payload = {
      wallet_id: walletId,
      netuids: (simNetuids||'').split(',').map(s => Number(s.trim())).filter(n => !isNaN(n) && n>0),
      start_unix: Number(simStart||0),
      end_unix: Number(simEnd||0),
    };
    const weights = (simWeights||'').split(',').map(s => Number(s.trim())).filter(v => !isNaN(v));
    if (weights.length) payload.weights = weights;
    if (simFee.trim()) payload.fee_pct = simFee.includes(',') ? simFee.split(',').map(s=>Number(s.trim())) : Number(simFee);
    if (simSlip.trim()) payload.slippage_pct = simSlip.includes(',') ? simSlip.split(',').map(s=>Number(s.trim())) : Number(simSlip);
    const res = await paperApi.simulate(payload);
    if (res.success) setSimResult(res); else alert(res.error || 'Simulation failed');
  };

  return (
    <div className="p-4 space-y-4">
      {/* Wallet Section */}
      <Section title="Paper Wallet">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="text-xs text-gray-600">User ID</label>
            <Input value={userId} onChange={e=>setUserId(e.target.value)} placeholder="Discord user id or any id" />
            <div className="flex space-x-2 mt-2">
              <button className="px-3 py-2 rounded bg-indigo-600 text-white text-sm" onClick={fetchWalletByUser}>Load by User</button>
              <button className="px-3 py-2 rounded bg-gray-100 text-sm" onClick={()=>fetchWallet(Number(walletIdInput))}>Load by Wallet</button>
            </div>
          </div>
          <div>
            <label className="text-xs text-gray-600">Wallet ID</label>
            <Input value={walletIdInput} onChange={e=>setWalletIdInput(e.target.value)} placeholder="ID" />
          </div>
          <div className="space-y-2">
            <label className="text-xs text-gray-600">Create Wallet</label>
            <div className="grid grid-cols-3 gap-2">
              <Input value={wName} onChange={e=>setWName(e.target.value)} placeholder="Name" />
              <Input value={wUsd} onChange={e=>setWUsd(e.target.value)} placeholder="Initial USD" />
              <Input value={wTao} onChange={e=>setWTao(e.target.value)} placeholder="Initial TAO" />
            </div>
            <button className="px-3 py-2 rounded bg-green-600 text-white text-sm" onClick={handleCreateWallet}>Create</button>
          </div>
        </div>
        {wallet && wallet.wallet && (
          <div className="mt-4 grid grid-cols-1 md:grid-cols-4 gap-3 text-sm">
            <div className="p-3 rounded bg-gray-50 border">Wallet ID: <b>{wallet.wallet.id}</b></div>
            <div className="p-3 rounded bg-gray-50 border">USD: <b>{Number(wallet.wallet.usd_balance||0).toFixed(2)}</b></div>
            <div className="p-3 rounded bg-gray-50 border">TAO: <b>{Number(wallet.wallet.tao_balance||0).toFixed(6)}</b></div>
            <div className="p-3 rounded bg-gray-50 border">PnL USD: <b>{Number(wallet.pnl_usd||0).toFixed(2)}</b></div>
          </div>
        )}
      </Section>

      {/* Funding Section */}
      <Section title="Fund Wallet">
        <div className="grid grid-cols-1 md:grid-cols-5 gap-2">
          <Input value={fUsd} onChange={e=>setFUsd(e.target.value)} placeholder="USD amount" />
          <Input value={fTao} onChange={e=>setFTao(e.target.value)} placeholder="TAO amount" />
          <Input value={fNote} onChange={e=>setFNote(e.target.value)} placeholder="Note (optional)" />
          <div className="md:col-span-2">
            <button className="px-3 py-2 rounded bg-emerald-600 text-white text-sm" onClick={handleFund}>Add Funds</button>
          </div>
        </div>
      </Section>

      {/* Trade Section */}
      <Section title="Trade">
        <div className="grid grid-cols-1 md:grid-cols-7 gap-2">
          <Select value={assetType} onChange={e=>setAssetType(e.target.value)}>
            <option value="TAO">TAO</option>
            <option value="SUBNET">SUBNET</option>
          </Select>
          <Select value={side} onChange={e=>setSide(e.target.value)}>
            <option value="buy">buy</option>
            <option value="sell">sell</option>
          </Select>
          {assetType==='SUBNET' && (
            <Input value={assetId} onChange={e=>setAssetId(e.target.value)} placeholder="netuid" />
          )}
          <Input value={qty} onChange={e=>setQty(e.target.value)} placeholder="qty" />
          <Input value={usdAmount} onChange={e=>setUsdAmount(e.target.value)} placeholder="usd_amount (TAO only)" />
          <Input value={taoAmount} onChange={e=>setTaoAmount(e.target.value)} placeholder="tao_amount (SUBNET only)" />
          <div>
            <button className="px-3 py-2 rounded bg-blue-600 text-white text-sm" onClick={handleTrade}>Execute</button>
          </div>
        </div>
        {lastTrade && lastTrade.trade && (
          <div className="mt-3 text-sm bg-gray-50 p-3 rounded border">
            <div><b>Trade:</b> {lastTrade.trade.side} {lastTrade.trade.asset_type} {lastTrade.trade.asset_id?`#${lastTrade.trade.asset_id}`:''}</div>
            <div>Qty: {lastTrade.trade.qty} | Price (TAO): {lastTrade.trade.price_tao} | Price (USD): {Number(lastTrade.trade.price_usd||0).toFixed(4)}</div>
            <div>Notional USD: {Number(lastTrade.trade.notional_usd||0).toFixed(2)}</div>
          </div>
        )}
      </Section>

      {/* Portfolio Section */}
      <Section title="Portfolio">
        <div className="text-sm">
          {wallet && wallet.positions && wallet.positions.length > 0 ? (
            <table className="w-full text-sm border">
              <thead>
                <tr className="bg-gray-50">
                  <th className="p-2 border">Asset</th>
                  <th className="p-2 border">Qty</th>
                  <th className="p-2 border">Avg Cost (TAO)</th>
                  <th className="p-2 border">Price (TAO)</th>
                  <th className="p-2 border">Value (USD)</th>
                </tr>
              </thead>
              <tbody>
                {wallet.positions.map((p, idx) => (
                  <tr key={idx}>
                    <td className="p-2 border">{p.asset_type}{p.asset_type==='SUBNET' ? ` #${p.asset_id}`:''}</td>
                    <td className="p-2 border">{Number(p.qty||0).toFixed(4)}</td>
                    <td className="p-2 border">{Number(p.avg_cost_tao||0).toFixed(6)}</td>
                    <td className="p-2 border">{Number(p.price_tao||0).toFixed(6)}</td>
                    <td className="p-2 border">${Number(p.value_usd||0).toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <div className="text-gray-500">No positions</div>
          )}
          <div className="mt-2">Total USD: <b>${Number(wallet?.total_value_usd||0).toFixed(2)}</b> | PnL USD: <b>{Number(wallet?.pnl_usd||0).toFixed(2)}</b></div>
        </div>
      </Section>

      {/* Simulation Section */}
      <Section title="Simulation (Buy & Hold)">
        <div className="grid grid-cols-1 md:grid-cols-6 gap-2">
          <Input value={simNetuids} onChange={e=>setSimNetuids(e.target.value)} placeholder="netuids CSV (e.g. 83,94)" />
          <Input value={simWeights} onChange={e=>setSimWeights(e.target.value)} placeholder="weights CSV (optional)" />
          <Input value={simStart} onChange={e=>setSimStart(e.target.value)} placeholder="start_unix" />
          <Input value={simEnd} onChange={e=>setSimEnd(e.target.value)} placeholder="end_unix" />
          <Input value={simFee} onChange={e=>setSimFee(e.target.value)} placeholder="fee_pct (single or CSV)" />
          <Input value={simSlip} onChange={e=>setSimSlip(e.target.value)} placeholder="slippage_pct (single or CSV)" />
        </div>
        <div className="mt-2">
          <button className="px-3 py-2 rounded bg-purple-600 text-white text-sm" onClick={handleSimulate}>Run Simulation</button>
        </div>
        {simResult && (
          <div className="mt-3 text-sm bg-gray-50 p-3 rounded border space-y-1">
            <div>Start USD: ${Number(simResult.start_usd||0).toFixed(2)} → End USD: ${Number(simResult.end_usd||0).toFixed(2)}</div>
            <div>Fees (USD): ${Number(simResult.fees_usd_total||0).toFixed(2)} | Slippage (TAO): {Number(simResult.slippage_effect_tao||0).toFixed(6)}</div>
            <div>Netuids: {(simResult.rows||[]).map(r=>`#${r.netuid}`).join(', ') || '-'}</div>
          </div>
        )}
      </Section>

      {/* Leaderboard Section */}
      <Section title="Leaderboard">
        {leaderboard.length ? (
          <table className="w-full text-sm border">
            <thead>
              <tr className="bg-gray-50">
                <th className="p-2 border">#</th>
                <th className="p-2 border">Wallet</th>
                <th className="p-2 border">Total USD</th>
                <th className="p-2 border">PnL USD</th>
              </tr>
            </thead>
            <tbody>
              {leaderboard.map((r, i) => (
                <tr key={i}>
                  <td className="p-2 border">{i+1}</td>
                  <td className="p-2 border">{r.name || `Wallet ${r.wallet_id}`} (#{r.wallet_id})</td>
                  <td className="p-2 border">${Number(r.total_value_usd||0).toFixed(2)}</td>
                  <td className="p-2 border">${Number(r.pnl_usd||0).toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : <div className="text-gray-500">No wallets yet.</div>}
      </Section>
    </div>
  );
}

