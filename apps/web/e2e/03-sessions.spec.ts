import { test, expect } from '@playwright/test'
import { mockAuth, mockLambda, mockLambdaSimple } from './helpers'

const now = Math.floor(Date.now() / 1000)

test.describe('Session List', () => {
  test('shows New Chat link', async ({ page }) => {
    await mockAuth(page)
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return { sessions: [] }
      return {}
    })
    await page.goto('/e2e.html')
    await expect(page.getByRole('link', { name: 'New Chat' })).toBeVisible()
  })

  test('sessions section header is visible', async ({ page }) => {
    await mockAuth(page)
    await mockLambdaSimple(page, { sessions: [] })
    await page.goto('/e2e.html')
    await expect(page.getByText('Sessions')).toBeVisible()
  })
})
