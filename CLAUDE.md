# Portfolio Intelligence Hub

## What It Does

Cross-project analytics chatbot for portfolio leadership. Indexes entire CodeCommit repositories and DynamoDB tables from portfolio projects (PSP, Idea Fairy, Project Planner AI, Scaffold AI, Portfolio Intelligence), provides conversational Q&A with rich visual outputs (charts, tables, diagrams).

## Architecture

- **Frontend**: React 19 + Vite + Cloudscape UI + Recharts + Mermaid.js
- **Backend**: Step Functions + Lambda (Strands chat agent), Python 3.12+
- **AI**: Claude via Bedrock (tiered: Haiku/Sonnet/Opus), Titan Embeddings v2
- **Auth**: Cognito User Pool + Identity Pool (groups: leadership, admins)
- **Database**: DynamoDB (6 tables) + S3 (embedding vectors)
- **Ingestion**: EventBridge daily schedule + Step Functions fan-out + CodeCommit full-repo indexing
- **Infra**: CDK v2 TypeScript
- **Hosting**: S3 + CloudFront

## Mono-Repo Layout

```
portfolio-intelligence/
├── apps/
│   ├── agents/                    # Python 3.12+, uv
│   │   ├── chat_agent/            # Strands agent: conversational Q&A with tool use
│   │   │   ├── agent.py           # Agent definition, system prompt, tool registration
│   │   │   ├── handler.py         # Lambda handler (deployed from here, not functions/)
│   │   │   └── tools.py           # search_documents, get_project_metrics, generate_chart_config, get_recent_findings
│   │   ├── shared/                # Pydantic config, DynamoDB helpers, embedding helpers
│   │   │   ├── config.py
│   │   │   ├── db.py
│   │   │   └── embeddings.py      # Titan Embeddings v2, cosine similarity, importance-weighted search
│   │   ├── tests/
│   │   └── pyproject.toml
│   ├── functions/                 # Lambda handlers, Python 3.12+, uv
│   │   ├── ingest_data/           # Scheduled: read source tables + CodeCommit repos, embed, store
│   │   │   ├── handler.py
│   │   │   └── adapters.py        # DynamoDB adapter + full-repo CodeCommit adapter
│   │   ├── chat_handler/          # Receives message, invokes chat_agent, stores response
│   │   ├── get_session/           # Retrieve chat session + messages
│   │   ├── list_sessions/         # List user's past sessions
│   │   ├── trigger_ingestion/     # Manual ingestion trigger (admin)
│   │   ├── get_config/            # Read runtime config
│   │   ├── update_config/         # Write runtime config
│   │   ├── seed_sources/          # CDK custom resource: seed from config.json
│   │   ├── tests/
│   │   └── pyproject.toml
│   ├── infra/                     # CDK v2 TypeScript
│   │   ├── bin/portfolio-intelligence.ts
│   │   ├── lib/
│   │   │   ├── auth-stack.ts      # Cognito User Pool + Identity Pool + groups
│   │   │   ├── database-stack.ts  # DynamoDB tables, S3 buckets, CloudFront
│   │   │   ├── functions-stack.ts # Lambda functions + layers + cross-table IAM + CodeCommit IAM
│   │   │   └── workflow-stack.ts  # Step Functions ingestion workflow + EventBridge schedule
│   │   ├── test/                  # Jest snapshot + assertion tests
│   │   └── package.json
│   └── web/                       # React 19 + Vite 7 + Cloudscape 3
│       ├── src/
│       │   ├── App.tsx            # Amplify auth, AppLayout, dark mode, red accent
│       │   ├── components/
│       │   │   ├── ChatInterface.tsx    # Chat bubbles, markdown rendering, inline OutputPanel
│       │   │   ├── OutputPanel.tsx      # Recharts charts, Cloudscape tables, Mermaid diagrams
│       │   │   ├── SessionList.tsx      # Side navigation with date-grouped past sessions
│       │   │   ├── DashboardView.tsx    # Dynamic metric cards (fetches from getConfig API)
│       │   │   └── AdminSources.tsx     # Data source status, last ingestion, manual trigger
│       │   ├── hooks/
│       │   │   └── useChatPolling.ts    # Fire-and-poll for chat responses (2s interval)
│       │   ├── utils/
│       │   │   ├── api.ts              # DynamoDB + Lambda SDK calls via Cognito
│       │   │   ├── charts.ts           # Recharts config builders from agent output
│       │   │   └── formatters.ts       # Status colors, relative time, severity badges
│       │   ├── config/amplify.ts
│       │   ├── __tests__/
│       │   └── types.ts
│       ├── e2e/
│       ├── vitest.config.ts
│       ├── playwright.config.ts
│       └── package.json
├── config.json                    # PSP-compatible + dataSources config
├── CLAUDE.md
├── dev.sh
├── deploy.sh
├── deploy-frontend.sh
├── scripts/setup-env.sh
└── README.md
```

## Key Architecture Decisions

- **No API Gateway** — frontend calls Lambda + DynamoDB directly via Cognito identity pool credentials
- **Fire-and-poll pattern**: Frontend invokes `chat_handler` Lambda, polls `get_session` for response
- **Vector store**: DynamoDB + S3 + in-memory cosine similarity (corpus <10K docs, pure Python math — no numpy)
- **Full-repo indexing**: Walks entire CodeCommit repos via GetFolder/GetFile, excludes tests and generated code, classifies file importance (high/medium/standard) for search weighting
- **Importance-weighted search**: CLAUDE.md/README.md get +0.08 score boost, config/handler files get +0.03, ensuring documentation ranks above random source files
- **File type filtering**: search_documents tool accepts `file_type` param (documentation, python, frontend, config) to narrow results
- **Config-driven adapters**: Add a `dataSources` entry in config.json to onboard a new project
- **Incremental ingestion**: Tracks `lastIngestedAt` per source in PI-Config table (repo files always fully re-indexed)
- **Charts rendered client-side**: Agent calls `generate_chart_config` tool, output captured via `_collected_output` list and returned as `outputData`, frontend renders via Recharts
- **Mermaid diagrams**: Agent returns Mermaid syntax, rendered client-side
- **Bedrock retry**: Adaptive retry (3 attempts) on all Bedrock and S3 clients
- **Configurable TTLs**: Documents (180 days) and sessions (90 days) via env vars

## DynamoDB Tables

| Table | PK | SK | TTL | Purpose |
|-------|----|----|-----|---------|
| PI-Documents | sourceId | documentId (ULID) | 180 days | Ingested document text + metadata |
| PI-ChatSessions | userId | sessionId (ULID) | 90 days | Chat session metadata |
| PI-ChatMessages | sessionId | messageId (ULID) | 90 days | Individual messages + outputData |
| PI-IngestionRuns | runId (ULID) | — | 90 days | Ingestion audit trail |
| PI-Config | configKey | — | No | Runtime config |
| PI-Sources | sourceId | — | No | Data source definitions |

## S3 Bucket

`portfolio-intelligence-vectors-{account}` — embedding vectors as JSON: `embeddings/{sourceId}/{batch-ULID}.json`. Vectors include `importance` and `fileType` metadata for weighted search.

## Chat Agent Tools

| Tool | Purpose |
|------|---------|
| `search_documents` | Semantic search with importance weighting and file_type filtering |
| `get_project_metrics` | Structured metrics (coverage %, pass rate, idea counts) |
| `generate_chart_config` | Returns Recharts-compatible JSON (output captured as outputData) |
| `get_recent_findings` | Current PSP findings |

## Data Sources (5 projects)

All sources use `repoIndexAll: true` — entire CodeCommit repos are indexed (excluding tests, node_modules, cdk.out, etc.). ~660 files, ~1200 chunks, ~$0.04/ingestion run.

| Source | CodeCommit Repo | DynamoDB Tables | Repo Files Indexed |
|--------|----------------|-----------------|-------------------|
| PSP | project-status-portal | PSP-Projects, PSP-TestRuns, PSP-Findings | ~170 |
| Idea Fairy | idea-fairy | IF-Ideas, IF-LeadershipContext, IF-ScoringHistory | ~90 |
| Project Planner AI | project-planner-ai | project-planner-plans | ~100 |
| Scaffold AI | scaffold-ai | scaffold-ai-sessions | ~180 |
| Portfolio Intelligence | portfolio-intelligence | (none) | ~75 |

## Dev Setup

```bash
# Frontend
cd apps/web && npm install && npm run dev

# Backend tests (functions)
cd apps/functions && uv sync && uv run pytest tests/ -v

# Agent tests
cd apps/agents && uv sync && uv run pytest tests/ -v

# CDK
cd apps/infra && npm install && npx cdk synth
```

## Deployment

```bash
# CDK infrastructure
cd apps/infra && AWS_PROFILE=cdk-user-prod npx cdk deploy --all --require-approval never

# Frontend
AWS_PROFILE=cdk-user-prod bash deploy-frontend.sh
```

## Testing

```bash
# Functions (43 tests, 98% coverage)
cd apps/functions && uv run pytest tests/ --cov=. --cov-report=term-missing -q

# Agents (44 tests, 79% coverage)
cd apps/agents && uv run pytest tests/ --cov=. --cov-report=term-missing -q

# Frontend (37 tests)
cd apps/web && npm run test:coverage

# CDK
cd apps/infra && npm test
```

## UI Theme

Dark mode default (localStorage persisted, toggle in TopNav). Red accent Cloudscape theme — CSS variable overrides in `apps/web/src/index.css`. Primary: `#e8001c`.

### UI Polish Features
- **CSS custom properties**: `:root` dark/light tokens with `pi-` prefix
- **Toast notifications**: Flashbar-based via AuthContext, auto-dismiss 5s
- **Keyboard shortcuts**: Ctrl+K focus filter, Esc close modals
- **Empty state illustrations**: `.empty-state` CSS class
- **Responsive media queries**: Stack columns/hide sidebar on mobile
- **Light mode polish**: Authenticator + TopNavigation theme-aware overrides
- **Session delete**: `action: 'delete'` support in get_session Lambda
- **Smooth theme transitions**: `.theme-transitioning` class

## Deployment Details

- **Prod account**: `<YOUR_AWS_ACCOUNT_ID>`
- **CloudFront**: `<YOUR_CLOUDFRONT_DISTRIBUTION_URL>`
- **CDK stacks**: PI-Auth, PI-Database, PI-Functions, PI-Workflow
- **Manual frontend deploy**: `AWS_PROFILE=cdk-user-prod bash deploy-frontend.sh`
- **CDK Pipeline**: CodeCommit-backed in prod via PSP, remote name `codecommit`
- **Cyclic dependency avoidance**: FunctionsStack constructs workflow ARN from known state machine name (`PI-IngestionWorkflow`) instead of importing from WorkflowStack
- **Lambda layers**: Shared layer (pydantic-settings, powertools, xray-sdk) + Agents layer (strands-agents only). boto3 is NOT in layers — provided by Lambda runtime
- **CDK tests**: Must include `'aws:cdk:bundling-stacks': []` context to skip Docker bundling (PythonLayerVersion)
- **Docker required**: CDK deploy needs Docker for PythonLayerVersion bundling

## Cognito Demo User

- **Email**: `<YOUR_DEMO_EMAIL>` / **Password**: `<YOUR_DEMO_PASSWORD>`
- **Groups**: admins, leadership

## PSP Integration

Monitored by Project Status Portal. Test commands in `config.json`.
