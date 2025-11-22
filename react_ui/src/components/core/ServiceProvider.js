
import React, { createContext, useContext } from 'react';
import api from '../../services/orchestratorApi';

const ServiceContext = createContext();

export const useServices = () => useContext(ServiceContext);

const ServiceProvider = ({ children }) => {
  // In the future, this can be expanded to include more services
  const services = {
    orchestratorApi: api,
  };

  return (
    <ServiceContext.Provider value={services}>
      {children}
    </ServiceContext.Provider>
  );
};

export default ServiceProvider;
