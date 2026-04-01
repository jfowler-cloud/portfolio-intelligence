import { describe, it, expect, vi, beforeEach } from 'vitest'

// Mock the AWS SDK Lambda client with a proper class
const mockSend = vi.fn()
const mockDestroy = vi.fn()

vi.mock('@aws-sdk/client-lambda', () => {
  return {
    LambdaClient: class MockLambdaClient {
      send = mockSend
      destroy = mockDestroy
    },
    InvokeCommand: class MockInvokeCommand {
      constructor(public input: unknown) {}
    },
  }
})

vi.mock('aws-amplify/auth', () => ({
  fetchAuthSession: vi.fn(() => Promise.resolve({
    credentials: { accessKeyId: 'test', secretAccessKey: 'test', sessionToken: 'test' },
  })),
}))

vi.mock('@/config/amplify', () => ({
  awsConfig: { region: 'us-east-1' },
  appConfig: {
    chatHandlerFn: 'pi-chat_handler',
    getSessionFn: 'pi-get_session',
    listSessionsFn: 'pi-list_sessions',
    triggerIngestionFn: 'pi-trigger_ingestion',
    getConfigFn: 'pi-get_config',
    updateConfigFn: 'pi-update_config',
  },
}))

import {
  sendChatMessage, getSession, listSessions,
  triggerIngestion, getConfig, updateConfig,
} from '@/utils/api'

beforeEach(() => {
  mockSend.mockReset()
  mockDestroy.mockReset()
})

function mockLambdaResponse(body: unknown) {
  mockSend.mockResolvedValueOnce({
    Payload: new TextEncoder().encode(JSON.stringify({ body: JSON.stringify(body) })),
  })
}

describe('sendChatMessage', () => {
  it('sends message and returns response', async () => {
    mockLambdaResponse({ sessionId: 's1', messageId: 'm1', content: 'Hello back' })

    const result = await sendChatMessage('user1', 's1', 'Hello')

    expect(result.sessionId).toBe('s1')
    expect(result.content).toBe('Hello back')
  })
})

describe('getSession', () => {
  it('returns session and messages', async () => {
    mockLambdaResponse({ session: { title: 'Test' }, messages: [{ role: 'user', content: 'hi' }] })

    const result = await getSession('user1', 's1')

    expect(result.session?.title).toBe('Test')
    expect(result.messages).toHaveLength(1)
  })
})

describe('listSessions', () => {
  it('returns sessions for user', async () => {
    mockLambdaResponse({ sessions: [{ sessionId: 's1', title: 'Chat 1' }] })

    const result = await listSessions('user1')

    expect(result.sessions).toHaveLength(1)
  })
})

describe('triggerIngestion', () => {
  it('returns success message', async () => {
    mockLambdaResponse({ message: 'Ingestion started' })

    const result = await triggerIngestion()

    expect(result.message).toBe('Ingestion started')
  })
})

describe('getConfig', () => {
  it('returns config and sources', async () => {
    mockLambdaResponse({ config: [{ configKey: 'k1' }], sources: [] })

    const result = await getConfig()

    expect(result.config).toHaveLength(1)
    expect(result.sources).toHaveLength(0)
  })
})

describe('updateConfig', () => {
  it('returns success message', async () => {
    mockLambdaResponse({ message: "Config 'key' updated" })

    const result = await updateConfig('key', 'val')

    expect(result.message).toContain('updated')
  })
})

describe('error handling', () => {
  it('throws on empty Payload', async () => {
    mockSend.mockResolvedValueOnce({ Payload: undefined })

    await expect(sendChatMessage('u', 's', 'hi')).rejects.toThrow('Empty response')
  })

  it('throws on Lambda function error', async () => {
    mockSend.mockResolvedValueOnce({
      Payload: new TextEncoder().encode(JSON.stringify({
        FunctionError: 'Unhandled',
        errorMessage: 'Something broke',
      })),
    })

    await expect(sendChatMessage('u', 's', 'hi')).rejects.toThrow('Something broke')
  })
})
