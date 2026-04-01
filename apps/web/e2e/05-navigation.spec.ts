import { test, expect } from '@playwright/test'
import { mockAuth, mockLambdaSimple } from './helpers'

test.describe('Navigation', () => {
  test.beforeEach(async ({ page }) => {
    await mockAuth(page)
    await mockLambdaSimple(page, { sessions: [] })
  })

  test('top nav shows Portfolio Intelligence branding', async ({ page }) => {
    await page.goto('/e2e.html')
    await expect(page.getByRole('heading', { name: 'Portfolio Intelligence' })).toBeVisible()
  })

  test('top nav has Dashboard button', async ({ page }) => {
    await page.goto('/e2e.html')
    await expect(page.getByRole('button', { name: 'Dashboard' })).toBeVisible()
  })

  test('top nav has New Chat button', async ({ page }) => {
    await page.goto('/e2e.html')
    await expect(page.getByRole('button', { name: 'New Chat' })).toBeVisible()
  })

  test('top nav has Admin button', async ({ page }) => {
    await page.goto('/e2e.html')
    await expect(page.getByRole('button', { name: 'Admin' })).toBeVisible()
  })

  test('top nav has theme toggle', async ({ page }) => {
    await page.goto('/e2e.html')
    const themeButton = page.getByRole('button', { name: /Light|Dark/ })
    await expect(themeButton).toBeVisible()
  })

  test('clicking New Chat navigates to chat view', async ({ page }) => {
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'New Chat' }).click()
    await expect(page.getByText('Ask questions about your portfolio projects.')).toBeVisible()
  })

  test('clicking Dashboard returns to dashboard', async ({ page }) => {
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'New Chat' }).click()
    await page.getByRole('button', { name: 'Dashboard' }).click()
    await expect(page.getByRole('heading', { name: 'Portfolio Intelligence' })).toBeVisible()
  })
})
