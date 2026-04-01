# Portfolio Intelligence Hub

Cross-project analytics chatbot for portfolio leadership. Indexes entire CodeCommit repositories and DynamoDB tables from 5 portfolio projects, provides conversational Q&A with rich visual outputs (charts, tables, diagrams).

## Architecture Overview

See the interactive [Architecture Overview](docs/architecture.html) for a visual summary of agents, functions, infrastructure, and data flow.

![Architecture Overview](docs/images/architecture.png)

## Architecture

```
EventBridge (daily 10 AM UTC)
  -> Step Functions (PrepareSources -> Map fan-out per source)
       -> ingest_data Lambda (per source)
            -> Walk CodeCommit repo tree (GetFolder/GetFile, exclude tests/generated)
            -> Read source DynamoDB tables (cross-table IAM, read-only)
            -> Classify files by importance (high/medium/standard) and type
            -> Embed via Bedrock Titan Embeddings v2 (6KB chunks, 500 char overlap)
            -> Store docs in PI-Documents + vectors in S3

Frontend (Cloudscape chat UI)
  -> chat_handler Lambda
       -> Strands chat_agent (Claude via Bedrock)
            -> search_documents (importance-weighted cosine similarity, file_type filter)
            -> get_project_metrics (structured DynamoDB queries)
            -> generate_chart_config (returns Recharts JSON -> rendered as interactive charts)
            -> get_recent_findings (direct PSP findings queries)
```

## Quick Start

```bash
cd apps/web && npm install && npm run dev                          # Frontend
cd apps/functions && uv sync --all-extras && uv run pytest tests/ -v  # Function tests
cd apps/agents && uv sync --all-extras && uv run pytest tests/ -v     # Agent tests
cd apps/infra && npm install && npm test                               # CDK tests
```

## Data Sources (full-repo indexing)

All 5 projects are fully indexed from CodeCommit — every source file, config, handler, and documentation file (~660 files, ~1200 chunks). Test files and generated code are excluded. High-importance files (CLAUDE.md, README.md) are boosted in search results.

| Source | CodeCommit Repo | DynamoDB Tables | Docs Indexed |
|--------|----------------|-----------------|-------------|
| PSP | project-status-portal | PSP-Projects, PSP-TestRuns, PSP-Findings | ~196 |
| Idea Fairy | idea-fairy | IF-Ideas, IF-LeadershipContext, IF-ScoringHistory | ~95 |
| Project Planner AI | project-planner-ai | project-planner-plans | ~108 |
| Scaffold AI | scaffold-ai | scaffold-ai-sessions | ~182 |
| Portfolio Intelligence | portfolio-intelligence | (none — self-referential) | ~75 |

Cost: ~$0.04 per ingestion run, ~$1.20/month with daily re-indexing.

## DynamoDB Tables

| Table | PK | SK | TTL | Purpose |
|-------|----|----|-----|---------|
| PI-Documents | sourceId | documentId (ULID) | 180 days | Ingested document text + metadata |
| PI-ChatSessions | userId | sessionId (ULID) | 90 days | Chat session metadata |
| PI-ChatMessages | sessionId | messageId (ULID) | 90 days | Messages + optional outputData (chart configs, tables) |
| PI-IngestionRuns | runId (ULID) | -- | 90 days | Ingestion audit trail |
| PI-Config | configKey | -- | No | Runtime config (model tier, lastIngestedAt timestamps) |
| PI-Sources | sourceId | -- | No | Data source definitions (seeded from config.json) |

S3 bucket: `portfolio-intelligence-vectors-{account}` -- embedding vectors as JSON with importance/fileType metadata.

## CDK Stacks (4)

| Stack | Resources |
|-------|-----------|
| PI-Auth | Cognito User Pool + Identity Pool, `leadership`/`admins` groups, SNS alarm topic, $15/mo budget |
| PI-Database | 6 DynamoDB tables, S3 vectors bucket, S3 hosting bucket, CloudFront, throttle/error alarms |
| PI-Functions | 8 Lambda functions, 2 PythonLayerVersions, cross-table IAM, CodeCommit IAM, Bedrock IAM, per-function CloudWatch alarms, seed_sources custom resource |
| PI-Workflow | Step Functions ingestion workflow (Map fan-out), EventBridge daily schedule (10 AM UTC), Cognito identity pool role bindings |

Deploy: `cd apps/infra && AWS_PROFILE=cdk-user-prod npx cdk deploy --all --require-approval never` (requires Docker for PythonLayerVersion bundling).

## Lambda Functions

| Function | Layers | Purpose |
|----------|--------|---------|
| `pi-ingest_data` | shared + agents | Walk CodeCommit repos + read source tables, embed via Titan v2, store docs + vectors |
| `pi-chat_handler` | shared + agents | Invoke Strands chat agent, capture chart tool output, store messages |
| `pi-get_session` | shared | Return session metadata + messages (ownership-enforced) |
| `pi-list_sessions` | shared | Return all sessions for a user |
| `pi-trigger_ingestion` | shared | SFN mode: prepare sources list. Manual mode: start workflow |
| `pi-get_config` | shared | Read runtime config + source definitions |
| `pi-update_config` | shared | Write runtime config |
| `pi-seed_sources` | shared | CDK custom resource: seed PI-Sources from config.json |

## Frontend

React 19 + Vite + Cloudscape 3 + Recharts + Mermaid.js. Dark mode default, red accent `#e8001c`.

No API Gateway -- frontend calls Lambda directly via Cognito identity pool credentials.

### Dashboard

![Dashboard](apps/web/docs/images/01_dashboard.png)

### Chat

![Chat](apps/web/docs/images/02_chat.png)

### Admin Sources

![Admin Sources](apps/web/docs/images/03_admin.png)

| Component | Purpose |
|-----------|---------|
| `App.tsx` | Amplify auth, AppLayout, AuthContext (userId + isDarkMode), view routing |
| `ChatInterface.tsx` | Chat bubbles (red user, dark assistant), markdown rendering, inline OutputPanel |
| `OutputPanel.tsx` | Renders Recharts charts (bar/line/pie/area), Cloudscape tables, Mermaid diagrams, metric cards |
| `SessionList.tsx` | Side navigation with date-grouped sessions (Today, Yesterday, This week, etc.) |
| `DashboardView.tsx` | Dynamic landing page — fetches source count and last ingestion from API |
| `AdminSources.tsx` | Data source status table, manual ingestion trigger |

## Test Coverage

| Suite | Tests | Coverage |
|-------|-------|----------|
| Functions | 43 | 98% |
| Agents | 44 | 79% |
| CDK | 21 | All stacks asserted |
| Frontend | 37 | Utilities + API |

145 total unit tests. E2E tests run via Playwright with mocked Lambda/Cognito backends.

## Known TODOs

- ~~**Chat markdown tables**: Add `remark-gfm` to `react-markdown`~~ DONE

## UI Formatting Note

This project has chat markdown rendering with `react-markdown` + `remark-gfm` (GFM tables, strikethrough, task lists), session persistence with date-grouped history sidebar, CSS custom properties (`:root` dark/light color palette with `pi-` prefix), notification toasts (Flashbar with auto-dismiss), keyboard shortcuts (Ctrl+K focus filter, Esc close modals), empty state illustrations, responsive media queries, light mode Authenticator polish, and session delete support. Metric card hover effects from [recon-ai](https://github.com/jfowler-cloud/recon-ai) may be backported in a future pass.
