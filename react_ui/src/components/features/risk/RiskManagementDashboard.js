
import React, { useState, useEffect } from 'react';
import * as orchestratorApi from '../../../services/orchestratorApi';

const RiskManagementDashboard = () => {
  const [riskProfiles, setRiskProfiles] = useState([]);
  const [activeProfile, setActiveProfile] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchRiskProfiles();
  }, []);

  const fetchRiskProfiles = async () => {
    try {
      setLoading(true);
      const profiles = await orchestratorApi.listRiskProfiles();
      const config = await orchestratorApi.getRiskConfig();
      setRiskProfiles(profiles);
      setActiveProfile(config.active_profile);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch risk profiles');
    } finally {
      setLoading(false);
    }
  };

  const handleActivateProfile = async (profileName) => {
    try {
      await orchestratorApi.activateRiskProfile({ profile_name: profileName });
      fetchRiskProfiles();
    } catch (err) {
      setError(err.message || 'Failed to activate profile');
    }
  };

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Risk Management</h2>
      {loading && <div>Loading...</div>}
      {error && <div className="text-red-500">Error: {error}</div>}
      <div className="bg-white p-4 rounded-lg shadow-md">
        <h3 className="text-lg font-semibold mb-2">Risk Profiles</h3>
        <ul>
          {riskProfiles.map((profile) => (
            <li key={profile.name} className="flex justify-between items-center mb-2">
              <span>{profile.name}</span>
              <button 
                onClick={() => handleActivateProfile(profile.name)} 
                className={`px-3 py-1 rounded ${activeProfile === profile.name ? 'bg-green-500 text-white' : 'bg-gray-200'}`}>
                {activeProfile === profile.name ? 'Active' : 'Activate'}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
};

export default RiskManagementDashboard;
