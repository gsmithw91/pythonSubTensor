
import React, { useState, useEffect } from 'react';
import { getStakingInfo, stake, unstake } from '../../services/orchestratorApi';

const StakingDashboard = () => {
  const [stakingInfo, setStakingInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [stakeAmount, setStakeAmount] = useState('');
  const [unstakeAmount, setUnstakeAmount] = useState('');
  const [selectedHotkey, setSelectedHotkey] = useState('');

  useEffect(() => {
    fetchStakingInfo();
  }, []);

  const fetchStakingInfo = async () => {
    try {
      setLoading(true);
      const data = await getStakingInfo();
      setStakingInfo(data);
      if (data && data.hotkeys && data.hotkeys.length > 0) {
        setSelectedHotkey(data.hotkeys[0].hotkey);
      }
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch staking info');
    } finally {
      setLoading(false);
    }
  };

  const handleStake = async () => {
    try {
      await stake(selectedHotkey, parseFloat(stakeAmount));
      setStakeAmount('');
      fetchStakingInfo();
    } catch (err) {
      setError(err.message || 'Failed to stake');
    }
  };

  const handleUnstake = async () => {
    try {
      await unstake(selectedHotkey, parseFloat(unstakeAmount));
      setUnstakeAmount('');
      fetchStakingInfo();
    } catch (err) {
      setError(err.message || 'Failed to unstake');
    }
  };

  if (loading) return <div>Loading staking info...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;
  if (!stakingInfo) return <div>No staking data available.</div>;

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Staking Dashboard</h2>
      <div className="bg-white p-4 rounded-lg shadow-md">
        <div className="mb-4">
          <label htmlFor="hotkey-select" className="block font-semibold">Select Hotkey:</label>
          <select id="hotkey-select" value={selectedHotkey} onChange={(e) => setSelectedHotkey(e.target.value)} className="border p-2 rounded w-full">
            {stakingInfo.hotkeys.map((h) => <option key={h.hotkey} value={h.hotkey}>{h.name}</option>)}
          </select>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <h4 className="font-semibold">Stake</h4>
            <input type="number" value={stakeAmount} onChange={(e) => setStakeAmount(e.target.value)} placeholder="Amount" className="border p-2 rounded w-full mb-2" />
            <button onClick={handleStake} className="bg-green-500 text-white px-3 py-1 rounded hover:bg-green-600">Stake</button>
          </div>
          <div>
            <h4 className="font-semibold">Unstake</h4>
            <input type="number" value={unstakeAmount} onChange={(e) => setUnstakeAmount(e.target.value)} placeholder="Amount" className="border p-2 rounded w-full mb-2" />
            <button onClick={handleUnstake} className="bg-red-500 text-white px-3 py-1 rounded hover:bg-red-600">Unstake</button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default StakingDashboard;
