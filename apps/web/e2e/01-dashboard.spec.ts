import { test, expect } from '@playwright/test'
import { mockAuth, mockLambdaSimple } from './helpers'

test.describe('Dashboard View', () => {
  test.beforeEach(async ({ page }) => {
    await mockAuth(page)
    await mockLambdaSimple(page, { sessions: [] })
  })

  test('shows Portfolio Intelligence heading', async ({ page }) => {
    await page.goto('/e2e.html')
    await expect(page.getByRole('heading', { name: 'Portfolio Intelligence' })).toBeVisible()
  })

  test('shows metric cards', async ({ page }) => {
    await page.goto('/e2e.html')
    await expect(page.getByText('Monitored Projects')).toBeVisible()
    await expect(page.getByText('Data Sources')).toBeVisible()
  })

  test('shows quick question sections', async ({ page }) => {
    await page.goto('/e2e.html')
    await expect(page.getByRole('heading', { name: 'CI/CD Health' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Idea Pipeline' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Architecture' })).toBeVisible()
  })

  test('Start a Conversation button is visible', async ({ page }) => {
    await page.goto('/e2e.html')
    await expect(page.getByRole('button', { name: 'Start a Conversation' })).toBeVisible()
  })
})
