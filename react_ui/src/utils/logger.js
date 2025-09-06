/**
 * Frontend Logging Utility
 * Provides structured logging for React components and services
 */

class FrontendLogger {
  constructor(context = 'App') {
    this.context = context;
    this.sessionId = this.generateSessionId();
    this.startTime = Date.now();
    
    console.log(`[Logger] [${this.context}] Logger initialized for session: ${this.sessionId}`);
  }

  generateSessionId() {
    return `sess_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }

  formatMessage(level, message, data = {}) {
    const timestamp = new Date().toISOString();
    const uptime = Date.now() - this.startTime;
    
    return {
      timestamp,
      sessionId: this.sessionId,
      context: this.context,
      level,
      message,
      uptime: `${uptime}ms`,
      data: data || {}
    };
  }

  info(message, data = {}) {
    const logData = this.formatMessage('INFO', message, data);
    console.log(`[${this.context}] [INFO] ${message}`, logData);
    return logData;
  }

  debug(message, data = {}) {
    const logData = this.formatMessage('DEBUG', message, data);
    console.debug(`[${this.context}] [DEBUG] ${message}`, logData);
    return logData;
  }

  warn(message, data = {}) {
    const logData = this.formatMessage('WARN', message, data);
    console.warn(`[${this.context}] [WARN] ${message}`, logData);
    return logData;
  }

  error(message, error = null, data = {}) {
    const logData = this.formatMessage('ERROR', message, {
      ...data,
      error: error ? {
        message: error.message,
        stack: error.stack,
        name: error.name
      } : null
    });
    console.error(`[${this.context}] [ERROR] ${message}`, logData);
    return logData;
  }

  // Component lifecycle logging
  componentDidMount(componentName, props = {}) {
    return this.info(`Component ${componentName} mounted`, { 
      lifecycle: 'mount', 
      props: Object.keys(props) 
    });
  }

  componentWillUnmount(componentName) {
    return this.info(`Component ${componentName} will unmount`, { 
      lifecycle: 'unmount' 
    });
  }

  // State change logging
  stateChange(componentName, oldState, newState, action = 'unknown') {
    return this.debug(`State change in ${componentName}`, {
      action,
      oldState: this.sanitizeState(oldState),
      newState: this.sanitizeState(newState),
      changedKeys: this.getChangedKeys(oldState, newState)
    });
  }

  // User interaction logging
  userInteraction(action, element, data = {}) {
    return this.info(`User interaction: ${action}`, {
      interaction: true,
      element,
      ...data
    });
  }

  // API call logging
  apiCall(endpoint, method = 'GET', requestData = {}) {
    return this.info(`API call: ${method} ${endpoint}`, {
      api: true,
      endpoint,
      method,
      hasRequestData: Object.keys(requestData).length > 0
    });
  }

  apiResponse(endpoint, success, responseData = {}, duration = 0) {
    const level = success ? 'info' : 'error';
    const message = `API response: ${endpoint} - ${success ? 'SUCCESS' : 'FAILED'}`;
    
    return this[level](message, {
      api: true,
      endpoint,
      success,
      duration: `${duration}ms`,
      responseSize: JSON.stringify(responseData).length
    });
  }

  // Socket event logging
  socketEvent(eventName, data = {}, direction = 'received') {
    return this.debug(`Socket ${direction}: ${eventName}`, {
      socket: true,
      eventName,
      direction,
      hasData: Object.keys(data).length > 0
    });
  }

  // Performance logging
  performance(operation, duration, data = {}) {
    const level = duration > 1000 ? 'warn' : 'debug';
    return this[level](`Performance: ${operation} took ${duration}ms`, {
      performance: true,
      operation,
      duration,
      ...data
    });
  }

  // Helper methods
  sanitizeState(state) {
    if (typeof state !== 'object' || state === null) return state;
    
    const sanitized = {};
    for (const [key, value] of Object.entries(state)) {
      if (typeof value === 'function') {
        sanitized[key] = '[Function]';
      } else if (value instanceof Error) {
        sanitized[key] = `[Error: ${value.message}]`;
      } else if (Array.isArray(value)) {
        sanitized[key] = `[Array(${value.length})]`;
      } else if (typeof value === 'object' && value !== null) {
        sanitized[key] = `[Object keys: ${Object.keys(value).join(', ')}]`;
      } else {
        sanitized[key] = value;
      }
    }
    return sanitized;
  }

  getChangedKeys(oldState, newState) {
    if (typeof oldState !== 'object' || typeof newState !== 'object') {
      return [];
    }

    const changed = [];
    const allKeys = new Set([...Object.keys(oldState || {}), ...Object.keys(newState || {})]);
    
    for (const key of allKeys) {
      if (oldState?.[key] !== newState?.[key]) {
        changed.push(key);
      }
    }
    
    return changed;
  }

  // Group related logs
  group(groupName, callback) {
    console.group(`[${this.context}] ${groupName}`);
    try {
      const result = callback(this);
      console.groupEnd();
      return result;
    } catch (error) {
      console.groupEnd();
      this.error(`Error in log group: ${groupName}`, error);
      throw error;
    }
  }
}

// Create logger instances for different contexts
export const appLogger = new FrontendLogger('App');
export const apiLogger = new FrontendLogger('API');
export const componentLogger = new FrontendLogger('Component');
export const socketLogger = new FrontendLogger('Socket');

// Default export
export default FrontendLogger;

// Global error handler
window.addEventListener('error', (event) => {
  appLogger.error('Global error caught', event.error, {
    filename: event.filename,
    lineno: event.lineno,
    colno: event.colno
  });
});

window.addEventListener('unhandledrejection', (event) => {
  appLogger.error('Unhandled promise rejection', event.reason, {
    promise: '[Promise]'
  });
});
