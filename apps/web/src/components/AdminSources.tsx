/** Admin panel — data source status, last ingestion, manual trigger. */

import { useState, useEffect } from 'react'
import Container from '@cloudscape-design/components/container'
import Header from '@cloudscape-design/components/header'
import SpaceBetween from '@cloudscape-design/components/space-between'
import Table from '@cloudscape-design/components/table'
import Button from '@cloudscape-design/components/button'
import StatusIndicator from '@cloudscape-design/components/status-indicator'
import Box from '@cloudscape-design/components/box'
import { getConfig, triggerIngestion } from '@/utils/api'
import { relativeTime } from '@/utils/formatters'

interface SourceStatus {
  sourceId: string
  name: string
  tables: { tableName: string }[]
  lastIngestedAt?: number
}

export function AdminSources() {
  const [sources, setSources] = useState<SourceStatus[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isTriggering, setIsTriggering] = useState(false)
  const [triggerMessage, setTriggerMessage] = useState('')

  useEffect(() => {
    loadConfig()
  }, [])

  const loadConfig = async () => {
    setIsLoading(true)
    try {
      const { sources: s, config: c } = await getConfig()
      const configMap: Record<string, unknown> = {}
      for (const item of c as { configKey: string; value: unknown }[]) {
        configMap[item.configKey] = item.value
      }

      const enriched = (s as SourceStatus[]).map(source => ({
        ...source,
        lastIngestedAt: configMap[`lastIngestedAt#${source.sourceId}`] as number | undefined,
      }))
      setSources(enriched)
    } catch {
      setSources([])
    } finally {
      setIsLoading(false)
    }
  }

  const handleTrigger = async () => {
    setIsTriggering(true)
    setTriggerMessage('')
    try {
      const result = await triggerIngestion()
      setTriggerMessage(result.message || 'Ingestion triggered')
    } catch {
      setTriggerMessage('Failed to trigger ingestion')
    } finally {
      setIsTriggering(false)
    }
  }

  return (
    <SpaceBetween size="l">
      <Container
        header={
          <Header
            variant="h1"
            description="Manage data sources and trigger ingestion"
            actions={
              <Button
                variant="primary"
                onClick={handleTrigger}
                loading={isTriggering}
                iconName="refresh"
              >
                Trigger Ingestion
              </Button>
            }
          >
            Data Sources
          </Header>
        }
      >
        {triggerMessage && (
          <Box variant="p" color="text-status-info">{triggerMessage}</Box>
        )}
      </Container>

      <Table
        columnDefinitions={[
          {
            id: 'sourceId',
            header: 'Source ID',
            cell: (item: SourceStatus) => item.sourceId,
            sortingField: 'sourceId',
          },
          {
            id: 'name',
            header: 'Name',
            cell: (item: SourceStatus) => item.name,
          },
          {
            id: 'tables',
            header: 'Tables',
            cell: (item: SourceStatus) => item.tables?.map(t => t.tableName).join(', ') || '--',
          },
          {
            id: 'lastIngested',
            header: 'Last Ingested',
            cell: (item: SourceStatus) =>
              item.lastIngestedAt ? (
                <StatusIndicator type="success">{relativeTime(item.lastIngestedAt)}</StatusIndicator>
              ) : (
                <StatusIndicator type="pending">Never</StatusIndicator>
              ),
          },
        ]}
        items={sources}
        loading={isLoading}
        loadingText="Loading sources..."
        header={<Header variant="h2">Configured Sources</Header>}
        empty={
          <Box textAlign="center" color="inherit">
            <b>No sources configured</b>
            <Box variant="p" color="inherit">Deploy the seed_sources Lambda to populate sources.</Box>
          </Box>
        }
      />
    </SpaceBetween>
  )
}
