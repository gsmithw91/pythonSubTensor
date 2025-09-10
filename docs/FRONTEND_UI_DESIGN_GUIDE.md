# React Frontend Design & Style Guide

Global commands and standards: see [SINGLE_SOURCE_OF_TRUTH.md](SINGLE_SOURCE_OF_TRUTH.md).

This guide defines how the React UI aligns with `server/app_enhanced.py`, ensures consistent layouts, and standardizes styling, states, and interactions.

## Goals & Principles
- Clarity first: surface status, actions, and errors quickly.
- Consistent shells, cards, and grids across all panels.
- Accessible by default; fast perceived performance with skeletons.

## Architecture Overview
- App shell: `src/App.js` with sidebar/topbar, route content.
- Services: centralized HTTP/WebSocket in `src/services/orchestratorApi.js` (proxy to `:5001`).
- Utilities: `src/utils/backendBase.js`, `src/utils/logger.js` (component‑scoped logs).
- Components live in `src/components/` and follow cohesive “panel/card” patterns.
- Connectivity: Socket.IO with explicit transports and CORS; heartbeat status via `/api/services/status`.

## Layout System
- Page container: `max-w-7xl mx-auto px-4 sm:px-6 lg:px-8`.
- Grid: Tailwind responsive grid; prefer `grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 md:gap-6`.
- Cards: `rounded-lg border border-slate-200 bg-white shadow-sm dark:bg-slate-900` with header/body/footer.
- Spacing: Tailwind scale (`p-4 md:p-6`, `space-y-4`).
- Empty state: icon + title + helpful action; loading: skeletons.

## Styling & Theming
- Tailwind 3.x; tokens from `tailwind.config.js` (`primary`, `secondary`).
- Status colors: info=`primary-600`, success=`green-600`, warning=`amber-600`, danger=`red-600`.
- Badges: `inline-flex items-center px-2 py-0.5 text-xs font-medium rounded-full` + status color background/foreground.
- Icons: `lucide-react` sized via `h-4 w-4` and `text-slate-500`.
- Dark mode: prefer utility classes with `dark:` variants; avoid inline styles.

## Components & Patterns
- Panel header: title + optional actions (primary button `btn-primary`, secondary `btn-ghost`).
- Cards list: consistent metrics row, CTA area, and footnotes.
- Skeletons: gray blocks mirroring layout; hide when data loads.
- Tables: small, striped (`odd:bg-slate-50 dark:odd:bg-slate-800`), sticky header on long lists.
- Forms: label above input, help text below; primary action right‑aligned in footer.

## State & Data Flows
- API calls only via `orchestratorApi` methods (e.g., `getSystemStatus`, `getPortfolioSnapshots`).
- Configure backend base with `REACT_APP_BACKEND_BASE_URL` or fallback in `backendBase.js`.
- WebSocket: initialize once via `orchestratorApi.initializeSocket()` with `transports=['websocket','polling']` and reconnect handlers; subscribe to channels for live updates.
- Logging: enable per NEXT_STEPS with `localStorage` keys: `LOG_ENABLED=1`, `LOG_LEVEL=debug`, `LOG_COMPONENTS=App,PortfolioDashboard`.

## Routing & Navigation
- Route per top‑level feature: Portfolio, Alerts, Strategies, System, Docs.
- Keep shallow routes (2 levels max). Lazy‑load heavy views if needed.
- Preserve scroll/selection state across tabs when reasonable.

## Accessibility & UX
- Keyboard: `/` focuses chat input; `Enter` submits; ensure focus rings visible (`focus:outline-none focus:ring-2`).
- ARIA: label interactive icons; use `aria-live` for streaming updates.
- Contrast: meet WCAG AA; verify dark/light variants.

## Testing
- Unit/UI: React Testing Library for components with mocked `orchestratorApi`.
- E2E: Playwright scaffolding under `react_ui/` (`test:e2e` script) per `docs/NEXT_STEPS.md`.
- Smoke paths: load `/`, toggle sidebar, navigate tabs, verify status badge and alerts list.
- Connectivity smoke: reload page with DevTools open; expect Socket.IO to reconnect within 30s and no fatal errors.
- ServicesDashboard smoke: `/api/services/status` returns 200; chips reflect running services and warn on late heartbeats.

## File & Naming Conventions
- Components: `UpperCamelCase.js` in `src/components/`; exports default component.
- Services/utils: `lower_snake_or_camel.js` in `src/services/` or `src/utils/`.
- Tests: colocate as `ComponentName.test.js` or keep under `src/__tests__/` when broader.

## Example Snippets
- Card shell: `div.rounded-lg.border.bg-white.shadow-sm p-4 space-y-3`.
- Primary button: `btn btn-primary` → `inline-flex items-center rounded-md bg-primary-600 px-3 py-2 text-white hover:bg-primary-700`.
- Status badge: `inline-flex items-center rounded-full bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300 px-2 py-0.5`.

## Rollout Plan (from NEXT_STEPS)
1) Alerts/Events: `AlertsPanel`, `AlertRulesPanel` → add logs, skeletons, unified badges.
2) Strategies: normalize card layout/CTAs; loading and empty states.
3) System/Registry: standardize grids, icons, status chips.

---
Last reviewed: 2025-09-08
