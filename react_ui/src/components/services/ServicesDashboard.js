import React, { useState, useEffect } from 'react';
import { getServicesStatus, controlService, createServiceLogStream } from '../../services/orchestratorApi';
import { initializeSocket } from '../../services/realTimeApi';

const ServicesDashboard = () => {
  const [services, setServices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedService, setSelectedService] = useState(null);
  const [logs, setLogs] = useState('');
  const [logStream, setLogStream] = useState(null);

  useEffect(() => {
    const socket = initializeSocket();
    fetchServices();

    socket.on('service_status', (data) => {
      setServices(prevServices => {
        const newServices = [...prevServices];
        const serviceIndex = newServices.findIndex(s => s.id === data.id);
        if (serviceIndex !== -1) {
          newServices[serviceIndex] = { ...newServices[serviceIndex], ...data };
        }
        return newServices;
      });
    });

    return () => {
      socket.off('service_status');
      if (logStream) {
        try { logStream.close(); } catch (_) {}
      }
    };
  }, [logStream]);

  const fetchServices = async () => {
    try {
      setLoading(true);
      const data = await getServicesStatus();
      const rows = Array.isArray(data)
        ? data
        : (data?.services ? Object.values(data.services) : (data?.data?.services ? Object.values(data.data.services) : []));
      setServices(rows || []);
      setError(null);
    } catch (err) {
      setError(err.message || 'Failed to fetch services');
      setServices([]);
    } finally {
      setLoading(false);
    }
  };

  const handleControlClick = async (serviceId, action) => {
    try {
      await controlService(serviceId, action);
      fetchServices(); // Refresh the list after action
    } catch (err) {
      setError(err.message || `Failed to ${action} service`);
    }
  };

  const handleViewLogs = async (service) => {
    try {
      setSelectedService(service);
      setLogs('');
      if (logStream) {
        try { logStream.close(); } catch (_) {}
      }
      const source = createServiceLogStream(service.id, (payload) => {
        const line = typeof payload === 'string' ? payload : (payload?.line || JSON.stringify(payload));
        setLogs(prev => (prev ? prev + '\n' : '') + line);
      }, (err) => {
        setLogs(prev => (prev ? prev + '\n' : '') + '[Log stream error]');
      });
      setLogStream(source);
    } catch (err) {
      setLogs('Failed to fetch logs');
    }
  };

  const handleCloseLogs = () => {
    if (logStream) {
      try { logStream.close(); } catch (_) {}
      setLogStream(null);
    }
    setSelectedService(null);
  };

  if (loading) return <div>Loading services...</div>;
  if (error) return <div className="text-red-500">Error: {error}</div>;

  return (
    <div className="p-4">
      <h2 className="text-2xl font-bold mb-4">Services Dashboard</h2>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {services.map((service) => (
          <div key={service.id} className="bg-white p-4 rounded-lg shadow-md">
            <h3 className="text-lg font-semibold">{service.name}</h3>
            <p>Status: <span className={service.is_running ? 'text-green-500' : 'text-red-500'}>{service.is_running ? 'Running' : 'Stopped'}</span></p>
            <div className="mt-4 flex space-x-2">
              <button onClick={() => handleControlClick(service.id, 'start')} className="bg-green-500 text-white px-3 py-1 rounded hover:bg-green-600">Start</button>
              <button onClick={() => handleControlClick(service.id, 'stop')} className="bg-red-500 text-white px-3 py-1 rounded hover:bg-red-600">Stop</button>
              <button onClick={() => handleControlClick(service.id, 'restart')} className="bg-blue-500 text-white px-3 py-1 rounded hover:bg-blue-600">Restart</button>
              <button onClick={() => handleViewLogs(service)} className="bg-gray-500 text-white px-3 py-1 rounded hover:bg-gray-600">Logs</button>
            </div>
          </div>
        ))}
      </div>
      {selectedService && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center">
          <div className="bg-white p-4 rounded-lg shadow-lg w-3/4 h-3/4">
            <h3 className="text-lg font-semibold mb-2">Logs for {selectedService.name}</h3>
            <pre className="bg-gray-100 p-2 rounded h-full overflow-auto">{logs}</pre>
            <button onClick={handleCloseLogs} className="mt-4 bg-red-500 text-white px-3 py-1 rounded hover:bg-red-600">Close</button>
          </div>
        </div>
      )}
    </div>
  );
};

export default ServicesDashboard;
