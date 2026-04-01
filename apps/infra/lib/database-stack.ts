/**
 * DatabaseStack — DynamoDB tables, S3 vectors bucket, S3/CloudFront hosting.
 */
import * as cdk from 'aws-cdk-lib'
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb'
import * as s3 from 'aws-cdk-lib/aws-s3'
import * as cloudfront from 'aws-cdk-lib/aws-cloudfront'
import * as origins from 'aws-cdk-lib/aws-cloudfront-origins'
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch'
import * as cwActions from 'aws-cdk-lib/aws-cloudwatch-actions'
import * as sns from 'aws-cdk-lib/aws-sns'
import { Construct } from 'constructs'

interface DatabaseStackProps extends cdk.StackProps {
  alarmTopic: sns.Topic
}

export class DatabaseStack extends cdk.Stack {
  readonly documentsTable: dynamodb.Table
  readonly chatSessionsTable: dynamodb.Table
  readonly chatMessagesTable: dynamodb.Table
  readonly ingestionRunsTable: dynamodb.Table
  readonly configTable: dynamodb.Table
  readonly sourcesTable: dynamodb.Table
  readonly vectorsBucket: s3.Bucket
  readonly hostingBucket: s3.Bucket
  readonly distribution: cloudfront.Distribution

  constructor(scope: Construct, id: string, props: DatabaseStackProps) {
    super(scope, id, props)

    const { alarmTopic } = props

    // ── DynamoDB Tables ───────────────────────────────────────────────────────

    this.documentsTable = new dynamodb.Table(this, 'DocumentsTable', {
      tableName: 'PI-Documents',
      partitionKey: { name: 'sourceId', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'documentId', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      timeToLiveAttribute: 'expiresAt',
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    })

    this.chatSessionsTable = new dynamodb.Table(this, 'ChatSessionsTable', {
      tableName: 'PI-ChatSessions',
      partitionKey: { name: 'userId', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'sessionId', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      timeToLiveAttribute: 'expiresAt',
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    })

    this.chatMessagesTable = new dynamodb.Table(this, 'ChatMessagesTable', {
      tableName: 'PI-ChatMessages',
      partitionKey: { name: 'sessionId', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'messageId', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      timeToLiveAttribute: 'expiresAt',
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    })

    this.ingestionRunsTable = new dynamodb.Table(this, 'IngestionRunsTable', {
      tableName: 'PI-IngestionRuns',
      partitionKey: { name: 'runId', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      timeToLiveAttribute: 'expiresAt',
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    })

    this.configTable = new dynamodb.Table(this, 'ConfigTable', {
      tableName: 'PI-Config',
      partitionKey: { name: 'configKey', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    })

    this.sourcesTable = new dynamodb.Table(this, 'SourcesTable', {
      tableName: 'PI-Sources',
      partitionKey: { name: 'sourceId', type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecovery: true,
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    })

    // ── S3 Buckets ────────────────────────────────────────────────────────────

    this.vectorsBucket = new s3.Bucket(this, 'VectorsBucket', {
      bucketName: `portfolio-intelligence-vectors-${cdk.Aws.ACCOUNT_ID}`,
      encryption: s3.BucketEncryption.S3_MANAGED,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      removalPolicy: cdk.RemovalPolicy.RETAIN,
      lifecycleRules: [{
        expiration: cdk.Duration.days(180),
        prefix: 'embeddings/',
      }],
    })

    this.hostingBucket = new s3.Bucket(this, 'HostingBucket', {
      encryption: s3.BucketEncryption.S3_MANAGED,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    })

    // ── CloudFront ────────────────────────────────────────────────────────────

    const oac = new cloudfront.S3OriginAccessControl(this, 'OAC', {
      description: 'OAC for Portfolio Intelligence frontend',
    })

    this.distribution = new cloudfront.Distribution(this, 'Distribution', {
      defaultBehavior: {
        origin: origins.S3BucketOrigin.withOriginAccessControl(this.hostingBucket, {
          originAccessControl: oac,
        }),
        viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        cachePolicy: cloudfront.CachePolicy.CACHING_OPTIMIZED,
      },
      defaultRootObject: 'index.html',
      errorResponses: [
        { httpStatus: 404, responseHttpStatus: 200, responsePagePath: '/index.html', ttl: cdk.Duration.minutes(5) },
        { httpStatus: 403, responseHttpStatus: 200, responsePagePath: '/index.html', ttl: cdk.Duration.minutes(5) },
      ],
    })

    // ── DynamoDB Throttle Alarms ──────────────────────────────────────────────

    const tables: Record<string, dynamodb.Table> = {
      Documents: this.documentsTable,
      ChatSessions: this.chatSessionsTable,
      ChatMessages: this.chatMessagesTable,
      IngestionRuns: this.ingestionRunsTable,
      Config: this.configTable,
      Sources: this.sourcesTable,
    }
    for (const [name, table] of Object.entries(tables)) {
      const alarm = new cloudwatch.Alarm(this, `${name}ThrottleAlarm`, {
        alarmName: `PI-${name}-DynamoThrottle`,
        metric: table.metricThrottledRequests({ period: cdk.Duration.minutes(1) }),
        threshold: 0,
        evaluationPeriods: 1,
        comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
        treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
        alarmDescription: `DynamoDB throttled requests on PI-${name}`,
      })
      alarm.addAlarmAction(new cwActions.SnsAction(alarmTopic))
    }

    // ── CloudFront Error Alarms ───────────────────────────────────────────────

    const cf5xxAlarm = new cloudwatch.Alarm(this, 'CloudFront5xxAlarm', {
      alarmName: 'PI-CloudFront-5xxErrorRate',
      metric: this.distribution.metricTotalErrorRate({ period: cdk.Duration.minutes(5) }),
      threshold: 5,
      evaluationPeriods: 2,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
      alarmDescription: 'CloudFront 5xx error rate > 5%',
    })
    cf5xxAlarm.addAlarmAction(new cwActions.SnsAction(alarmTopic))

    const cf4xxAlarm = new cloudwatch.Alarm(this, 'CloudFront4xxAlarm', {
      alarmName: 'PI-CloudFront-4xxErrorRate',
      metric: this.distribution.metric4xxErrorRate({ period: cdk.Duration.minutes(5) }),
      threshold: 15,
      evaluationPeriods: 3,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
      alarmDescription: 'CloudFront 4xx error rate > 15%',
    })
    cf4xxAlarm.addAlarmAction(new cwActions.SnsAction(alarmTopic))

    // ── Outputs ──────────────────────────────────────────────────────────────

    new cdk.CfnOutput(this, 'HostingBucketName', { value: this.hostingBucket.bucketName })
    new cdk.CfnOutput(this, 'DistributionDomain', { value: this.distribution.distributionDomainName })
    new cdk.CfnOutput(this, 'VectorsBucketName', { value: this.vectorsBucket.bucketName })
  }
}
