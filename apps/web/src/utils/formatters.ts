/** Formatting utilities — status colors, relative time, severity badges. */

/** Get Cloudscape status indicator type for a given status. */
export function getStatusType(status: string): 'success' | 'error' | 'warning' | 'info' | 'pending' | 'stopped' {
  const map: Record<string, 'success' | 'error' | 'warning' | 'info' | 'pending' | 'stopped'> = {
    COMPLETED: 'success',
    PASSED: 'success',
    RUNNING: 'pending',
    PENDING: 'pending',
    FAILED: 'error',
    ERROR: 'error',
    WARNING: 'warning',
    STOPPED: 'stopped',
  }
  return map[status?.toUpperCase()] || 'info'
}

/** Get severity badge color. */
export function getSeverityColor(severity: string): 'red' | 'blue' | 'grey' {
  const map: Record<string, 'red' | 'blue' | 'grey'> = {
    CRITICAL: 'red',
    HIGH: 'red',
    MEDIUM: 'blue',
    LOW: 'grey',
  }
  return map[severity?.toUpperCase()] || 'grey'
}

/** Format a Unix timestamp to relative time (e.g., "2 hours ago"). */
export function relativeTime(timestamp: number): string {
  const now = Math.floor(Date.now() / 1000)
  const diff = now - timestamp

  if (diff < 60) return 'Just now'
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`
  if (diff < 604800) return `${Math.floor(diff / 86400)}d ago`

  return new Date(timestamp * 1000).toLocaleDateString()
}

/** Format a Unix timestamp to a date string. */
export function formatDate(timestamp: number): string {
  return new Date(timestamp * 1000).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

/** Format a Unix timestamp to a date group label. */
export function getDateGroup(timestamp: number): string {
  const now = new Date()
  const date = new Date(timestamp * 1000)
  const diffDays = Math.floor((now.getTime() - date.getTime()) / 86400000)

  if (diffDays === 0) return 'Today'
  if (diffDays === 1) return 'Yesterday'
  if (diffDays < 7) return 'This week'
  if (diffDays < 30) return 'This month'
  return date.toLocaleDateString('en-US', { month: 'long', year: 'numeric' })
}
