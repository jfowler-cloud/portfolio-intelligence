import { test, expect } from '@playwright/test'
import { mockAuth, mockLambda, mockLambdaSimple } from './helpers'

test.describe('Admin Sources', () => {
  test.beforeEach(async ({ page }) => {
    await mockAuth(page)
  })

  test('shows Data Sources heading', async ({ page }) => {
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return { sessions: [] }
      if (fn.includes('get_config')) return {
        config: [],
        sources: [
          { sourceId: 'psp', name: 'Project Status Portal', tables: [{ tableName: 'PSP-Projects' }] },
          { sourceId: 'idea-fairy', name: 'Idea Fairy', tables: [{ tableName: 'IF-Ideas' }] },
        ],
      }
      return {}
    })
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'Admin' }).click()
    await expect(page.getByRole('heading', { name: 'Data Sources' })).toBeVisible()
  })

  test('shows Configured Sources heading in admin', async ({ page }) => {
    await mockLambdaSimple(page, { config: [], sources: [] })
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'Admin' }).click()
    await page.waitForTimeout(500)
    await expect(page.getByRole('heading', { name: 'Configured Sources' })).toBeVisible()
  })

  test('shows Trigger Ingestion button', async ({ page }) => {
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return { sessions: [] }
      if (fn.includes('get_config')) return { config: [], sources: [] }
      return {}
    })
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'Admin' }).click()
    await expect(page.getByRole('button', { name: 'Trigger Ingestion' })).toBeVisible()
  })

  test('shows empty state when no sources', async ({ page }) => {
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return { sessions: [] }
      if (fn.includes('get_config')) return { config: [], sources: [] }
      return {}
    })
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'Admin' }).click()
    await expect(page.getByText('No sources configured')).toBeVisible()
  })
})
