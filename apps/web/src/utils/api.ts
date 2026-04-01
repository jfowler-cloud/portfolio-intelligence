/** AWS SDK calls via Cognito identity pool credentials. */

import { LambdaClient, InvokeCommand } from '@aws-sdk/client-lambda'
import { fetchAuthSession } from 'aws-amplify/auth'
import { awsConfig, appConfig } from '@/config/amplify'
import type { ChatMessage, ChatSession } from '@/types'

let _client: LambdaClient | null = null
let _clientExpiry = 0

/** Get or reuse a LambdaClient. Credentials refresh every 50 minutes. */
async function getLambdaClient(): Promise<LambdaClient> {
  const now = Date.now()
  if (_client && now < _clientExpiry) return _client

  if (_client) _client.destroy()

  const session = await fetchAuthSession()
  _client = new LambdaClient({
    region: awsConfig.region,
    credentials: session.credentials,
  })
  _clientExpiry = now + 50 * 60 * 1000 // refresh 10min before typical 1h expiry
  return _client
}

async function invokeLambda(functionName: string, payload: Record<string, unknown>): Promise<unknown> {
  const client = await getLambdaClient()
  const response = await client.send(new InvokeCommand({
    FunctionName: functionName,
    Payload: new TextEncoder().encode(JSON.stringify(payload)),
  }))
  if (!response.Payload) {
    throw new Error(`Empty response from ${functionName}`)
  }
  const raw = JSON.parse(new TextDecoder().decode(response.Payload))
  if (raw.FunctionError) {
    throw new Error(raw.errorMessage || `Lambda error in ${functionName}`)
  }
  const body = typeof raw.body === 'string' ? JSON.parse(raw.body) : raw
  return body
}

/** Send a chat message and get the response. */
export async function sendChatMessage(
  userId: string,
  sessionId: string | null,
  message: string,
): Promise<{ sessionId: string; messageId: string; content: string; outputData?: unknown }> {
  const result = await invokeLambda(appConfig.chatHandlerFn, {
    userId,
    sessionId,
    message,
  })
  return result as { sessionId: string; messageId: string; content: string; outputData?: unknown }
}

/** Get a chat session with all messages. */
export async function getSession(
  userId: string,
  sessionId: string,
): Promise<{ session: ChatSession | null; messages: ChatMessage[] }> {
  const result = await invokeLambda(appConfig.getSessionFn, { userId, sessionId })
  return result as { session: ChatSession | null; messages: ChatMessage[] }
}

/** List all sessions for a user. */
export async function listSessions(userId: string): Promise<{ sessions: ChatSession[] }> {
  const result = await invokeLambda(appConfig.listSessionsFn, { userId })
  return result as { sessions: ChatSession[] }
}

/** Delete a chat session and its messages. */
export async function deleteSession(
  userId: string,
  sessionId: string,
): Promise<{ message: string }> {
  const result = await invokeLambda(appConfig.getSessionFn, { userId, sessionId, action: 'delete' })
  return result as { message: string }
}

/** Trigger manual ingestion (admin). */
export async function triggerIngestion(): Promise<{ message: string }> {
  const result = await invokeLambda(appConfig.triggerIngestionFn, { manual: true })
  return result as { message: string }
}

/** Get config and sources. */
export async function getConfig(): Promise<{ config: unknown[]; sources: unknown[] }> {
  const result = await invokeLambda(appConfig.getConfigFn, {})
  return result as { config: unknown[]; sources: unknown[] }
}

/** Update a config value. */
export async function updateConfig(configKey: string, value: unknown): Promise<{ message: string }> {
  const result = await invokeLambda(appConfig.updateConfigFn, { configKey, value })
  return result as { message: string }
}
