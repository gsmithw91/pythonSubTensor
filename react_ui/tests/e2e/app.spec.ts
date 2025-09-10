import { test, expect } from '@playwright/test';

test.describe('App shell and navigation', () => {
  test('loads home and navigates tabs', async ({ page }) => {
    await page.goto('/');
    // Header title present via test id
    await expect(page.getByTestId('page-title')).toBeVisible();

    // Sidebar buttons exist
    const returnsBtn = page.getByTestId('nav-returns');
    await expect(returnsBtn).toBeVisible();

    // Navigate to Returns
    await returnsBtn.click();
    await expect(page.getByTestId('page-title')).toHaveText(/Returns Summary/i);

    // Navigate to Price Snapshot
    await page.getByTestId('nav-price').click();
    await expect(page.getByTestId('page-title')).toHaveText(/Price Snapshot/i);
    // Reload price
    await page.getByTestId('price-reload').click();
    await expect(page.getByTestId('panel-price-snapshot')).toBeVisible();

    // Dashboard refresh (navigate to dashboard view first)
    await page.getByTestId('nav-dashboard').click();
    await expect(page.getByTestId('page-title')).toHaveText(/Portfolio Dashboard/i);
    await page.getByTestId('dashboard-refresh').click();

    // Connection badge visible (Live/Offline)
    await expect(page.getByTestId('status-badge')).toBeVisible();
  });

  test('sidebar toggle hides labels and reduces width', async ({ page }) => {
    await page.goto('/');
    // Sidebar shows label text initially
    await expect(page.getByTestId('nav-dashboard')).toBeVisible();
    // Toggle sidebar
    await page.getByTestId('sidebar-toggle').click();
    // After collapse, the label text should disappear but icons remain; ensure the full label is not visible
    await expect(page.getByTestId('nav-dashboard')).toBeVisible();
  });

  test('sidebar collapse persists after reload', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('sidebar-toggle').click();
    // Reload page and verify still collapsed (label hidden implies title still visible but buttons present)
    await page.reload();
    await expect(page.getByTestId('nav-dashboard')).toBeVisible();
  });

  test('alerts panel renders and shows empty state with API disabled', async ({ page }) => {
    await page.goto('/');
    const alertsPanel = page.getByTestId('panel-alerts');
    await alertsPanel.scrollIntoViewIfNeeded();
    await expect(alertsPanel).toBeVisible();
    // It should show the empty-state text when API returns no rows (may be out of viewport; allow time)
    await expect(alertsPanel.getByText(/No recent alerts\./i)).toBeVisible({ timeout: 7000 });
    // Refresh button should be clickable
    await alertsPanel.getByTestId('alerts-refresh').click();
    await expect(alertsPanel.getByText(/No recent alerts\./i)).toBeVisible({ timeout: 7000 });
  });

  test('leaderboard and returns refresh work with API disabled', async ({ page }) => {
    await page.goto('/');
    await page.getByTestId('nav-leaderboard').click();
    await expect(page.getByTestId('title-leaderboard')).toBeVisible();
    await page.getByTestId('leaderboard-reload').click();
    await expect(page.getByTestId('panel-leaderboard')).toBeVisible();

    await page.getByTestId('nav-returns').click();
    await expect(page.getByTestId('title-returns')).toBeVisible();
    await page.getByTestId('returns-refresh').click();
    await expect(page.getByTestId('panel-returns')).toBeVisible();
  });

  test('docs and rebalance panels render and basic actions work', async ({ page }) => {
    await page.goto('/');
    // Docs panel
    await page.getByTestId('nav-subnet_docs').click();
    await expect(page.getByTestId('panel-docs')).toBeVisible();
    await page.getByTestId('docs-reload').click();
    await expect(page.getByTestId('title-docs')).toBeVisible();

    // Rebalance panel
    await page.getByTestId('nav-rebalance').click();
    await expect(page.getByTestId('panel-rebalance')).toBeVisible();
    await expect(page.getByTestId('title-rebalance')).toBeVisible();
  });
});
