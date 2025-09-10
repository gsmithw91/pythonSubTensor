import React from 'react';

export const AppContext = React.createContext(null);

export const useAppContext = () => {
  const ctx = React.useContext(AppContext);
  if (!ctx) {
    // Optional: return a partial object to avoid crashes when not wrapped
    return {};
  }
  return ctx;
};
