/** Side navigation with date-grouped past sessions. */

import { useState, useEffect } from 'react'
import SideNavigation, { SideNavigationProps } from '@cloudscape-design/components/side-navigation'
import { listSessions } from '@/utils/api'
import { getDateGroup } from '@/utils/formatters'
import { useAuth } from '@/App'
import type { ChatSession } from '@/types'

/** Ordered date group labels for consistent display. */
const DATE_GROUP_ORDER = ['Today', 'Yesterday', 'This week', 'This month']

interface SessionListProps {
  onSelectSession: (sessionId: string) => void
  onNewChat: () => void
  activeSessionId: string | null
}

export function SessionList({ onSelectSession, onNewChat, activeSessionId }: SessionListProps) {
  const [sessions, setSessions] = useState<ChatSession[]>([])
  const { userId } = useAuth()

  useEffect(() => {
    if (!userId) return
    listSessions(userId).then(({ sessions: s }) => {
      setSessions(s || [])
    }).catch((err) => {
      console.error('Failed to load sessions:', err)
    })
  }, [userId])

  // Reload when a new session is created (activeSessionId changes)
  useEffect(() => {
    if (!userId || !activeSessionId) return
    listSessions(userId).then(({ sessions: s }) => {
      setSessions(s || [])
    }).catch((err) => console.error('Failed to reload sessions:', err))
  }, [userId, activeSessionId])

  // Group sessions by date, preserving order
  const grouped: Record<string, ChatSession[]> = {}
  for (const session of sessions) {
    const group = getDateGroup(session.updatedAt || session.createdAt)
    if (!grouped[group]) grouped[group] = []
    grouped[group].push(session)
  }

  const navItems: SideNavigationProps.Item[] = [
    { type: 'link', text: 'New Chat', href: '#new' },
    { type: 'divider' },
  ]

  // Add groups in defined order first, then any remaining
  const orderedGroups = [
    ...DATE_GROUP_ORDER.filter(g => grouped[g]),
    ...Object.keys(grouped).filter(g => !DATE_GROUP_ORDER.includes(g)),
  ]

  for (const group of orderedGroups) {
    const groupSessions = grouped[group]
    if (!groupSessions) continue
    navItems.push({
      type: 'section',
      text: group,
      items: groupSessions.map(s => ({
        type: 'link' as const,
        text: s.title || 'Untitled',
        href: `#session/${s.sessionId}`,
      })),
    })
  }

  return (
    <SideNavigation
      header={{ text: 'Sessions', href: '#' }}
      activeHref={activeSessionId ? `#session/${activeSessionId}` : '#new'}
      onFollow={(e) => {
        e.preventDefault()
        const href = e.detail.href
        if (href === '#new') {
          onNewChat()
        } else if (href.startsWith('#session/')) {
          onSelectSession(href.replace('#session/', ''))
        }
      }}
      items={navItems}
    />
  )
}
