import { describe, it, expect } from 'vitest'
import { getStatusType, getSeverityColor, relativeTime, formatDate, getDateGroup } from '@/utils/formatters'

describe('getStatusType', () => {
  it('returns success for COMPLETED', () => {
    expect(getStatusType('COMPLETED')).toBe('success')
  })

  it('returns error for FAILED', () => {
    expect(getStatusType('FAILED')).toBe('error')
  })

  it('returns pending for RUNNING', () => {
    expect(getStatusType('RUNNING')).toBe('pending')
  })

  it('returns info for unknown status', () => {
    expect(getStatusType('UNKNOWN')).toBe('info')
  })

  it('handles case insensitivity', () => {
    expect(getStatusType('passed')).toBe('success')
  })
})

describe('getSeverityColor', () => {
  it('returns red for CRITICAL', () => {
    expect(getSeverityColor('CRITICAL')).toBe('red')
  })

  it('returns blue for MEDIUM', () => {
    expect(getSeverityColor('MEDIUM')).toBe('blue')
  })

  it('returns grey for LOW', () => {
    expect(getSeverityColor('LOW')).toBe('grey')
  })

  it('returns grey for unknown', () => {
    expect(getSeverityColor('UNKNOWN')).toBe('grey')
  })
})

describe('relativeTime', () => {
  it('returns "Just now" for recent timestamps', () => {
    const now = Math.floor(Date.now() / 1000)
    expect(relativeTime(now)).toBe('Just now')
  })

  it('returns minutes ago', () => {
    const fiveMinAgo = Math.floor(Date.now() / 1000) - 300
    expect(relativeTime(fiveMinAgo)).toBe('5m ago')
  })

  it('returns hours ago', () => {
    const twoHoursAgo = Math.floor(Date.now() / 1000) - 7200
    expect(relativeTime(twoHoursAgo)).toBe('2h ago')
  })
})

describe('formatDate', () => {
  it('formats timestamp to readable date', () => {
    const result = formatDate(1700000000)
    expect(result).toContain('2023')
  })
})

describe('getDateGroup', () => {
  it('returns "Today" for today', () => {
    const now = Math.floor(Date.now() / 1000)
    expect(getDateGroup(now)).toBe('Today')
  })

  it('returns "Yesterday" for yesterday', () => {
    const yesterday = Math.floor(Date.now() / 1000) - 86400
    expect(getDateGroup(yesterday)).toBe('Yesterday')
  })
})
