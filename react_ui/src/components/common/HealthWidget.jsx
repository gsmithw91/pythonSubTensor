import React, { useEffect, useState } from 'react';

const Badge = ({ ok }) => (
  <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${ok ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}`}>
    {ok ? 'OK' : 'Issue'}
  </span>
);

const Row = ({ name, ok, details }) => (
  <div className="flex items-center justify-between py-1 text-sm">
    <div className="text-gray-700">{name}</div>
    <div className="flex items-center gap-2">
      <Badge ok={ok} />
      {details?.interval_seconds != null && (
        <span className="text-xs text-gray-500">{details.interval_seconds}s</span>
      )}
    </div>
  </div>
);

const HealthWidget = ({ orchestratorApi, refreshMs = 60000 }) => {
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);

  const fetchData = async () => {
    try {
      setLoading(true);
      const res = await orchestratorApi.getHealthChecklist();
      if (res && res.success) setHealth(res.health);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    const id = setInterval(fetchData, refreshMs);
    return () => clearInterval(id);
  }, []);

  const checks = (health?.checks || []).reduce((acc, c) => { acc[c.name] = c; return acc; }, {});
  const overallOk = health?.ok;

  return (
    <div className="bg-white rounded-lg shadow p-4">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-sm font-semibold text-gray-900">System Health</h3>
        {loading ? <span className="text-xs text-gray-500">Loading…</span> : <Badge ok={!!overallOk} />}
      </div>
      <div className="space-y-1">
        <Row name="Discord Bot" ok={checks.discord_bot?.ok} details={checks.discord_bot?.details} />
        <Row name="Price Alerts" ok={checks.price_alert_service?.ok} details={checks.price_alert_service?.details} />
        <Row name="All‑Subnets Alerts" ok={checks.all_subnet_alert_service?.ok} details={checks.all_subnet_alert_service?.details} />
        <Row name="OHLC Service" ok={checks.ohlc_minute_service?.ok} details={checks.ohlc_minute_service?.details} />
        <Row name="Minute Spike" ok={checks.minute_spike_service?.ok} details={checks.minute_spike_service?.details} />
      </div>
      <div className="mt-2 text-right">
        <a href="/api/health/checklist" className="text-xs text-blue-600 hover:underline">View details</a>
      </div>
    </div>
  );
};

export default HealthWidget;

