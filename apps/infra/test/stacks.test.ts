import * as cdk from 'aws-cdk-lib'
import { Template } from 'aws-cdk-lib/assertions'
import { AuthStack } from '../lib/auth-stack'
import { DatabaseStack } from '../lib/database-stack'
import { FunctionsStack } from '../lib/functions-stack'
import { WorkflowStack } from '../lib/workflow-stack'

// Skip Docker bundling (PythonLayerVersion) during tests
const appContext = { 'aws:cdk:bundling-stacks': [] }

// ── Auth Stack ──────────────────────────────────────────────────────────────

describe('AuthStack', () => {
  const app = new cdk.App({ context: appContext })
  const stack = new AuthStack(app, 'TestAuth')
  const template = Template.fromStack(stack)

  test('creates Cognito User Pool', () => {
    template.resourceCountIs('AWS::Cognito::UserPool', 1)
  })

  test('creates two user pool groups', () => {
    template.resourceCountIs('AWS::Cognito::UserPoolGroup', 2)
  })

  test('creates Identity Pool', () => {
    template.resourceCountIs('AWS::Cognito::IdentityPool', 1)
  })

  test('creates SNS alarm topic', () => {
    template.resourceCountIs('AWS::SNS::Topic', 1)
  })

  test('creates budget', () => {
    template.resourceCountIs('AWS::Budgets::Budget', 1)
  })

  test('has User Pool outputs', () => {
    template.hasOutput('UserPoolId', {})
    template.hasOutput('UserPoolClientId', {})
    template.hasOutput('IdentityPoolId', {})
  })
})

// ── Database Stack ──────────────────────────────────────────────────────────

describe('DatabaseStack', () => {
  const app = new cdk.App({ context: appContext })
  const auth = new AuthStack(app, 'TestAuth2')
  const stack = new DatabaseStack(app, 'TestDB', {
    alarmTopic: auth.alarmTopic,
  })
  const template = Template.fromStack(stack)

  test('creates 6 DynamoDB tables', () => {
    template.resourceCountIs('AWS::DynamoDB::Table', 6)
  })

  test('creates S3 buckets (vectors + hosting)', () => {
    template.resourceCountIs('AWS::S3::Bucket', 2)
  })

  test('creates CloudFront distribution', () => {
    template.resourceCountIs('AWS::CloudFront::Distribution', 1)
  })

  test('all tables use PAY_PER_REQUEST', () => {
    template.allResourcesProperties('AWS::DynamoDB::Table', {
      BillingMode: 'PAY_PER_REQUEST',
    })
  })

  test('has outputs', () => {
    template.hasOutput('HostingBucketName', {})
    template.hasOutput('DistributionDomain', {})
    template.hasOutput('VectorsBucketName', {})
  })
})

// ── Functions Stack ─────────────────────────────────────────────────────────

describe('FunctionsStack', () => {
  const app = new cdk.App({ context: appContext })
  const auth = new AuthStack(app, 'TestAuth3')
  const db = new DatabaseStack(app, 'TestDB3', { alarmTopic: auth.alarmTopic })
  const stack = new FunctionsStack(app, 'TestFunctions', {
    deploymentTier: 'testing',
    chatModelId: 'us.anthropic.claude-haiku-4-5-20251001-v1:0',
    alarmTopic: auth.alarmTopic,
    documentsTable: db.documentsTable,
    chatSessionsTable: db.chatSessionsTable,
    chatMessagesTable: db.chatMessagesTable,
    ingestionRunsTable: db.ingestionRunsTable,
    configTable: db.configTable,
    sourcesTable: db.sourcesTable,
    vectorsBucket: db.vectorsBucket,
  })
  const template = Template.fromStack(stack)

  test('creates 8 Lambda functions', () => {
    template.resourceCountIs('AWS::Lambda::Function', 8)
  })

  test('creates Lambda layers', () => {
    template.resourceCountIs('AWS::Lambda::LayerVersion', 2)
  })

  test('creates CloudWatch alarms for all functions', () => {
    // 8 functions x 2 alarms each (error + duration) = 16
    template.resourceCountIs('AWS::CloudWatch::Alarm', 16)
  })

  test('creates CDK custom resource for seeding', () => {
    template.resourceCountIs('AWS::CloudFormation::CustomResource', 1)
  })

  test('has function name outputs', () => {
    template.hasOutput('ChatHandlerFnName', {})
    template.hasOutput('GetSessionFnName', {})
    template.hasOutput('ListSessionsFnName', {})
    template.hasOutput('TriggerIngestionFnName', {})
    template.hasOutput('GetConfigFnName', {})
    template.hasOutput('UpdateConfigFnName', {})
  })
})

// ── Workflow Stack ──────────────────────────────────────────────────────────

describe('WorkflowStack', () => {
  const app = new cdk.App({ context: appContext })
  const auth = new AuthStack(app, 'TestAuth4')
  const db = new DatabaseStack(app, 'TestDB4', { alarmTopic: auth.alarmTopic })
  const fns = new FunctionsStack(app, 'TestFunctions4', {
    deploymentTier: 'testing',
    chatModelId: 'us.anthropic.claude-haiku-4-5-20251001-v1:0',
    alarmTopic: auth.alarmTopic,
    documentsTable: db.documentsTable,
    chatSessionsTable: db.chatSessionsTable,
    chatMessagesTable: db.chatMessagesTable,
    ingestionRunsTable: db.ingestionRunsTable,
    configTable: db.configTable,
    sourcesTable: db.sourcesTable,
    vectorsBucket: db.vectorsBucket,
  })
  const stack = new WorkflowStack(app, 'TestWorkflow', { auth, db, fns })
  const template = Template.fromStack(stack)

  test('creates Step Functions state machine', () => {
    template.resourceCountIs('AWS::StepFunctions::StateMachine', 1)
  })

  test('creates EventBridge rule for daily schedule', () => {
    template.resourceCountIs('AWS::Events::Rule', 1)
  })

  test('creates Cognito identity pool role attachment', () => {
    template.resourceCountIs('AWS::Cognito::IdentityPoolRoleAttachment', 1)
  })

  test('creates IAM role for authenticated users', () => {
    template.hasResourceProperties('AWS::IAM::Role', {
      AssumeRolePolicyDocument: {
        Statement: [{
          Effect: 'Allow',
          Principal: { Federated: 'cognito-identity.amazonaws.com' },
          Action: 'sts:AssumeRoleWithWebIdentity',
        }],
      },
    })
  })

  test('has workflow ARN output', () => {
    template.hasOutput('IngestionWorkflowArn', {})
  })
})
