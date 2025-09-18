import React from 'react';
import SubnetIcon from '../common/SubnetIcon';
import { getSubnetDisplayName, getSubnetAssetPath, getSubnetDescription } from '../../utils/subnetAssets';

const SubnetGrid = ({ subnets = [], onSubnetClick, showDescription = true, size = 48 }) => {
  // Default subnets if none provided (using your available assets)
  const defaultSubnets = [18, 36, 62, 83, 93];
  const displaySubnets = subnets.length > 0 ? subnets : defaultSubnets;

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
      {displaySubnets.map((subnet) => {
        const netuid = typeof subnet === 'object' ? subnet.id || subnet.netuid : subnet;
        const subnetData = typeof subnet === 'object' ? subnet : { id: netuid };
        
        return (
          <div
            key={netuid}
            className={`bg-white rounded-lg shadow-sm border border-gray-200 p-4 text-center transition-all duration-200 ${
              onSubnetClick ? 'cursor-pointer hover:shadow-md hover:border-blue-300 hover:bg-blue-50' : ''
            }`}
            onClick={() => onSubnetClick && onSubnetClick(subnetData)}
          >
            <div className="flex flex-col items-center space-y-2">
              <SubnetIcon netuid={netuid} size={size} />
              <div>
                <p className="font-medium text-gray-900 text-sm">
                  {getSubnetDisplayName(netuid)}
                </p>
                {showDescription && (
                  <p className="text-xs text-gray-500 mt-1">
                    {getSubnetDescription(netuid)}
                  </p>
                )}
                {subnetData.stake_amount && (
                  <p className="text-xs text-blue-600 font-medium mt-1">
                    {subnetData.stake_amount.toFixed(2)} TAO
                  </p>
                )}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default SubnetGrid;
