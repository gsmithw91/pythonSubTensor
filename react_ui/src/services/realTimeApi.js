/**
 * Real-Time API Service
 * 
 * Handles WebSocket connections and real-time data streaming
 * for live updates from the backend services
 */

import { io } from 'socket.io-client';

class RealTimeApiService {
  constructor() {
    this.socket = null;
    this.isConnected = false;
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 5;
    this.reconnectDelay = 1000;
    this.subscriptions = new Map();
    this.eventHandlers = new Map();
    
    // Configuration
    this.config = {
      url: process.env.REACT_APP_WEBSOCKET_URL || 'http://localhost:5001',
      options: {
        transports: ['polling', 'websocket'], // Try polling first for better compatibility
        timeout: 60000, // Increased timeout to match backend
        forceNew: false, // Allow connection reuse
        reconnection: true,
        reconnectionAttempts: this.maxReconnectAttempts,
        reconnectionDelay: this.reconnectDelay,
        reconnectionDelayMax: 5000,
        maxReconnectionAttempts: 5,
        randomizationFactor: 0.5,
        upgrade: true,
        rememberUpgrade: false,
        withCredentials: false,
        autoConnect: false, // Manual connection control
      }
    };
  }

  // Connection Management
  connect() {
    if (this.socket && this.isConnected) {
      console.log('🔌 WebSocket already connected');
      return Promise.resolve();
    }

    return new Promise((resolve, reject) => {
      console.log('🔌 Connecting to WebSocket...');
      
      this.socket = io(this.config.url, this.config.options);
      
      this.socket.on('connect', () => {
        console.log('✅ WebSocket connected successfully');
        console.log('🔌 Connection details:', {
          id: this.socket.id,
          transport: this.socket.io.engine.transport.name,
          url: this.config.url
        });
        this.isConnected = true;
        this.reconnectAttempts = 0;
        this.setupEventHandlers();
        resolve();
      });

      this.socket.on('connect_error', (error) => {
        console.error('❌ WebSocket connection error:', {
          error: error.message,
          type: error.type,
          description: error.description,
          context: error.context,
          url: this.config.url,
          transport: error.transport
        });
        this.isConnected = false;
        reject(error);
      });

      this.socket.on('disconnect', (reason) => {
        console.log('🔌 WebSocket disconnected:', reason);
        this.isConnected = false;
        this.handleDisconnection(reason);
      });

      this.socket.on('reconnect', (attemptNumber) => {
        console.log(`🔄 WebSocket reconnected after ${attemptNumber} attempts`);
        this.isConnected = true;
        this.reconnectAttempts = 0;
        this.resubscribeAll();
      });

      this.socket.on('reconnect_error', (error) => {
        console.error('❌ WebSocket reconnection error:', error);
        this.reconnectAttempts++;
      });

      this.socket.on('reconnect_failed', () => {
        console.error('❌ WebSocket reconnection failed after maximum attempts');
        this.isConnected = false;
      });
    });
  }

  disconnect() {
    if (this.socket) {
      console.log('🔌 Disconnecting WebSocket...');
      this.socket.disconnect();
      this.socket = null;
      this.isConnected = false;
      this.subscriptions.clear();
      this.eventHandlers.clear();
    }
  }

  setupEventHandlers() {
    // Service health updates
    this.socket.on('service_health_update', (data) => {
      this.emit('service_health_update', data);
    });

    // Agent status updates
    this.socket.on('agent_status_update', (data) => {
      this.emit('agent_status_update', data);
    });

    // Liquidity data updates
    this.socket.on('liquidity_update', (data) => {
      this.emit('liquidity_update', data);
    });

    // Workflow progress updates
    this.socket.on('workflow_progress', (data) => {
      this.emit('workflow_progress', data);
    });

    // Alert notifications
    this.socket.on('alert_notification', (data) => {
      this.emit('alert_notification', data);
    });

    // Metrics updates
    this.socket.on('metrics_update', (data) => {
      this.emit('metrics_update', data);
    });

    // OHLC data updates
    this.socket.on('ohlc_update', (data) => {
      this.emit('ohlc_update', data);
    });
  }

  handleDisconnection(reason) {
    // Attempt to reconnect for certain disconnect reasons
    if (reason === 'io server disconnect') {
      // Server initiated disconnect, don't reconnect automatically
      console.log('🔌 Server initiated disconnect');
    } else {
      // Client disconnect, attempt to reconnect
      console.log('🔄 Attempting to reconnect...');
    }
  }

  resubscribeAll() {
    console.log('🔄 Resubscribing to all channels...');
    for (const [channel, options] of this.subscriptions) {
      this.subscribe(channel, null, options, false); // Don't store again
    }
  }

  // Event Management
  on(event, handler) {
    if (!this.eventHandlers.has(event)) {
      this.eventHandlers.set(event, new Set());
    }
    this.eventHandlers.get(event).add(handler);
    
    return () => this.off(event, handler);
  }

  off(event, handler) {
    const handlers = this.eventHandlers.get(event);
    if (handlers) {
      handlers.delete(handler);
      if (handlers.size === 0) {
        this.eventHandlers.delete(event);
      }
    }
  }

  emit(event, data) {
    const handlers = this.eventHandlers.get(event);
    if (handlers) {
      handlers.forEach(handler => {
        try {
          handler(data);
        } catch (error) {
          console.error(`Error in event handler for ${event}:`, error);
        }
      });
    }
  }

  // Subscription Management
  subscribe(channel, handler, options = {}, store = true) {
    if (!this.isConnected) {
      console.warn('🔌 Cannot subscribe - WebSocket not connected');
      return null;
    }

    console.log(`📡 Subscribing to channel: ${channel}`);
    
    if (store) {
      this.subscriptions.set(channel, options);
    }

    // Send subscription request to server
    this.socket.emit('subscribe', { channel, options });

    // Set up handler if provided
    if (handler) {
      const unsubscribe = this.on(channel, handler);
      return unsubscribe;
    }

    return () => this.unsubscribe(channel);
  }

  unsubscribe(channel) {
    if (!this.isConnected) {
      console.warn('🔌 Cannot unsubscribe - WebSocket not connected');
      return;
    }

    console.log(`📡 Unsubscribing from channel: ${channel}`);
    
    this.subscriptions.delete(channel);
    this.socket.emit('unsubscribe', { channel });
    
    // Remove all handlers for this channel
    this.eventHandlers.delete(channel);
  }

  // Specific Subscription Methods
  subscribeToServiceHealth(handler) {
    return this.subscribe('service_health', handler);
  }

  subscribeToAgentStatus(agentName, handler) {
    return this.subscribe('agent_status', handler, { agent: agentName });
  }

  subscribeToLiquidityUpdates(netuid, handler) {
    return this.subscribe('liquidity_updates', handler, { netuid });
  }

  subscribeToWorkflowProgress(workflowId, handler) {
    return this.subscribe('workflow_progress', handler, { workflow_id: workflowId });
  }

  subscribeToAlerts(severity, handler) {
    return this.subscribe('alerts', handler, { severity });
  }

  subscribeToMetrics(serviceName, handler) {
    return this.subscribe('metrics', handler, { service: serviceName });
  }

  subscribeToOHLCUpdates(netuid, timeframe, handler) {
    return this.subscribe('ohlc_updates', handler, { netuid, timeframe });
  }

  // Utility Methods
  getConnectionStatus() {
    return {
      connected: this.isConnected,
      reconnectAttempts: this.reconnectAttempts,
      subscriptions: Array.from(this.subscriptions.keys()),
      eventHandlers: Array.from(this.eventHandlers.keys()),
    };
  }

  // Send custom messages to server
  send(event, data) {
    if (!this.isConnected) {
      console.warn('🔌 Cannot send message - WebSocket not connected');
      return false;
    }

    this.socket.emit(event, data);
    return true;
  }

  // Ping server for connection test
  ping() {
    return new Promise((resolve, reject) => {
      if (!this.isConnected) {
        reject(new Error('WebSocket not connected'));
        return;
      }

      const startTime = Date.now();
      
      this.socket.emit('ping', { timestamp: startTime });
      
      const timeout = setTimeout(() => {
        reject(new Error('Ping timeout'));
      }, 5000);

      this.socket.once('pong', (data) => {
        clearTimeout(timeout);
        const latency = Date.now() - startTime;
        resolve({ latency, serverTime: data.timestamp });
      });
    });
  }
}

// Create singleton instance
const realTimeApi = new RealTimeApiService();

// Auto-connect in development
if (process.env.NODE_ENV === 'development') {
  // Don't auto-connect, let components decide when to connect
  console.log('🔌 Real-time API service initialized (not auto-connecting)');
}

export default realTimeApi;
