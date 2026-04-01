/**
 * FunctionsStack — Lambda functions, layers, cross-table IAM for source reads.
 */
import * as cdk from 'aws-cdk-lib'
import * as lambda from 'aws-cdk-lib/aws-lambda'
import * as iam from 'aws-cdk-lib/aws-iam'
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb'
import * as s3 from 'aws-cdk-lib/aws-s3'
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch'
import * as cwActions from 'aws-cdk-lib/aws-cloudwatch-actions'
import * as sns from 'aws-cdk-lib/aws-sns'
import { PythonLayerVersion } from '@aws-cdk/aws-lambda-python-alpha'
import { Construct } from 'constructs'
import * as path from 'path'

interface FunctionsStackProps extends cdk.StackProps {
  deploymentTier: string
  chatModelId: string
  alarmTopic: sns.Topic
  documentsTable: dynamodb.Table
  chatSessionsTable: dynamodb.Table
  chatMessagesTable: dynamodb.Table
  ingestionRunsTable: dynamodb.Table
  configTable: dynamodb.Table
  sourcesTable: dynamodb.Table
  vectorsBucket: s3.Bucket
}

export class FunctionsStack extends cdk.Stack {
  readonly ingestDataFn: lambda.Function
  readonly chatHandlerFn: lambda.Function
  readonly getSessionFn: lambda.Function
  readonly listSessionsFn: lambda.Function
  readonly triggerIngestionFn: lambda.Function
  readonly getConfigFn: lambda.Function
  readonly updateConfigFn: lambda.Function
  readonly seedSourcesFn: lambda.Function

  constructor(scope: Construct, id: string, props: FunctionsStackProps) {
    super(scope, id, props)

    const {
      deploymentTier, chatModelId, alarmTopic,
      documentsTable, chatSessionsTable, chatMessagesTable,
      ingestionRunsTable, configTable, sourcesTable, vectorsBucket,
    } = props

    // ── Layers ───────────────────────────────────────────────────────────────

    const sharedLayer = new PythonLayerVersion(this, 'SharedLayer', {
      entry: path.join(__dirname, '..', 'layers', 'shared'),
      compatibleRuntimes: [lambda.Runtime.PYTHON_3_12],
      description: 'Portfolio Intelligence shared utilities',
    })

    const agentsLayer = new PythonLayerVersion(this, 'AgentsLayer', {
      entry: path.join(__dirname, '..', 'layers', 'agents'),
      compatibleRuntimes: [lambda.Runtime.PYTHON_3_12],
      description: 'Portfolio Intelligence strands-agents + embeddings',
    })

    // ── IAM Policies ─────────────────────────────────────────────────────────

    const bedrockPolicy = new iam.PolicyStatement({
      actions: ['bedrock:InvokeModel', 'bedrock:InvokeModelWithResponseStream'],
      resources: [
        `arn:aws:bedrock:${this.region}::foundation-model/*`,
        `arn:aws:bedrock:${this.region}:${this.account}:inference-profile/*`,
        'arn:aws:bedrock:us-east-2::foundation-model/*',
        'arn:aws:bedrock:us-west-2::foundation-model/*',
      ],
    })

    // Cross-table IAM: read-only access to all source project DynamoDB tables
    const sourceTablesPolicy = new iam.PolicyStatement({
      actions: ['dynamodb:Query', 'dynamodb:Scan', 'dynamodb:GetItem', 'dynamodb:BatchGetItem'],
      resources: [
        // PSP tables
        `arn:aws:dynamodb:${this.region}:${this.account}:table/PSP-*`,
        // Idea Fairy tables
        `arn:aws:dynamodb:${this.region}:${this.account}:table/IF-*`,
        // Project Planner AI tables
        `arn:aws:dynamodb:${this.region}:${this.account}:table/project-planner-*`,
        // Scaffold AI tables
        `arn:aws:dynamodb:${this.region}:${this.account}:table/scaffold-ai-*`,
        // Include GSIs
        `arn:aws:dynamodb:${this.region}:${this.account}:table/PSP-*/index/*`,
        `arn:aws:dynamodb:${this.region}:${this.account}:table/IF-*/index/*`,
        `arn:aws:dynamodb:${this.region}:${this.account}:table/project-planner-*/index/*`,
        `arn:aws:dynamodb:${this.region}:${this.account}:table/scaffold-ai-*/index/*`,
      ],
    })

    const commonEnv = {
      DEPLOYMENT_TIER: deploymentTier,
      BEDROCK_MODEL_ID: chatModelId,
      EMBEDDING_MODEL_ID: 'amazon.titan-embed-text-v2:0',
      DOCUMENTS_TABLE: documentsTable.tableName,
      CHAT_SESSIONS_TABLE: chatSessionsTable.tableName,
      CHAT_MESSAGES_TABLE: chatMessagesTable.tableName,
      INGESTION_RUNS_TABLE: ingestionRunsTable.tableName,
      CONFIG_TABLE: configTable.tableName,
      SOURCES_TABLE: sourcesTable.tableName,
      VECTORS_BUCKET: vectorsBucket.bucketName,
      TTL_DOCUMENTS_DAYS: '180',
      TTL_SESSIONS_DAYS: '90',
    }

    // ── Helper ────────────────────────────────────────────────────────────────

    const makeFn = (
      name: string,
      layers: lambda.ILayerVersion[],
      timeout = cdk.Duration.minutes(5),
      memorySize = 512,
    ): lambda.Function => {
      return new lambda.Function(this, `${name}Fn`, {
        functionName: `pi-${name}`,
        runtime: lambda.Runtime.PYTHON_3_12,
        handler: 'handler.handler',
        code: lambda.Code.fromAsset(path.join(__dirname, '..', '..', 'functions', name)),
        timeout,
        memorySize,
        environment: commonEnv,
        tracing: lambda.Tracing.ACTIVE,
        layers,
      })
    }

    // ── Lambda Functions ─────────────────────────────────────────────────────

    const allLayers = [sharedLayer, agentsLayer]

    // CodeCommit read-only access for repo file ingestion
    const codecommitPolicy = new iam.PolicyStatement({
      actions: ['codecommit:GetFile', 'codecommit:GetFolder', 'codecommit:ListRepositories'],
      resources: [`arn:aws:codecommit:${this.region}:${this.account}:*`],
    })

    // Ingestion: reads source tables, embeds, stores
    this.ingestDataFn = makeFn('ingest_data', allLayers, cdk.Duration.minutes(10), 1024)
    this.ingestDataFn.addToRolePolicy(bedrockPolicy)
    this.ingestDataFn.addToRolePolicy(sourceTablesPolicy)
    this.ingestDataFn.addToRolePolicy(codecommitPolicy)
    documentsTable.grantReadWriteData(this.ingestDataFn)
    ingestionRunsTable.grantReadWriteData(this.ingestDataFn)
    configTable.grantReadWriteData(this.ingestDataFn)
    sourcesTable.grantReadData(this.ingestDataFn)
    vectorsBucket.grantReadWrite(this.ingestDataFn)

    // Chat handler: agent Lambda — code lives in apps/agents/chat_agent/
    this.chatHandlerFn = new lambda.Function(this, 'chat_handlerFn', {
      functionName: 'pi-chat_handler',
      runtime: lambda.Runtime.PYTHON_3_12,
      handler: 'handler.handler',
      code: lambda.Code.fromAsset(path.join(__dirname, '..', '..', '..', 'apps', 'agents', 'chat_agent')),
      timeout: cdk.Duration.minutes(5),
      memorySize: 1024,
      environment: commonEnv,
      tracing: lambda.Tracing.ACTIVE,
      layers: allLayers,
    })
    this.chatHandlerFn.addToRolePolicy(bedrockPolicy)
    this.chatHandlerFn.addToRolePolicy(sourceTablesPolicy)
    chatSessionsTable.grantReadWriteData(this.chatHandlerFn)
    chatMessagesTable.grantReadWriteData(this.chatHandlerFn)
    documentsTable.grantReadData(this.chatHandlerFn)
    configTable.grantReadData(this.chatHandlerFn)
    sourcesTable.grantReadData(this.chatHandlerFn)
    vectorsBucket.grantRead(this.chatHandlerFn)

    // Session retrieval
    this.getSessionFn = makeFn('get_session', [sharedLayer], cdk.Duration.seconds(30), 256)
    chatSessionsTable.grantReadData(this.getSessionFn)
    chatMessagesTable.grantReadData(this.getSessionFn)

    // List sessions
    this.listSessionsFn = makeFn('list_sessions', [sharedLayer], cdk.Duration.seconds(30), 256)
    chatSessionsTable.grantReadData(this.listSessionsFn)

    // Trigger ingestion (admin) — also used as PrepareSources step in SFN
    this.triggerIngestionFn = makeFn('trigger_ingestion', [sharedLayer], cdk.Duration.seconds(30), 256)
    sourcesTable.grantReadData(this.triggerIngestionFn)
    const ingestionWorkflowArn = `arn:aws:states:${this.region}:${this.account}:stateMachine:PI-IngestionWorkflow`
    this.triggerIngestionFn.addEnvironment('INGESTION_WORKFLOW_ARN', ingestionWorkflowArn)
    this.triggerIngestionFn.addToRolePolicy(new iam.PolicyStatement({
      actions: ['states:StartExecution'],
      resources: [ingestionWorkflowArn],
    }))

    // Config read
    this.getConfigFn = makeFn('get_config', [sharedLayer], cdk.Duration.seconds(30), 256)
    configTable.grantReadData(this.getConfigFn)
    sourcesTable.grantReadData(this.getConfigFn)

    // Config write
    this.updateConfigFn = makeFn('update_config', [sharedLayer], cdk.Duration.seconds(30), 256)
    configTable.grantReadWriteData(this.updateConfigFn)

    // Seed sources (CDK custom resource)
    this.seedSourcesFn = makeFn('seed_sources', [sharedLayer], cdk.Duration.minutes(2), 256)
    sourcesTable.grantReadWriteData(this.seedSourcesFn)
    configTable.grantReadWriteData(this.seedSourcesFn)

    // ── CloudWatch Alarms ────────────────────────────────────────────────────

    const allFns = [
      this.ingestDataFn, this.chatHandlerFn, this.getSessionFn,
      this.listSessionsFn, this.triggerIngestionFn, this.getConfigFn,
      this.updateConfigFn, this.seedSourcesFn,
    ]

    for (const fn of allFns) {
      fn.metricErrors({ period: cdk.Duration.minutes(5) })
        .createAlarm(this, `${fn.node.id}ErrorAlarm`, {
          alarmName: `PI-${fn.node.id}-Errors`,
          threshold: 1, evaluationPeriods: 1,
          treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
        })
        .addAlarmAction(new cwActions.SnsAction(alarmTopic))

      fn.metricDuration({ statistic: 'p99', period: cdk.Duration.minutes(5) })
        .createAlarm(this, `${fn.node.id}DurationAlarm`, {
          alarmName: `PI-${fn.node.id}-P99Duration`,
          threshold: fn.timeout!.toMilliseconds() * 0.8,
          evaluationPeriods: 3,
          treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
        })
        .addAlarmAction(new cwActions.SnsAction(alarmTopic))
    }

    // ── CDK Custom Resource: Seed Sources ────────────────────────────────────

    new cdk.CustomResource(this, 'SeedSourcesResource', {
      serviceToken: this.seedSourcesFn.functionArn,
      properties: {
        Version: '2',
      },
    })

    // ── Outputs ──────────────────────────────────────────────────────────────

    new cdk.CfnOutput(this, 'ChatHandlerFnName', { value: this.chatHandlerFn.functionName })
    new cdk.CfnOutput(this, 'GetSessionFnName', { value: this.getSessionFn.functionName })
    new cdk.CfnOutput(this, 'ListSessionsFnName', { value: this.listSessionsFn.functionName })
    new cdk.CfnOutput(this, 'TriggerIngestionFnName', { value: this.triggerIngestionFn.functionName })
    new cdk.CfnOutput(this, 'GetConfigFnName', { value: this.getConfigFn.functionName })
    new cdk.CfnOutput(this, 'UpdateConfigFnName', { value: this.updateConfigFn.functionName })
  }
}
