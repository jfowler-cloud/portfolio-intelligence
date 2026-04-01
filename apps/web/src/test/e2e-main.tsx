/**
 * E2E test entry point — bypasses Cognito auth.
 * Renders the app directly with a mock user context.
 */
import React, { useState } from 'react'
import ReactDOM from 'react-dom/client'
import { Amplify } from 'aws-amplify'
import '@aws-amplify/ui-react/styles.css'
import '@cloudscape-design/global-styles/index.css'
import { amplifyConfig } from '../config/amplify'
import { applyMode, Mode } from '@cloudscape-design/global-styles'
import AppLayout from '@cloudscape-design/components/app-layout'
import TopNavigation from '@cloudscape-design/components/top-navigation'
import { AuthContext } from '../App'
import { ChatInterface } from '../components/ChatInterface'
import { SessionList } from '../components/SessionList'
import { DashboardView } from '../components/DashboardView'
import { AdminSources } from '../components/AdminSources'
import '../index.css'

Amplify.configure(amplifyConfig)
applyMode(Mode.Dark)

declare global {
  interface Window {
    __E2E_USER__?: { userId: string; email: string; groups: string[] }
  }
}

type ViewType = 'chat' | 'dashboard' | 'admin'

function E2EApp() {
  const e2eUser = window.__E2E_USER__ ?? { userId: 'e2e-user-1', email: 'e2e@test.com', groups: ['leadership'] }
  const [currentView, setCurrentView] = useState<ViewType>('dashboard')
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null)
  const [navigationOpen, setNavigationOpen] = useState(true)

  const handleStartChat = (sessionId?: string) => {
    setActiveSessionId(sessionId || null)
    setCurrentView('chat')
  }

  const renderContent = () => {
    switch (currentView) {
      case 'dashboard': return <DashboardView onStartChat={() => handleStartChat()} />
      case 'admin': return <AdminSources />
      case 'chat': return <ChatInterface sessionId={activeSessionId} />
      default: return <DashboardView onStartChat={() => handleStartChat()} />
    }
  }

  return (
    <AuthContext.Provider value={{ userId: e2eUser.userId, isDarkMode: true }}>
      <div id="top-nav" style={{ position: 'sticky', top: 0, zIndex: 1002 }}>
        <TopNavigation
          identity={{ href: '/', title: 'Portfolio Intelligence' }}
          utilities={[
            { type: 'button', text: 'Dashboard', onClick: () => setCurrentView('dashboard') },
            { type: 'button', text: 'New Chat', onClick: () => handleStartChat() },
            { type: 'button', text: 'Admin', onClick: () => setCurrentView('admin') },
            { type: 'button', text: 'Dark', onClick: () => {} },
            {
              type: 'menu-dropdown',
              text: e2eUser.email,
              iconName: 'user-profile',
              items: [{ id: 'signout', text: 'Sign out' }],
              onItemClick: () => {},
            },
          ]}
        />
      </div>
      <AppLayout
        headerSelector="#top-nav"
        navigation={
          <SessionList
            onSelectSession={(id) => handleStartChat(id)}
            onNewChat={() => handleStartChat()}
            activeSessionId={activeSessionId}
          />
        }
        navigationOpen={navigationOpen}
        onNavigationChange={({ detail }) => setNavigationOpen(detail.open)}
        navigationWidth={280}
        toolsHide
        content={renderContent()}
      />
    </AuthContext.Provider>
  )
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <E2EApp />
  </React.StrictMode>
)
