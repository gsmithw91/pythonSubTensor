# Subnet Coin Assets

This app can show custom coin images for subnets across the UI.

## Where to put images
- Place PNG/SVG files under `react_ui/public/assets/subnets/` using the subnet number as filename.
  - Example for subnet 18: `react_ui/public/assets/subnets/18.png`
  - Example for subnet 36: `react_ui/public/assets/subnets/36.png`

The app will automatically resolve images by conventional path. If an image is missing, it falls back to a badge with the subnet number.

## Programmatic registration (optional)
If you prefer a custom filename or CDN URL, register it at runtime:

```js
// react_ui/src/utils/subnetAssets.js
import { setSubnetAsset } from './utils/subnetAssets';
setSubnetAsset(18, 'https://cdn.example.com/my-coins/subnet-18.png');
```

## Where it appears
- PortfolioDashboard positions list (icon next to each subnet)
- Decision cards in chat sidebar
- Any component can import `SubnetIcon`:

```jsx
import SubnetIcon from '../components/SubnetIcon';
<SubnetIcon netuid={18} size={40} />
```

No rebuild is needed for conventional path changes during dev (CRA serves from `public/`).

