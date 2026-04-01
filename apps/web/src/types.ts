/** Shared TypeScript types for Portfolio Intelligence. */

export interface ChatMessage {
  sessionId: string
  messageId: string
  role: 'user' | 'assistant'
  content: string
  createdAt: number
  outputData?: OutputData
}

export interface OutputData {
  type: 'chart' | 'table' | 'diagram' | 'metric'
  chartType?: 'bar' | 'line' | 'pie' | 'area'
  title?: string
  data?: Record<string, unknown>[]
  xKey?: string
  yKeys?: string[]
  colors?: string[]
  columns?: TableColumn[]
  mermaidCode?: string
  value?: number | string
  label?: string
}

export interface TableColumn {
  id: string
  header: string
  sortingField?: string
}

export interface ChatSession {
  userId: string
  sessionId: string
  title: string
  createdAt: number
  updatedAt: number
}

export interface DataSource {
  sourceId: string
  name: string
  tables: SourceTable[]
  lastIngestedAt?: number
  documentsCount?: number
}

export interface SourceTable {
  tableName: string
  fields: string[]
  timeField?: string
  singleton?: boolean
}

export interface IngestionRun {
  runId: string
  sourceId: string
  sourceName: string
  documentsIngested: number
  duration: string
  status: string
  createdAt: number
}
