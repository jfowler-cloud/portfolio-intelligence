#!/usr/bin/env node
import 'source-map-support/register'
import * as cdk from 'aws-cdk-lib'
import { AuthStack } from '../lib/auth-stack'
import { DatabaseStack } from '../lib/database-stack'
import { FunctionsStack } from '../lib/functions-stack'
import { WorkflowStack } from '../lib/workflow-stack'

const app = new cdk.App()

const tier = (process.env.DEPLOYMENT_TIER ?? 'testing') as 'testing' | 'optimized' | 'premium'

const CHAT_MODEL_MAP: Record<string, string> = {
  testing: 'us.anthropic.claude-haiku-4-5-20251001-v1:0',
  optimized: 'us.anthropic.claude-sonnet-4-5-20250929-v1:0',
  premium: 'us.anthropic.claude-opus-4-5-20251101-v1:0',
}

const env = {
  account: process.env.CDK_DEFAULT_ACCOUNT,
  region: process.env.CDK_DEFAULT_REGION ?? 'us-east-1',
}

const tags = {
  Project: 'portfolio-intelligence',
  Environment: tier,
  ManagedBy: 'cdk',
  CostCenter: 'portfolio',
}

const auth = new AuthStack(app, 'PI-Auth', {
  env, tags,
  description: 'Portfolio Intelligence — Cognito User Pool + Identity Pool',
})

const db = new DatabaseStack(app, 'PI-Database', {
  env, tags,
  alarmTopic: auth.alarmTopic,
  description: 'Portfolio Intelligence — DynamoDB tables, S3, CloudFront',
})
db.addDependency(auth)

const fns = new FunctionsStack(app, 'PI-Functions', {
  env, tags,
  deploymentTier: tier,
  chatModelId: CHAT_MODEL_MAP[tier],
  alarmTopic: auth.alarmTopic,
  documentsTable: db.documentsTable,
  chatSessionsTable: db.chatSessionsTable,
  chatMessagesTable: db.chatMessagesTable,
  ingestionRunsTable: db.ingestionRunsTable,
  configTable: db.configTable,
  sourcesTable: db.sourcesTable,
  vectorsBucket: db.vectorsBucket,
  description: 'Portfolio Intelligence — Lambda functions, layers, IAM',
})
fns.addDependency(db)

const workflow = new WorkflowStack(app, 'PI-Workflow', {
  env, tags,
  auth, db, fns,
  description: 'Portfolio Intelligence — Step Functions, EventBridge, Cognito roles',
})
workflow.addDependency(fns)
