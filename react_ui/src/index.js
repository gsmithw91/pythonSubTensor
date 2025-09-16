import React from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
import App from './App';
import ErrorBoundary from './components/common/ErrorBoundary';

console.log('[index.js] React app initializing...');
console.log('[index.js] React version:', React.version);
console.log('[index.js] Environment:', process.env.NODE_ENV);
console.log('[index.js] Browser:', navigator.userAgent);

const root = ReactDOM.createRoot(document.getElementById('root'));
console.log('[index.js] Root element created');

root.render(
  <React.StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </React.StrictMode>
);

console.log('[index.js] App rendered to DOM');
