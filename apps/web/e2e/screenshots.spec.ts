import { test, expect } from '@playwright/test'
import { mockAuth, mockLambda } from './helpers'

const now = Math.floor(Date.now() / 1000)

test.describe('Screenshots', () => {
  test('dashboard', async ({ page }) => {
    await mockAuth(page)
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return {
        sessions: [
          { userId: 'u1', sessionId: 's1', title: 'Q4 savings report', createdAt: now, updatedAt: now },
          { userId: 'u1', sessionId: 's2', title: 'Test coverage trends', createdAt: now - 3600, updatedAt: now - 3600 },
        ],
      }
      return {}
    })
    await page.goto('/e2e.html')
    await page.waitForTimeout(1000)
    await page.screenshot({ path: 'docs/images/01_dashboard.png', fullPage: true })
  })

  test('chat', async ({ page }) => {
    await mockAuth(page)
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return { sessions: [] }
      return {}
    })
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'New Chat' }).click()
    await page.waitForTimeout(500)
    await page.screenshot({ path: 'docs/images/02_chat.png', fullPage: true })
  })

  test('admin sources', async ({ page }) => {
    await mockAuth(page)
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return { sessions: [] }
      if (fn.includes('get_config')) return {
        config: [
          { configKey: 'lastIngestedAt#psp', value: now - 3600 },
          { configKey: 'lastIngestedAt#idea-fairy', value: now - 7200 },
        ],
        sources: [
          { sourceId: 'psp', name: 'Project Status Portal', tables: [{ tableName: 'PSP-Projects' }, { tableName: 'PSP-TestRuns' }, { tableName: 'PSP-Findings' }] },
          { sourceId: 'idea-fairy', name: 'Idea Fairy', tables: [{ tableName: 'IF-Ideas' }, { tableName: 'IF-LeadershipContext' }] },
          { sourceId: 'project-planner-ai', name: 'Project Planner AI', tables: [{ tableName: 'project-planner-plans' }] },
        ],
      }
      return {}
    })
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'Admin' }).click()
    await page.waitForTimeout(500)
    await page.screenshot({ path: 'docs/images/03_admin.png', fullPage: true })
  })
})
