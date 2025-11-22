/**
 * BaseService (frontend)
 * Standardized wrapper for a backend service with health checks and metrics.
 */

import apiClient from '../apiClient';

class BaseService {
  constructor({ name, healthEndpoint, api = null, capabilities = [] }) {
    if (!name || !healthEndpoint) {
      throw new Error('BaseService requires name and healthEndpoint');
    }

    this.name = name;
    this.api = api;
    this.healthEndpoint = healthEndpoint;
    this.capabilities = capabilities;
    this.status = 'unknown';
    this.lastHealthCheck = null;
    this.metrics = {
      totalRequests: 0,
      successfulRequests: 0,
      failedRequests: 0,
      avgResponseTime: 0,
      consecutiveFailures: 0,
    };
  }

  async healthCheck({ timeoutMs = 5000 } = {}) {
    const started = Date.now();
    try {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), timeoutMs);

      // Prefer apiClient when available; fallback to fetch for raw endpoints
      let data;
      try {
        data = await apiClient.get(this.healthEndpoint);
      } catch (_) {
        const res = await fetch(this.healthEndpoint, { signal: controller.signal });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        data = await res.json();
      } finally {
        clearTimeout(timeout);
      }

      const duration = Date.now() - started;
      this.metrics.totalRequests += 1;
      this.metrics.successfulRequests += 1;
      const s = this.metrics.successfulRequests;
      this.metrics.avgResponseTime = s === 1
        ? duration
        : ((this.metrics.avgResponseTime * (s - 1) + duration) / s);

      // Normalize status field
      const payload = data || {};
      const hs = (payload.health || {}).status || payload.status;
      const normalized = (typeof hs === 'string' ? hs.toLowerCase() : 'unknown');
      this.status = ['healthy', 'ok'].includes(normalized) ? 'healthy' : (normalized || 'unknown');
      this.lastHealthCheck = Date.now();
      this.metrics.consecutiveFailures = this.status === 'healthy' ? 0 : (this.metrics.consecutiveFailures + 1);

      return { success: true, data: payload, status: this.status, responseTime: duration };
    } catch (error) {
      const duration = Date.now() - started;
      this.metrics.totalRequests += 1;
      this.metrics.failedRequests += 1;
      this.metrics.consecutiveFailures += 1;
      this.status = 'error';
      this.lastHealthCheck = Date.now();
      return { success: false, error: error.message, status: this.status, responseTime: duration };
    }
  }
}

export default BaseService;

