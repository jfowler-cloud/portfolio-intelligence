/**
 * WorkflowStack — Step Functions ingestion workflow + EventBridge schedule + Cognito roles.
 */
import * as cdk from 'aws-cdk-lib'
import * as sfn from 'aws-cdk-lib/aws-stepfunctions'
import * as tasks from 'aws-cdk-lib/aws-stepfunctions-tasks'
import * as events from 'aws-cdk-lib/aws-events'
import * as targets from 'aws-cdk-lib/aws-events-targets'
import * as iam from 'aws-cdk-lib/aws-iam'
import * as cognito from 'aws-cdk-lib/aws-cognito'
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch'
import * as cwActions from 'aws-cdk-lib/aws-cloudwatch-actions'
import { Construct } from 'constructs'
import { AuthStack } from './auth-stack'
import { DatabaseStack } from './database-stack'
import { FunctionsStack } from './functions-stack'

interface WorkflowStackProps extends cdk.StackProps {
  auth: AuthStack
  db: DatabaseStack
  fns: FunctionsStack
}

export class WorkflowStack extends cdk.Stack {
  readonly ingestionWorkflow: sfn.StateMachine

  constructor(scope: Construct, id: string, props: WorkflowStackProps) {
    super(scope, id, props)

    const { auth, db, fns } = props

    // ── Ingestion Workflow ────────────────────────────────────────────────────
    // PrepareSources Lambda reads PI-Sources table and returns { sources: [...] }
    // Map state fans out over each source, invoking ingest_data Lambda per source

    const ingestSource = new tasks.LambdaInvoke(this, 'IngestSource', {
      lambdaFunction: fns.ingestDataFn,
      outputPath: '$.Payload',
    })

    const mapState = new sfn.Map(this, 'FanOutPerSource', {
      itemsPath: '$.sources',
      maxConcurrency: 3,
      resultPath: '$.results',
    })
    mapState.itemProcessor(ingestSource)

    const prepareSources = new tasks.LambdaInvoke(this, 'PrepareSources', {
      lambdaFunction: fns.triggerIngestionFn,
      outputPath: '$.Payload',
    })

    const definition = prepareSources.next(mapState)

    this.ingestionWorkflow = new sfn.StateMachine(this, 'IngestionWorkflow', {
      stateMachineName: 'PI-IngestionWorkflow',
      definitionBody: sfn.DefinitionBody.fromChainable(definition),
      timeout: cdk.Duration.minutes(30),
    })

    // Grant Step Functions permission to invoke Lambda functions
    fns.ingestDataFn.grantInvoke(this.ingestionWorkflow)
    fns.triggerIngestionFn.grantInvoke(this.ingestionWorkflow)

    // NOTE: triggerIngestionFn gets INGESTION_WORKFLOW_ARN and sfn:StartExecution
    // permission in FunctionsStack using the known state machine name to avoid
    // a cyclic cross-stack dependency.

    // ── EventBridge Daily Schedule (10 AM UTC) ──────────────────────────────

    new events.Rule(this, 'DailyIngestionSchedule', {
      ruleName: 'PI-DailyIngestion',
      schedule: events.Schedule.cron({ minute: '0', hour: '10' }),
      targets: [new targets.SfnStateMachine(this.ingestionWorkflow)],
    })

    // SFN failure alarm
    this.ingestionWorkflow.metricFailed({ period: cdk.Duration.minutes(5) })
      .createAlarm(this, 'IngestionFailedAlarm', {
        alarmName: 'PI-IngestionWorkflow-ExecutionFailed',
        threshold: 0,
        comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
        evaluationPeriods: 1,
        treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
      })
      .addAlarmAction(new cwActions.SnsAction(auth.alarmTopic))

    // ── Cognito Identity Pool Roles ──────────────────────────────────────────

    const userRole = new iam.Role(this, 'UserRole', {
      assumedBy: new iam.FederatedPrincipal('cognito-identity.amazonaws.com', {
        'StringEquals': { 'cognito-identity.amazonaws.com:aud': auth.identityPool.ref },
        'ForAnyValue:StringLike': { 'cognito-identity.amazonaws.com:amr': 'authenticated' },
      }, 'sts:AssumeRoleWithWebIdentity'),
    })

    // Leadership users can: invoke chat, get/list sessions
    fns.chatHandlerFn.grantInvoke(userRole)
    fns.getSessionFn.grantInvoke(userRole)
    fns.listSessionsFn.grantInvoke(userRole)

    // Admin users can additionally: trigger ingestion, manage config
    // (Frontend enforces group-based access; IAM grants broad invoke)
    fns.triggerIngestionFn.grantInvoke(userRole)
    fns.getConfigFn.grantInvoke(userRole)
    fns.updateConfigFn.grantInvoke(userRole)

    new cognito.CfnIdentityPoolRoleAttachment(this, 'RoleAttachment', {
      identityPoolId: auth.identityPool.ref,
      roles: { authenticated: userRole.roleArn },
    })

    // ── Outputs ──────────────────────────────────────────────────────────────

    new cdk.CfnOutput(this, 'IngestionWorkflowArn', { value: this.ingestionWorkflow.stateMachineArn })
  }
}
