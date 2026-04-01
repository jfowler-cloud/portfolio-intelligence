import { describe, it, expect } from 'vitest'
import { parseChartConfig, isChartOutput, isTableOutput, isDiagramOutput, isMetricOutput } from '@/utils/charts'
import type { OutputData } from '@/types'

describe('parseChartConfig', () => {
  it('parses valid chart output', () => {
    const output: OutputData = {
      type: 'chart',
      chartType: 'bar',
      title: 'Test Chart',
      data: [{ name: 'A', value: 10 }],
      xKey: 'name',
      yKeys: ['value'],
      colors: ['#ff0000'],
    }

    const config = parseChartConfig(output)

    expect(config).not.toBeNull()
    expect(config!.chartType).toBe('bar')
    expect(config!.title).toBe('Test Chart')
    expect(config!.data).toHaveLength(1)
  })

  it('returns null for non-chart output', () => {
    const output: OutputData = { type: 'table' }
    expect(parseChartConfig(output)).toBeNull()
  })

  it('uses defaults for missing fields', () => {
    const output: OutputData = { type: 'chart', data: [{ x: 1 }] }
    const config = parseChartConfig(output)

    expect(config!.chartType).toBe('bar')
    expect(config!.xKey).toBe('name')
  })
})

describe('type checkers', () => {
  it('identifies chart output', () => {
    expect(isChartOutput({ type: 'chart' })).toBe(true)
    expect(isChartOutput({ type: 'table' })).toBe(false)
  })

  it('identifies table output', () => {
    expect(isTableOutput({ type: 'table' })).toBe(true)
  })

  it('identifies diagram output', () => {
    expect(isDiagramOutput({ type: 'diagram' })).toBe(true)
  })

  it('identifies metric output', () => {
    expect(isMetricOutput({ type: 'metric' })).toBe(true)
  })

  it('handles undefined', () => {
    expect(isChartOutput(undefined)).toBe(false)
    expect(isTableOutput(undefined)).toBe(false)
  })
})
