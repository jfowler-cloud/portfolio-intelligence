import { useState, useEffect, useCallback, createContext, useContext } from 'react'
import { Authenticator, useTheme, View, Text, Heading } from '@aws-amplify/ui-react'
import '@aws-amplify/ui-react/styles.css'
import '@cloudscape-design/global-styles/index.css'
import { applyMode, Mode } from '@cloudscape-design/global-styles'
import AppLayout from '@cloudscape-design/components/app-layout'
import TopNavigation from '@cloudscape-design/components/top-navigation'
import Flashbar, { FlashbarProps } from '@cloudscape-design/components/flashbar'
import { ChatInterface } from '@/components/ChatInterface'
import { SessionList } from '@/components/SessionList'
import { DashboardView } from '@/components/DashboardView'
import { AdminSources } from '@/components/AdminSources'

type ToastType = 'success' | 'error' | 'info' | 'warning'

/** Auth context to pass userId to child components. */
interface AuthContextType {
  userId: string
  isDarkMode: boolean
  toast: (type: ToastType, content: string) => void
}
export const AuthContext = createContext<AuthContextType>({ userId: '', isDarkMode: true, toast: () => {} })
export function useAuth() { return useContext(AuthContext) }

function AuthHeader() {
  const { tokens } = useTheme()
  return (
    <View textAlign="center" padding={tokens.space.large}>
      <Heading level={3} marginTop={tokens.space.small}>Portfolio Intelligence</Heading>
      <Text fontSize="small" color={tokens.colors.font.secondary}>
        Cross-project analytics for portfolio leadership
      </Text>
    </View>
  )
}

function AuthFooter() {
  const { tokens } = useTheme()
  return (
    <View textAlign="center" padding={tokens.space.large}>
      <Text fontSize="small" color={tokens.colors.font.secondary}>
        Secure authentication powered by AWS Cognito
      </Text>
    </View>
  )
}

type ViewType = 'chat' | 'dashboard' | 'admin'

export default function App() {
  const [currentView, setCurrentView] = useState<ViewType>('dashboard')
  const [navigationOpen, setNavigationOpen] = useState(true)
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null)
  const [darkMode, setDarkMode] = useState(() => {
    return localStorage.getItem('pi-darkMode') !== 'false'
  })
  const [toasts, setToasts] = useState<FlashbarProps.MessageDefinition[]>([])

  const toast = useCallback((type: ToastType, content: string) => {
    const id = `toast-${Date.now()}`
    setToasts(prev => [...prev, {
      type,
      content,
      id,
      dismissible: true,
      onDismiss: () => setToasts(prev => prev.filter(t => t.id !== id)),
    }])
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 5000)
  }, [])

  useEffect(() => {
    applyMode(darkMode ? Mode.Dark : Mode.Light)
    localStorage.setItem('pi-darkMode', String(darkMode))
    document.body.classList.toggle('pi-dark', darkMode)
    document.body.classList.toggle('pi-light', !darkMode)
  }, [darkMode])

  // Keyboard shortcuts
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
        e.preventDefault()
        const filter = document.querySelector<HTMLInputElement>('[data-testid="text-filter"], input[placeholder*="Filter"], input[placeholder*="Search"]')
        filter?.focus()
      }
      if (e.key === 'Escape') {
        const modal = document.querySelector('[class*="awsui_dialog"]')
        if (modal) {
          const dismiss = modal.querySelector<HTMLButtonElement>('[class*="dismiss"], [aria-label="Close"]')
          dismiss?.click()
        }
      }
    }
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [])

  const toggleTheme = () => {
    document.body.classList.add('theme-transitioning')
    setTimeout(() => document.body.classList.remove('theme-transitioning'), 300)
    setDarkMode(d => !d)
  }

  const handleStartChat = (sessionId?: string) => {
    setActiveSessionId(sessionId || null)
    setCurrentView('chat')
  }

  const renderContent = () => {
    switch (currentView) {
      case 'dashboard':
        return <DashboardView onStartChat={() => handleStartChat()} />
      case 'admin':
        return <AdminSources />
      case 'chat':
        return <ChatInterface sessionId={activeSessionId} />
      default:
        return <DashboardView onStartChat={() => handleStartChat()} />
    }
  }

  return (
    <Authenticator
      hideSignUp
      components={{ Header: AuthHeader, Footer: AuthFooter }}
      formFields={{
        signIn: {
          username: { placeholder: 'Enter your email', label: 'Email' },
          password: { placeholder: 'Enter your password', label: 'Password' },
        },
      }}
    >
      {({ signOut, user }) => {
        const userId = user?.signInDetails?.loginId ?? user?.username ?? ''
        return (
          <AuthContext.Provider value={{ userId, isDarkMode: darkMode, toast }}>
            {toasts.length > 0 && (
              <div className="toast-container">
                <Flashbar items={toasts} />
              </div>
            )}
            <div id="top-nav" style={{ position: 'sticky', top: 0, zIndex: 1002 }}>
              <TopNavigation
                identity={{ href: '/', title: 'Portfolio Intelligence' }}
                utilities={[
                  { type: 'button', text: 'Dashboard', onClick: () => setCurrentView('dashboard') },
                  { type: 'button', text: 'New Chat', onClick: () => handleStartChat() },
                  { type: 'button', text: 'Admin', onClick: () => setCurrentView('admin') },
                  { type: 'button', text: darkMode ? 'Light' : 'Dark', onClick: toggleTheme },
                  {
                    type: 'menu-dropdown',
                    text: user?.signInDetails?.loginId ?? 'Account',
                    iconName: 'user-profile',
                    items: [{ id: 'signout', text: 'Sign out' }],
                    onItemClick: ({ detail }) => { if (detail.id === 'signout') signOut?.() },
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
              ariaLabels={{
                navigation: 'Chat sessions',
                navigationClose: 'Close sessions',
                navigationToggle: 'Open sessions',
              }}
            />
          </AuthContext.Provider>
        )
      }}
    </Authenticator>
  )
}
