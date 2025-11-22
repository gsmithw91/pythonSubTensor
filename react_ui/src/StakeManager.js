import React, { useState, useEffect } from 'react';
import './StakeManager.css';

const API_BASE_URL = 'http://localhost:5001/api';

function StakeManager() {
  const [activeTab, setActiveTab] = useState('stake');
  const [validators, setValidators] = useState({});
  const [walletInfo, setWalletInfo] = useState(null);
  const [balance, setBalance] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  
  // Form state
  const [formData, setFormData] = useState({
    netuid: '',
    target_tao: '',
    validator_hotkey: '',
    adaptive: true,
    tolerance: '0.10'
  });

  // Load configuration on mount
  useEffect(() => {
    loadValidators();
    loadBalance();
  }, []);

  const loadValidators = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/config/validators`);
      const data = await response.json();
      
      if (data.success) {
        setValidators(data.validators);
        setWalletInfo(data.wallet);
      }
    } catch (error) {
      console.error('Error loading validators:', error);
    }
  };

  const loadBalance = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/wallet/balance`);
      const data = await response.json();
      
      if (data.success) {
        setBalance(data.balance);
      }
    } catch (error) {
      console.error('Error loading balance:', error);
    }
  };

  const handleInputChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setResult(null);

    try {
      const endpoint = activeTab === 'stake' ? '/stake' : '/unstake';
      const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          netuid: parseInt(formData.netuid),
          target_tao: parseFloat(formData.target_tao),
          validator_hotkey: formData.validator_hotkey || null,
          adaptive: formData.adaptive,
          tolerance: formData.tolerance ? parseFloat(formData.tolerance) : null
        })
      });

      const data = await response.json();
      setResult(data);
      
      // Reload balance after operation
      if (data.success) {
        setTimeout(loadBalance, 2000);
      }
    } catch (error) {
      setResult({
        success: false,
        error: error.message
      });
    } finally {
      setLoading(false);
    }
  };

  const getValidatorForSubnet = (netuid) => {
    return validators[netuid] || null;
  };

  const handleNetuidChange = (e) => {
    const netuid = e.target.value;
    setFormData(prev => ({
      ...prev,
      netuid: netuid,
      validator_hotkey: validators[netuid]?.hotkey || ''
    }));
  };

  return (
    <div className="stake-manager">
      <div className="stake-manager-header">
        <h1>🎯 Dynamic Stake Manager</h1>
        {walletInfo && (
          <div className="wallet-info">
            <span className="wallet-name">💼 {walletInfo.name}</span>
            {balance !== null && (
              <span className="wallet-balance">💰 {balance.toFixed(6)} τ</span>
            )}
          </div>
        )}
      </div>

      <div className="tabs">
        <button
          className={`tab ${activeTab === 'stake' ? 'active' : ''}`}
          onClick={() => setActiveTab('stake')}
        >
          📈 Stake
        </button>
        <button
          className={`tab ${activeTab === 'unstake' ? 'active' : ''}`}
          onClick={() => setActiveTab('unstake')}
        >
          📉 Unstake
        </button>
      </div>

      <div className="stake-form-container">
        <form onSubmit={handleSubmit} className="stake-form">
          <div className="form-group">
            <label htmlFor="netuid">
              Subnet ID
              <span className="required">*</span>
            </label>
            <input
              type="number"
              id="netuid"
              name="netuid"
              value={formData.netuid}
              onChange={handleNetuidChange}
              placeholder="e.g., 119"
              required
            />
            {formData.netuid && validators[formData.netuid] && (
              <div className="validator-info">
                ✅ Configured: {validators[formData.netuid].name}
              </div>
            )}
          </div>

          <div className="form-group">
            <label htmlFor="target_tao">
              Amount (TAO)
              <span className="required">*</span>
            </label>
            <input
              type="number"
              id="target_tao"
              name="target_tao"
              value={formData.target_tao}
              onChange={handleInputChange}
              placeholder="e.g., 0.30"
              step="0.01"
              min="0.01"
              required
            />
          </div>

          <div className="form-group">
            <label htmlFor="validator_hotkey">
              Validator Hotkey
              <span className="optional">(optional - uses config if empty)</span>
            </label>
            <input
              type="text"
              id="validator_hotkey"
              name="validator_hotkey"
              value={formData.validator_hotkey}
              onChange={handleInputChange}
              placeholder="Leave empty to use configured validator or self-stake"
            />
          </div>

          <div className="form-group">
            <label htmlFor="tolerance">
              Tolerance
              <span className="optional">(optional - default: 0.10)</span>
            </label>
            <input
              type="number"
              id="tolerance"
              name="tolerance"
              value={formData.tolerance}
              onChange={handleInputChange}
              placeholder="0.10"
              step="0.01"
              min="0.01"
              max="0.50"
            />
            <div className="help-text">
              Rate tolerance for partial fills (e.g., 0.10 = 10%)
            </div>
          </div>

          <div className="form-group checkbox-group">
            <label>
              <input
                type="checkbox"
                name="adaptive"
                checked={formData.adaptive}
                onChange={handleInputChange}
              />
              <span>Enable Adaptive Tolerance</span>
            </label>
            <div className="help-text">
              Automatically adjusts tolerance for optimal fills
            </div>
          </div>

          <button
            type="submit"
            className={`submit-button ${activeTab}`}
            disabled={loading}
          >
            {loading ? (
              <>⏳ Processing...</>
            ) : activeTab === 'stake' ? (
              <>📈 Stake TAO</>
            ) : (
              <>📉 Unstake TAO</>
            )}
          </button>
        </form>

        {result && (
          <div className={`result ${result.success ? 'success' : 'error'}`}>
            <div className="result-header">
              {result.success ? '✅ Success' : '❌ Failed'}
            </div>
            
            {result.success ? (
              <div className="result-details">
                <div className="result-row">
                  <span className="label">Operation:</span>
                  <span className="value">{result.operation}</span>
                </div>
                <div className="result-row">
                  <span className="label">Subnet:</span>
                  <span className="value">{result.netuid}</span>
                </div>
                <div className="result-row">
                  <span className="label">Target:</span>
                  <span className="value">{result.target_amount.toFixed(6)} τ</span>
                </div>
                <div className="result-row">
                  <span className="label">Actual:</span>
                  <span className="value">{result.actual_amount.toFixed(6)} τ</span>
                </div>
                <div className="result-row">
                  <span className="label">Iterations:</span>
                  <span className="value">{result.iterations}</span>
                </div>
                <div className="result-row">
                  <span className="label">Final Tolerance:</span>
                  <span className="value">{(result.final_tolerance * 100).toFixed(1)}%</span>
                </div>
                <div className="result-row">
                  <span className="label">Execution Time:</span>
                  <span className="value">{result.execution_time.toFixed(2)}s</span>
                </div>
                {result.validator_hotkey && (
                  <div className="result-row">
                    <span className="label">Validator:</span>
                    <span className="value validator-key">
                      {result.validator_hotkey.substring(0, 15)}...
                    </span>
                  </div>
                )}
                {result.details?.fill_percentage && (
                  <div className="result-row">
                    <span className="label">Fill Rate:</span>
                    <span className="value">{result.details.fill_percentage.toFixed(1)}%</span>
                  </div>
                )}
              </div>
            ) : (
              <div className="error-message">
                {result.error || 'Operation failed'}
              </div>
            )}
          </div>
        )}
      </div>

      <div className="validators-list">
        <h3>📋 Configured Validators</h3>
        {Object.keys(validators).length > 0 ? (
          <div className="validators-grid">
            {Object.entries(validators).map(([netuid, validator]) => (
              <div key={netuid} className="validator-card">
                <div className="validator-netuid">Subnet {netuid}</div>
                <div className="validator-name">{validator.name}</div>
                <div className="validator-hotkey">
                  {validator.hotkey.substring(0, 15)}...
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="no-validators">
            No validators configured. Edit stake_config.yaml to add validators.
          </div>
        )}
      </div>
    </div>
  );
}

export default StakeManager;
