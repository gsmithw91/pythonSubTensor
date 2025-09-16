import React from 'react';
import SubnetIcon from './SubnetIcon';
import { getSubnetDisplayName, getSubnetDescription } from '../utils/subnetAssets';
import { TrendingUp, TrendingDown } from 'lucide-react';

const SubnetCard = ({ 
  subnet, 
  showPerformance = true, 
  showStakeAmount = true, 
  onClick,
  className = '' 
}) => {
  const netuid = subnet.subnet_id || subnet.netuid || subnet.id;
  
  const getPerformanceColor = (value) => {
    if (typeof value === 'string' && value.includes('+')) return 'text-green-600';
    if (typeof value === 'string' && value.includes('-')) return 'text-red-600';
    if (typeof value === 'number' && value > 0) return 'text-green-600';
    if (typeof value === 'number' && value < 0) return 'text-red-600';
    return 'text-gray-600';
  };

  const getRiskColor = (score) => {
    if (typeof score === 'number') {
      if (score <= 0.3) return 'text-green-600 bg-green-50';
      if (score <= 0.6) return 'text-yellow-600 bg-yellow-50';
      return 'text-red-600 bg-red-50';
    }
    return 'text-gray-600 bg-gray-50';
  };

  return (
    <div
      className={`bg-white rounded-lg shadow-sm border border-gray-200 p-4 transition-all duration-200 ${
        onClick ? 'cursor-pointer hover:shadow-md hover:border-blue-300' : ''
      } ${className}`}
      onClick={() => onClick && onClick(subnet)}
    >
      <div className="flex items-center space-x-3">
        <SubnetIcon netuid={netuid} size={48} />
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between">
            <div>
              <p className="font-medium text-gray-900 truncate">
                {getSubnetDisplayName(netuid)}
              </p>
              <p className="text-xs text-gray-500 truncate">
                {getSubnetDescription(netuid)}
              </p>
            </div>
            {showPerformance && subnet.performance_24h && (
              <div className="flex items-center space-x-1">
                {subnet.performance_24h > 0 ? (
                  <TrendingUp className="w-4 h-4 text-green-600" />
                ) : (
                  <TrendingDown className="w-4 h-4 text-red-600" />
                )}
                <span className={`text-sm font-medium ${getPerformanceColor(subnet.performance_24h)}`}>
                  {typeof subnet.performance_24h === 'number' 
                    ? `${subnet.performance_24h > 0 ? '+' : ''}${subnet.performance_24h.toFixed(2)}%`
                    : subnet.performance_24h
                  }
                </span>
              </div>
            )}
          </div>
          
          {showStakeAmount && subnet.stake_amount && (
            <div className="mt-2 flex items-center justify-between">
              <div>
                <p className="text-sm text-gray-600">
                  {subnet.stake_amount.toFixed(2)} TAO
                </p>
                {subnet.percentage && (
                  <p className="text-xs text-gray-500">
                    {subnet.percentage.toFixed(1)}% of portfolio
                  </p>
                )}
              </div>
              {subnet.risk_score && (
                <div className={`inline-flex items-center px-2 py-1 rounded-full text-xs ${getRiskColor(subnet.risk_score)}`}>
                  Risk: {subnet.risk_score.toFixed(2)}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default SubnetCard;
