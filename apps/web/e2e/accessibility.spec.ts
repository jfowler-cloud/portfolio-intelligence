import { test, expect } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { mockAuth, mockLambdaSimple } from './helpers'

test.describe('Accessibility', () => {
  test.beforeEach(async ({ page }) => {
    await mockAuth(page)
    await mockLambdaSimple(page, { sessions: [] })
  })

  test('dashboard has no critical accessibility violations', async ({ page }) => {
    await page.goto('/e2e.html')
    const results = await new AxeBuilder({ page })
      .disableRules(['color-contrast', 'button-name', 'list']) // Cloudscape internal buttons lack aria-labels
      .analyze()

    const critical = results.violations.filter(v => v.impact === 'critical')
    expect(critical).toHaveLength(0)
  })

  test('chat view has no critical accessibility violations', async ({ page }) => {
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'New Chat' }).click()
    await page.waitForTimeout(500)

    const results = await new AxeBuilder({ page })
      .disableRules(['color-contrast', 'button-name', 'list'])
      .analyze()

    const critical = results.violations.filter(v => v.impact === 'critical')
    expect(critical).toHaveLength(0)
  })

  test('chat input has aria label', async ({ page }) => {
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'New Chat' }).click()
    const textarea = page.getByLabel('Chat message input')
    await expect(textarea).toBeVisible()
  })

  test('send button has text', async ({ page }) => {
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'New Chat' }).click()
    await expect(page.getByRole('button', { name: 'Send' })).toBeVisible()
  })
})
