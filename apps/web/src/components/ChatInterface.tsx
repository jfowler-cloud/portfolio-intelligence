/** Chat interface — chat bubbles, input, send. */

import { useState, useRef, useEffect } from 'react'
import Container from '@cloudscape-design/components/container'
import Header from '@cloudscape-design/components/header'
import SpaceBetween from '@cloudscape-design/components/space-between'
import Box from '@cloudscape-design/components/box'
import Button from '@cloudscape-design/components/button'
import Textarea from '@cloudscape-design/components/textarea'
import Spinner from '@cloudscape-design/components/spinner'
import Icon from '@cloudscape-design/components/icon'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { OutputPanel } from './OutputPanel'
import { sendChatMessage, getSession } from '@/utils/api'
import { useAuth } from '@/App'
import type { ChatMessage, OutputData } from '@/types'

function ChatBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === 'user'
  const { isDarkMode } = useAuth()

  return (
    <div
      role="listitem"
      aria-label={`${isUser ? 'You' : 'Assistant'}: ${message.content.slice(0, 80)}`}
      style={{ display: 'flex', justifyContent: isUser ? 'flex-end' : 'flex-start', marginBottom: '12px' }}
    >
      <div
        style={{
          maxWidth: '85%',
          padding: '12px 16px',
          borderRadius: '12px',
          backgroundColor: isUser ? '#e8001c' : isDarkMode ? '#1e2228' : '#f2f3f3',
          color: isUser ? '#ffffff' : isDarkMode ? '#e8eaed' : '#000716',
        }}
      >
        {isUser ? (
          <SpaceBetween direction="horizontal" size="xs">
            <Box variant="p">{message.content}</Box>
            <Icon name="user-profile" />
          </SpaceBetween>
        ) : (
          <>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '6px' }}>
              <Icon name="contact" />
              <Box variant="small" fontWeight="bold" color="text-body-secondary">Assistant</Box>
            </div>
            <div className="chat-markdown"><Markdown remarkPlugins={[remarkGfm]}>{message.content}</Markdown></div>
          </>
        )}
        {message.outputData && <OutputPanel output={message.outputData} />}
      </div>
    </div>
  )
}

function LoadingBubble() {
  const { isDarkMode } = useAuth()
  return (
    <div role="listitem" aria-label="Assistant is thinking" style={{ display: 'flex', justifyContent: 'flex-start', marginBottom: '12px' }}>
      <div style={{ padding: '12px 16px', borderRadius: '12px', backgroundColor: isDarkMode ? '#1e2228' : '#f2f3f3' }}>
        <SpaceBetween direction="horizontal" size="xs">
          <Icon name="contact" />
          <Spinner size="normal" />
          <Box variant="small" color="text-body-secondary">Thinking...</Box>
        </SpaceBetween>
      </div>
    </div>
  )
}

function WelcomeMessage() {
  return (
    <Box textAlign="center" padding={{ vertical: 'xl' }}>
      <SpaceBetween size="m">
        <Box variant="h2">Portfolio Intelligence</Box>
        <Box variant="p" color="text-body-secondary">
          Ask questions about your portfolio projects. I can analyze data from PSP, Idea Fairy, Project Planner AI, and more.
        </Box>
        <SpaceBetween size="xs">
          <Box variant="small" fontWeight="bold">Try:</Box>
          <Box variant="small" color="text-body-secondary">&quot;Show me test coverage across all projects as a bar chart&quot;</Box>
          <Box variant="small" color="text-body-secondary">&quot;Create a pie chart of findings by severity&quot;</Box>
          <Box variant="small" color="text-body-secondary">&quot;What is the architecture of Scaffold AI?&quot;</Box>
          <Box variant="small" color="text-body-secondary">&quot;What tech stack does each project use?&quot;</Box>
          <Box variant="small" color="text-body-secondary">&quot;Show me critical findings from the past week&quot;</Box>
        </SpaceBetween>
      </SpaceBetween>
    </Box>
  )
}

interface ChatInterfaceProps {
  sessionId: string | null
}

export function ChatInterface({ sessionId: initialSessionId }: ChatInterfaceProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [sessionId, setSessionId] = useState(initialSessionId)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const { userId, isDarkMode } = useAuth()

  // Load existing session messages
  useEffect(() => {
    if (initialSessionId && userId) {
      setSessionId(initialSessionId)
      getSession(userId, initialSessionId).then(({ messages: msgs }) => {
        setMessages(msgs || [])
      }).catch((err) => {
        console.error('Failed to load session:', err)
      })
    } else {
      setMessages([])
      setSessionId(null)
    }
  }, [initialSessionId, userId])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSubmit = async () => {
    if (!input.trim() || isLoading) return

    const userMsg: ChatMessage = {
      sessionId: sessionId || '',
      messageId: `user-${Date.now()}`,
      role: 'user',
      content: input,
      createdAt: Math.floor(Date.now() / 1000),
    }

    setMessages(prev => [...prev, userMsg])
    const currentInput = input
    setInput('')
    setIsLoading(true)

    try {
      const result = await sendChatMessage(userId, sessionId, currentInput)

      if (result.sessionId && !sessionId) {
        setSessionId(result.sessionId)
      }

      const assistantMsg: ChatMessage = {
        sessionId: result.sessionId || sessionId || '',
        messageId: result.messageId,
        role: 'assistant',
        content: result.content,
        createdAt: Math.floor(Date.now() / 1000),
        outputData: result.outputData as OutputData | undefined,
      }

      setMessages(prev => [...prev, assistantMsg])
    } catch (error) {
      console.error('Chat error:', error)
      const errorMsg: ChatMessage = {
        sessionId: sessionId || '',
        messageId: `error-${Date.now()}`,
        role: 'assistant',
        content: 'Sorry, I encountered an error. Please try again.',
        createdAt: Math.floor(Date.now() / 1000),
      }
      setMessages(prev => [...prev, errorMsg])
    } finally {
      setIsLoading(false)
    }
  }

  const handleKeyDown = (e: CustomEvent) => {
    const detail = (e as unknown as { detail: { key: string; shiftKey: boolean } }).detail
    if (detail?.key === 'Enter' && !detail?.shiftKey) {
      e.preventDefault()
      handleSubmit()
    }
  }

  return (
    <Container
      header={
        <Header variant="h2" description="Ask questions about your portfolio">
          <SpaceBetween direction="horizontal" size="xs">
            <Icon name="gen-ai" />
            <span>Chat</span>
          </SpaceBetween>
        </Header>
      }
    >
      <div style={{ display: 'flex', flexDirection: 'column', minHeight: 'calc(100vh - 200px)' }}>
        {/* Messages area */}
        <div role={messages.length > 0 ? 'list' : undefined} aria-label={messages.length > 0 ? 'Chat messages' : undefined} style={{ flex: 1, overflowY: 'auto', padding: '16px 0', minHeight: 0 }}>
          {messages.length === 0 && <WelcomeMessage />}
          {messages.map((message) => (
            <ChatBubble key={message.messageId} message={message} />
          ))}
          {isLoading && <LoadingBubble />}
          <div ref={messagesEndRef} />
        </div>

        {/* Input area */}
        <div style={{ borderTop: `1px solid ${isDarkMode ? '#414d5c' : '#e9ebed'}`, paddingTop: '16px' }}>
          <SpaceBetween size="s">
            <Textarea
              value={input}
              onChange={({ detail }) => setInput(detail.value)}
              onKeyDown={handleKeyDown as unknown as (e: CustomEvent) => void}
              placeholder="Ask a question about your portfolio..."
              rows={3}
              disabled={isLoading}
              ariaLabel="Chat message input"
            />
            <Box float="right">
              <Button
                variant="primary"
                onClick={handleSubmit}
                disabled={isLoading || !input.trim()}
                loading={isLoading}
                iconName="send"
                iconAlign="right"
              >
                Send
              </Button>
            </Box>
          </SpaceBetween>
        </div>
      </div>
    </Container>
  )
}
