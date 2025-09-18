/**
 * Enhanced API Client for Bittensor PythonSubTensor Frontend
 * 
 * Centralized HTTP client with error handling, authentication, and retry logic
 * for seamless communication with the enhanced backend (21 agents, 22+ services)
 */

import axios from 'axios';

// Configuration
const API_CONFIG = {
  baseURL: process.env.REACT_APP_API_BASE_URL || 'http://localhost:5001',
  timeout: 30000, // 30 seconds
  retryAttempts: 3,
  retryDelay: 1000, // 1 second
};

// Request/Response interceptor helpers
const createRequestId = () => `req_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;

class ApiClient {
  constructor() {
    this.client = axios.create({
      baseURL: API_CONFIG.baseURL,
      timeout: API_CONFIG.timeout,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    this.setupInterceptors();
    this.requestQueue = new Map();
    this.retryQueue = new Set();
  }

  setupInterceptors() {
    // Request interceptor
    this.client.interceptors.request.use(
      (config) => {
        // Add request ID for tracking
        config.metadata = {
          requestId: createRequestId(),
          startTime: Date.now(),
        };

        // Add authentication if available
        const authToken = localStorage.getItem('auth_token');
        if (authToken) {
          config.headers.Authorization = `Bearer ${authToken}`;
        }

        // Log request (development only)
        if (process.env.NODE_ENV === 'development') {
          console.log(`🚀 API Request [${config.metadata.requestId}]:`, {
            method: config.method?.toUpperCase(),
            url: config.url,
            params: config.params,
            data: config.data,
          });
        }

        return config;
      },
      (error) => {
        console.error('❌ Request Error:', error);
        return Promise.reject(error);
      }
    );

    // Response interceptor
    this.client.interceptors.response.use(
      (response) => {
        const duration = Date.now() - response.config.metadata.startTime;
        
        // Log response (development only)
        if (process.env.NODE_ENV === 'development') {
          console.log(`✅ API Response [${response.config.metadata.requestId}]:`, {
            status: response.status,
            duration: `${duration}ms`,
            data: response.data,
          });
        }

        // Add metadata to response
        response.metadata = {
          requestId: response.config.metadata.requestId,
          duration,
          timestamp: new Date().toISOString(),
        };

        return response;
      },
      async (error) => {
        const requestId = error.config?.metadata?.requestId || 'unknown';
        const duration = error.config?.metadata?.startTime 
          ? Date.now() - error.config.metadata.startTime 
          : 0;

        console.error(`❌ API Error [${requestId}]:`, {
          status: error.response?.status,
          message: error.message,
          duration: `${duration}ms`,
          url: error.config?.url,
        });

        // Handle specific error cases
        if (error.response?.status === 401) {
          this.handleAuthError();
        }

        // Retry logic for network errors
        if (this.shouldRetry(error)) {
          return this.retryRequest(error);
        }

        return Promise.reject(this.formatError(error));
      }
    );
  }

  shouldRetry(error) {
    // Don't retry if already retrying this request
    if (this.retryQueue.has(error.config?.metadata?.requestId)) {
      return false;
    }

    // Retry on network errors or 5xx server errors
    return (
      !error.response || 
      error.code === 'NETWORK_ERROR' ||
      error.code === 'ECONNABORTED' ||
      (error.response.status >= 500 && error.response.status < 600)
    );
  }

  async retryRequest(error) {
    const requestId = error.config.metadata.requestId;
    const retryCount = error.config.retryCount || 0;

    if (retryCount >= API_CONFIG.retryAttempts) {
      return Promise.reject(this.formatError(error));
    }

    this.retryQueue.add(requestId);

    // Exponential backoff
    const delay = API_CONFIG.retryDelay * Math.pow(2, retryCount);
    await new Promise(resolve => setTimeout(resolve, delay));

    // Update config for retry
    error.config.retryCount = retryCount + 1;
    error.config.metadata.startTime = Date.now();

    console.log(`🔄 Retrying request [${requestId}] (attempt ${retryCount + 1}/${API_CONFIG.retryAttempts})`);

    try {
      const response = await this.client.request(error.config);
      this.retryQueue.delete(requestId);
      return response;
    } catch (retryError) {
      if (retryCount + 1 >= API_CONFIG.retryAttempts) {
        this.retryQueue.delete(requestId);
      }
      throw retryError;
    }
  }

  handleAuthError() {
    // Clear stored auth token
    localStorage.removeItem('auth_token');
    
    // Emit auth error event for app-wide handling
    window.dispatchEvent(new CustomEvent('auth-error', {
      detail: { message: 'Authentication failed' }
    }));
  }

  formatError(error) {
    const baseError = {
      message: error.message || 'An unexpected error occurred',
      code: error.code || 'UNKNOWN_ERROR',
      timestamp: new Date().toISOString(),
    };

    if (error.response) {
      return {
        ...baseError,
        status: error.response.status,
        statusText: error.response.statusText,
        data: error.response.data,
        url: error.config?.url,
      };
    }

    return baseError;
  }

  // Core HTTP methods
  async get(url, params = {}, options = {}) {
    const response = await this.client.get(url, { params, ...options });
    return response.data;
  }

  async post(url, data = {}, options = {}) {
    const response = await this.client.post(url, data, options);
    return response.data;
  }

  async put(url, data = {}, options = {}) {
    const response = await this.client.put(url, data, options);
    return response.data;
  }

  async patch(url, data = {}, options = {}) {
    const response = await this.client.patch(url, data, options);
    return response.data;
  }

  async delete(url, options = {}) {
    const response = await this.client.delete(url, options);
    return response.data;
  }

  // Utility methods
  setAuthToken(token) {
    if (token) {
      localStorage.setItem('auth_token', token);
      this.client.defaults.headers.Authorization = `Bearer ${token}`;
    } else {
      localStorage.removeItem('auth_token');
      delete this.client.defaults.headers.Authorization;
    }
  }

  getAuthToken() {
    return localStorage.getItem('auth_token');
  }

  setBaseURL(baseURL) {
    this.client.defaults.baseURL = baseURL;
  }

  // Health check
  async healthCheck() {
    try {
      const response = await this.get('/api/health');
      return {
        healthy: true,
        ...response,
      };
    } catch (error) {
      return {
        healthy: false,
        error: error.message,
      };
    }
  }

  // Batch requests
  async batch(requests) {
    try {
      const promises = requests.map(req => {
        const { method, url, data, params } = req;
        return this[method.toLowerCase()](url, method === 'GET' ? params : data);
      });

      const results = await Promise.allSettled(promises);
      
      return results.map((result, index) => ({
        requestId: requests[index].id || index,
        success: result.status === 'fulfilled',
        data: result.status === 'fulfilled' ? result.value : null,
        error: result.status === 'rejected' ? result.reason : null,
      }));
    } catch (error) {
      throw this.formatError(error);
    }
  }

  // Request cancellation
  createCancelToken() {
    return axios.CancelToken.source();
  }

  isCancel(error) {
    return axios.isCancel(error);
  }
}

// Create singleton instance
const apiClient = new ApiClient();

// Export both the class and instance
export { ApiClient };
export default apiClient;
