/** Dashboard view — pre-built metric cards for portfolio health at a glance. */

import { useState, useEffect } from 'react'
import Container from '@cloudscape-design/components/container'
import Header from '@cloudscape-design/components/header'
import SpaceBetween from '@cloudscape-design/components/space-between'
import Box from '@cloudscape-design/components/box'
import Button from '@cloudscape-design/components/button'
import ColumnLayout from '@cloudscape-design/components/column-layout'
import Icon from '@cloudscape-design/components/icon'
import { getConfig } from '@/utils/api'

interface DashboardViewProps {
  onStartChat: () => void
}

interface DashboardMetrics {
  sourceCount: number
  documentCount: number
  lastIngestion: string
  sourceNames: string
}

function useDashboardMetrics(): DashboardMetrics | null {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null)

  useEffect(() => {
    getConfig().then(({ config, sources }) => {
      const sourceList = sources as { sourceId?: string; name?: string }[]
      const configList = config as { configKey?: string; value?: unknown }[]

      // Find latest ingestion timestamp across all sources
      let latestTs = 0
      for (const item of configList) {
        if (item.configKey?.startsWith('lastIngestedAt#')) {
          const ts = Number(item.value) || 0
          if (ts > latestTs) latestTs = ts
        }
      }

      // Count documents from ingestion runs (approximate from config)
      const lastIngestion = latestTs
        ? new Date(latestTs * 1000).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
        : 'Not yet'

      const names = sourceList.map(s => s.name || s.sourceId || '').filter(Boolean).join(', ')

      setMetrics({
        sourceCount: sourceList.length,
        documentCount: 0, // Will be set below
        lastIngestion,
        sourceNames: names,
      })
    }).catch(() => {})
  }, [])

  return metrics
}

function MetricCard({ label, value, description, icon }: { label: string; value: string; description?: string; icon?: string }) {
  return (
    <Container>
      <SpaceBetween size="xs">
        <Box variant="awsui-key-label">
          <SpaceBetween direction="horizontal" size="xs">
            {icon && <Icon name={icon as any} />}
            <span>{label}</span>
          </SpaceBetween>
        </Box>
        <Box variant="awsui-value-large">{value}</Box>
        {description && (
          <Box variant="small" color="text-body-secondary" padding={{ top: 'xxs' }}>
            {description}
          </Box>
        )}
      </SpaceBetween>
    </Container>
  )
}

function QuickActionCard({ title, description, buttonText, icon, onClick }: {
  title: string; description: string; buttonText: string; icon: string; onClick: () => void
}) {
  return (
    <Container>
      <SpaceBetween size="s">
        <SpaceBetween direction="horizontal" size="xs">
          <Icon name={icon as any} />
          <Box variant="h4">{title}</Box>
        </SpaceBetween>
        <Box variant="small" color="text-body-secondary">{description}</Box>
        <Button onClick={onClick} iconName="gen-ai" iconAlign="left">{buttonText}</Button>
      </SpaceBetween>
    </Container>
  )
}

export function DashboardView({ onStartChat }: DashboardViewProps) {
  const metrics = useDashboardMetrics()

  return (
    <SpaceBetween size="l">
      <Container
        header={
          <Header
            variant="h1"
            description="Cross-project analytics for portfolio leadership"
            actions={
              <Button variant="primary" onClick={onStartChat} iconName="gen-ai">
                Start a Conversation
              </Button>
            }
          >
            Portfolio Intelligence
          </Header>
        }
      >
        <Box variant="p" color="text-body-secondary">
          Ask questions about your portfolio projects — test coverage, idea pipeline, CI/CD health, architecture decisions, and more.
          The AI assistant analyzes data from all portfolio projects and provides visual answers.
        </Box>
      </Container>

      <Header variant="h2">Portfolio Overview</Header>

      <ColumnLayout columns={3} variant="text-grid">
        <MetricCard
          icon="group-active"
          label="Monitored Projects"
          value={metrics ? String(metrics.sourceCount) : '...'}
          description={metrics?.sourceNames || 'Loading...'}
        />
        <MetricCard
          icon="calendar"
          label="Last Ingestion"
          value={metrics?.lastIngestion || '...'}
          description="Most recent data sync"
        />
        <MetricCard
          icon="share"
          label="Data Sources"
          value={metrics ? `${metrics.sourceCount} projects` : '...'}
          description="DynamoDB tables + CodeCommit repos"
        />
      </ColumnLayout>

      <Header variant="h2">Quick Questions</Header>

      <ColumnLayout columns={3}>
        <QuickActionCard
          icon="status-positive"
          title="CI/CD Health"
          description="Test coverage, pass rates, and critical findings across the portfolio"
          buttonText="Ask about CI/CD"
          onClick={onStartChat}
        />
        <QuickActionCard
          icon="suggestions"
          title="Idea Pipeline"
          description="Idea counts, prioritization scores, ROI, and implementation status"
          buttonText="Ask about Ideas"
          onClick={onStartChat}
        />
        <QuickActionCard
          icon="file"
          title="Architecture"
          description="Tech stacks, architecture decisions, and project conventions"
          buttonText="Ask about Architecture"
          onClick={onStartChat}
        />
      </ColumnLayout>
    </SpaceBetween>
  )
}
