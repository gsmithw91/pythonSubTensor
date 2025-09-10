# Subnet Coin Assets

For repo-wide setup and conventions, defer to [SINGLE_SOURCE_OF_TRUTH.md](SINGLE_SOURCE_OF_TRUTH.md).

This app can show custom coin images for subnets across the UI.

## Where to put images
Preferred during development:
- `react_ui/public/assets/subnets/<id>.png`
  - Example: `react_ui/public/assets/subnets/18.png`

Also supported by the backend (production-safe):
- `assets/subnets/<id>.png` at the repo root.

The server serves `/assets/...` by searching these locations in order:
1) `assets/` (repo root)
2) `react_ui/public/assets/`
3) `react_ui/build/assets/`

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

---
Last reviewed: 2025-09-08
