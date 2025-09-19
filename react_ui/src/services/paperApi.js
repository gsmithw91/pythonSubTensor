import apiClient from './apiClient';

const paperApi = {
  // Wallets
  async createWallet({ user_id, name, initial_usd = 0, initial_tao = 0 }) {
    return apiClient.post('/api/paper/wallets', { user_id, name, initial_usd, initial_tao });
  },
  async getWalletByUser(user_id) {
    return apiClient.get(`/api/paper/wallets/by-user/${encodeURIComponent(user_id)}`);
  },
  async getWallet(wallet_id) {
    return apiClient.get(`/api/paper/wallets/${wallet_id}`);
  },
  async fundWallet({ wallet_id, usd_amount = 0, tao_amount = 0, note = '' }) {
    return apiClient.post('/api/paper/wallets/fund', { wallet_id, usd_amount, tao_amount, note });
  },

  // Trade
  async trade(params) {
    // params includes: wallet_id, asset_type, side, asset_id?, qty?, usd_amount?, tao_amount?
    return apiClient.post('/api/paper/trade', params);
  },

  // Portfolio
  async portfolio(wallet_id) {
    return apiClient.get(`/api/paper/portfolio/${wallet_id}`);
  },

  // Simulation
  async simulate(payload) {
    return apiClient.post('/api/paper/simulate', payload);
  },
  async simulateCsv(payload) {
    // csv string
    return apiClient.post('/api/paper/simulate?format=csv', payload, { responseType: 'text' });
  },
  async simulatePng(payload) {
    // returns binary (Blob)
    return apiClient.post('/api/paper/simulate?format=png', payload, { responseType: 'blob' });
  },

  // Leaderboard
  async leaderboard() {
    return apiClient.get('/api/paper/leaderboard');
  },
  async leaderboardCsv() {
    return apiClient.get('/api/paper/leaderboard', { format: 'csv' });
  },
};

export default paperApi;

