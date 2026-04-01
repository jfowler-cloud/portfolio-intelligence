import { test, expect } from '@playwright/test'
import { mockAuth, mockLambda } from './helpers'

test.describe('Chat Interface', () => {
  test.beforeEach(async ({ page }) => {
    await mockAuth(page)
  })

  test('shows welcome message on new chat', async ({ page }) => {
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return { sessions: [] }
      return {}
    })
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'New Chat' }).click()
    await expect(page.getByText('Ask questions about your portfolio projects.')).toBeVisible()
  })

  test('shows suggested questions', async ({ page }) => {
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return { sessions: [] }
      return {}
    })
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'New Chat' }).click()
    await expect(page.getByText('What is the average test coverage')).toBeVisible()
    await expect(page.getByText('How many ideas were implemented')).toBeVisible()
  })

  test('send button is disabled when input is empty', async ({ page }) => {
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return { sessions: [] }
      return {}
    })
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'New Chat' }).click()
    const sendButton = page.getByRole('button', { name: 'Send' })
    await expect(sendButton).toBeDisabled()
  })

  test('chat input accepts text', async ({ page }) => {
    await mockLambda(page, (fn) => {
      if (fn.includes('list_sessions')) return { sessions: [] }
      if (fn.includes('chat_handler')) return {
        sessionId: 's1',
        messageId: 'm1',
        content: 'Test coverage is 95% across all projects.',
      }
      return {}
    })
    await page.goto('/e2e.html')
    await page.getByRole('button', { name: 'New Chat' }).click()

    const textarea = page.getByPlaceholder('Ask a question')
    await textarea.fill('What is the test coverage?')
    const sendButton = page.getByRole('button', { name: 'Send' })
    await expect(sendButton).toBeEnabled()
  })
})
