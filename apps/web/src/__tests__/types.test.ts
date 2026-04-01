import { describe, it, expect } from 'vitest'
import type { ChatMessage, OutputData, ChatSession, DataSource, IngestionRun } from '@/types'

describe('Type definitions', () => {
  it('ChatMessage has required fields', () => {
    const msg: ChatMessage = {
      sessionId: 's1',
      messageId: 'm1',
      role: 'user',
      content: 'Hello',
      createdAt: 1000,
    }
    expect(msg.role).toBe('user')
    expect(msg.outputData).toBeUndefined()
  })

  it('ChatMessage supports outputData', () => {
    const msg: ChatMessage = {
      sessionId: 's1',
      messageId: 'm1',
      role: 'assistant',
      content: 'Chart',
      createdAt: 1000,
      outputData: { type: 'chart', chartType: 'bar', title: 'Test' },
    }
    expect(msg.outputData?.type).toBe('chart')
  })

  it('OutputData supports all types', () => {
    const chart: OutputData = { type: 'chart', chartType: 'bar' }
    const table: OutputData = { type: 'table', columns: [{ id: 'a', header: 'A' }] }
    const diagram: OutputData = { type: 'diagram', mermaidCode: 'graph LR' }
    const metric: OutputData = { type: 'metric', value: 42, label: 'Count' }

    expect(chart.type).toBe('chart')
    expect(table.columns).toHaveLength(1)
    expect(diagram.mermaidCode).toBeTruthy()
    expect(metric.value).toBe(42)
  })

  it('ChatSession has required fields', () => {
    const session: ChatSession = {
      userId: 'u1',
      sessionId: 's1',
      title: 'Test',
      createdAt: 1000,
      updatedAt: 2000,
    }
    expect(session.title).toBe('Test')
  })

  it('DataSource has tables array', () => {
    const source: DataSource = {
      sourceId: 'psp',
      name: 'PSP',
      tables: [{ tableName: 'PSP-Projects', fields: ['projectId'] }],
    }
    expect(source.tables).toHaveLength(1)
  })

  it('IngestionRun has required fields', () => {
    const run: IngestionRun = {
      runId: 'r1',
      sourceId: 'psp',
      sourceName: 'PSP',
      documentsIngested: 42,
      duration: '1.5',
      status: 'COMPLETED',
      createdAt: 1000,
    }
    expect(run.status).toBe('COMPLETED')
  })
})
