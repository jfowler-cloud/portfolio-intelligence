/** Recharts config builders from agent output data. */

import type { OutputData } from '@/types'

export interface ChartConfig {
  chartType: 'bar' | 'line' | 'pie' | 'area'
  title: string
  data: Record<string, unknown>[]
  xKey: string
  yKeys: string[]
  colors: string[]
}

const DEFAULT_COLORS = ['#e8001c', '#0073bb', '#037f0c', '#f89256', '#7d2105', '#00a1c9']

/** Parse output data into a ChartConfig. */
export function parseChartConfig(output: OutputData): ChartConfig | null {
  if (output.type !== 'chart') return null

  return {
    chartType: output.chartType || 'bar',
    title: output.title || '',
    data: (output.data || []) as Record<string, unknown>[],
    xKey: output.xKey || 'name',
    yKeys: output.yKeys || ['value'],
    colors: output.colors || DEFAULT_COLORS,
  }
}

/** Check if output data contains a chart. */
export function isChartOutput(output: OutputData | undefined): boolean {
  return output?.type === 'chart'
}

/** Check if output data contains a table. */
export function isTableOutput(output: OutputData | undefined): boolean {
  return output?.type === 'table'
}

/** Check if output data contains a diagram. */
export function isDiagramOutput(output: OutputData | undefined): boolean {
  return output?.type === 'diagram'
}

/** Check if output data contains a metric. */
export function isMetricOutput(output: OutputData | undefined): boolean {
  return output?.type === 'metric'
}
