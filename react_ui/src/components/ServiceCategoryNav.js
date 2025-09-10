import React from 'react';
import { 
  AlertCircle, 
  MessageSquare, 
  Bell, 
  Database, 
  BarChart3, 
  Play, 
  Server,
  TestTube
} from 'lucide-react';

const CATEGORY_CONFIG = {
  alerts: {
    label: 'Alerts',
    icon: AlertCircle,
    color: 'text-red-600 bg-red-50',
    description: 'Price, portfolio, and subnet alerts'
  },
  discord: {
    label: 'Discord',
    icon: MessageSquare,
    color: 'text-purple-600 bg-purple-50',
    description: 'Bot services and notifications'
  },
  notify: {
    label: 'Notifications',
    icon: Bell,
    color: 'text-blue-600 bg-blue-50',
    description: 'Email, Slack, and other notifications'
  },
  core: {
    label: 'Core',
    icon: Server,
    color: 'text-gray-600 bg-gray-50',
    description: 'Database and core services'
  },
  data: {
    label: 'Data',
    icon: Database,
    color: 'text-green-600 bg-green-50',
    description: 'OHLC, snapshots, and data management'
  },
  monitoring: {
    label: 'Monitoring',
    icon: BarChart3,
    color: 'text-orange-600 bg-orange-50',
    description: 'Anomaly detection and monitoring'
  },
  execution: {
    label: 'Execution',
    icon: Play,
    color: 'text-indigo-600 bg-indigo-50',
    description: 'Rebalancing and execution services'
  },
  testing: {
    label: 'Testing',
    icon: TestTube,
    color: 'text-teal-600 bg-teal-50',
    description: 'Test and validation services'
  }
};

export default function ServiceCategoryNav({ activeCategory, onCategoryChange, serviceCounts = {} }) {
  return (
    <div className="bg-white rounded-lg shadow-sm border border-slate-200 p-4">
      <h3 className="text-sm font-semibold text-gray-900 mb-3">Service Categories</h3>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
        {Object.entries(CATEGORY_CONFIG).map(([key, config]) => {
          const Icon = config.icon;
          const count = serviceCounts[key] || 0;
          const isActive = activeCategory === key;
          
          return (
            <button
              key={key}
              onClick={() => onCategoryChange(key)}
              className={`
                flex flex-col items-center p-3 rounded-lg transition-all text-sm
                ${isActive 
                  ? `${config.color} border-2 border-current` 
                  : 'hover:bg-gray-50 border border-transparent'
                }
              `}
            >
              <Icon className={`h-5 w-5 mb-1 ${isActive ? 'text-current' : 'text-gray-400'}`} />
              <span className={`font-medium ${isActive ? 'text-current' : 'text-gray-700'}`}>
                {config.label}
              </span>
              {count > 0 && (
                <span className={`text-xs px-1.5 py-0.5 rounded-full mt-1 ${
                  isActive ? 'bg-white bg-opacity-60' : 'bg-gray-100 text-gray-600'
                }`}>
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}

export { CATEGORY_CONFIG };
