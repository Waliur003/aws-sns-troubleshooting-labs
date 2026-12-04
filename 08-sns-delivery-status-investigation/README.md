# Lab 08 — Amazon SNS Delivery Status Investigation

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to investigate Amazon Simple Notification Service (SNS) message delivery using Amazon CloudWatch Logs, CloudWatch metrics, IAM feedback roles, and AWS CLI.

Amazon SNS is a managed publish/subscribe messaging service commonly used in event-driven architectures, cloud automation, security monitoring, and distributed applications.

A successful SNS Publish API response confirms that SNS accepted a message. However, it does not guarantee that a subscribed endpoint received the notification.

In production, delivery problems can occur because of:

- Missing or incorrect destination permissions.
- Incorrect SNS subscription configuration.
- Missing destination resources.
- Invalid resource policy conditions.
- Encryption and AWS KMS permission failures.
- Message filtering.
- Endpoint availability problems.
- Service-to-service authorization failures.

Cloud Engineers need more than a successful Publish response to investigate these incidents.

Amazon SNS supports delivery status logging, which records notification delivery outcomes in CloudWatch Logs.

These records can include the SNS MessageId, destination, delivery status, and destination provider response.

In this lab, we configure SNS-to-SQS delivery status logging using a dedicated IAM feedback role.

We verify successful message delivery, deliberately introduce an SQS permission failure, investigate the resulting delivery logs, identify the root cause, restore the correct SQS resource policy, and verify recovery.

We also inspect CloudWatch metrics, review security considerations, and clean up the temporary AWS resources.

**Primary Learning Outcome:** Learn how to investigate individual SNS notification delivery outcomes by correlating SNS MessageIds, CloudWatch delivery status records, destination evidence, and CloudWatch metrics.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-SNS-008 |
| Lab Name | SNS Delivery Status Investigation |
| Difficulty | Advanced |
| Primary Service | Amazon SNS |
| Destination Service | Amazon SQS |
| Monitoring | CloudWatch Logs and Metrics |
| Supporting Service | AWS IAM |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| SNS Topic | `sns-lab08-order-events` |
| SQS Queue | `sns-lab08-order-queue` |
| IAM Feedback Role | `sns-lab08-feedback-role` |
| Subscription Protocol | `sqs` |
| Success Feedback | Enabled |
| Failure Feedback | Enabled |
| Success Sampling | 100% |
| Log Group Prefix | `sns/us-east-1/ACCOUNT_ID/sns-lab08-order-events` |
| Baseline Message | ORD-8001 |
| Fault Message | ORD-8002 |
| Recovery Message | ORD-8003 |
| Fault Injection | Incorrect `aws:SourceArn` |
| Root Cause | SQS queue authorization failure |
| Remediation | Restore correct queue policy |
| Verification | SQS receipt and SNS delivery logs |
| Project Tag | SNS-Troubleshooting-Lab08 |
| Cleanup | Delete SNS, SQS, IAM and CloudWatch Logs resources |

### Incident Classification

**Category:** AWS Messaging Observability and Delivery Failure

**Affected Integration:** SNS-to-SQS

**Failure Type:** Destination Authorization

**Investigation Method:** SNS Delivery Status Logging

**Business Impact:** Messages are published successfully but may not reach their subscribed destination.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon SNS message delivery.
2. Amazon SNS-to-SQS integrations.
3. SNS delivery status logging.
4. CloudWatch Logs.
5. CloudWatch metrics.
6. SNS success feedback roles.
7. SNS failure feedback roles.
8. Success feedback sampling.
9. IAM service trust policies.
10. IAM inline policies.
11. CloudWatch Logs permissions.
12. SQS resource-based policies.
13. `sqs:SendMessage`.
14. `aws:SourceArn`.
15. MessageId correlation.
16. SNS delivery status records.
17. SUCCESS and FAILURE status.
18. Provider response investigation.
19. CloudWatch Logs FilterLogEvents.
20. SNS CloudWatch metrics.
21. Controlled fault injection.
22. AWS authorization troubleshooting.
23. Root cause analysis.
24. Production remediation.
25. Event delivery retries.
26. Subscription dead-letter queues.
27. Monitoring security.
28. Log retention.
29. Cloud cost management.
30. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce application publishes order events to Amazon SNS.

An Amazon SQS queue subscribes to the topic.

A background worker processes messages arriving in the queue.

### Normal Event Flow

```text
Order Application
       |
       v
SNS Publish
       |
       v
Amazon SNS Topic
       |
       v
Confirmed Subscription
       |
       v
SQS Queue
       |
       v
Order Processing Worker
```

### Production Problem

The operations team notices that SNS accepts order events, but some notifications are missing from the SQS queue.

The SNS subscription remains confirmed.

The SQS queue is available.

However, an infrastructure change introduced an incorrect SourceArn condition into the destination queue policy.

This prevents the queue's Allow statement from authorizing SNS delivery.

### Symptoms

- SNS Publish succeeds.
- SNS returns MessageIds.
- SQS subscription remains confirmed.
- SQS queue exists.
- Some notifications are not received.
- Queue policy contains an incorrect SourceArn.
- SNS delivery feedback can provide diagnostic information.

### Potential Business Impact

- Delayed order processing.
- Missing application events.
- Incomplete microservice workflows.
- Lost delivery visibility.
- Increased troubleshooting time.
- Potential event loss after retries are exhausted.

### Incident Objective

Enable delivery logging, correlate individual SNS messages with delivery records, identify the authorization failure, remediate the queue policy, and verify successful recovery.

---

## 04. AWS Architecture

### Healthy Architecture

```text
                   Order Application
                          |
                          v
                     SNS Topic
                          |
                +---------+---------+
                |                   |
                v                   v
          SNS Subscription    Delivery Feedback
                |                   |
                v                   v
          SQS Queue Policy     SNS IAM Role
                |                   |
                v                   v
          SQS Message       CloudWatch Logs
                |                   |
                v                   v
          Message Received     SUCCESS Record
```

### Faulty Architecture

```text
                   Order Application
                          |
                          v
                       SNS Topic
                          |
                          v
                  Active Subscription
                          |
                          v
                    SQS Queue Policy
                          |
                          v
                    Wrong SourceArn
                          |
                          X
                  Delivery Authorization
                          |
                          v
                     Delivery Fails
                          |
                          v
                    CloudWatch Logs
                          |
                          v
                      FAILURE
```

### Recovered Architecture

```text
                     SNS Topic
                         |
                         v
                 Active Subscription
                         |
                         v
                 Correct Queue Policy
                         |
                         v
                      SQS Queue
                         |
                         v
                   ORD-8003 Received
                         |
                         v
                 SUCCESS Delivery Log
```

### AWS Components

| Component | Purpose |
|---|---|
| SNS Topic | Receives published messages |
| SNS Subscription | Connects the topic to SQS |
| SQS Queue | Receives notifications |
| SQS Queue Policy | Authorizes SNS delivery |
| SNS Feedback Role | Allows SNS to write logs |
| IAM Trust Policy | Allows SNS to assume the role |
| IAM Inline Policy | Grants CloudWatch Logs actions |
| CloudWatch Logs | Stores delivery status records |
| CloudWatch Metrics | Provides aggregated delivery information |
| AWS STS | Identifies the AWS caller |
| AWS CLI | Creates and investigates resources |
| Bash | Automates incident procedures |
| jq | Processes JSON evidence |

---

## 05. Understanding SNS Delivery Status Logging

SNS delivery status logging records information about attempts to deliver notifications to subscribed endpoints.

### Basic Workflow

```text
SNS Topic
    |
    v
Delivery Attempt
    |
    +----------------+
    |                |
    v                v
Success           Failure
    |                |
    v                v
SNS Feedback Role
    |
    v
CloudWatch Logs
```

### Main Benefits

- Confirm successful delivery.
- Identify failed notifications.
- Investigate destination responses.
- Correlate messages using MessageId.
- Troubleshoot authorization problems.
- Improve production incident analysis.

### Important Concept

Delivery status logging and message delivery are separate operations.

A notification may reach SQS even if logging is incorrectly configured.

Similarly, a successfully published SNS message may fail delivery even when logging is operational.

---

## 06. Understanding SNS Delivery Feedback Attributes

For SQS subscriptions, SNS supports three relevant topic attributes.

### SQSSuccessFeedbackRoleArn

Specifies the IAM role SNS uses to record successful SQS deliveries.

### SQSFailureFeedbackRoleArn

Specifies the IAM role SNS uses to record unsuccessful SQS deliveries.

### SQSSuccessFeedbackSampleRate

Controls the percentage of successful notifications logged.

### Example

```text
SQSSuccessFeedbackRoleArn = Lab feedback role ARN

SQSFailureFeedbackRoleArn = Lab feedback role ARN

SQSSuccessFeedbackSampleRate = 100
```

### Success Sampling

| Sampling Rate | Interpretation |
|---|---|
| 0% | Successful deliveries are not sampled |
| 10% | Approximately 10% of successes logged |
| 50% | Approximately 50% of successes logged |
| 100% | All successful deliveries selected for logging |

A 100% success sampling rate is suitable for this small exercise.

Production environments may choose a lower percentage to manage logging volume and cost.

---

## 07. Understanding SNS Delivery Status Records

Delivery status records provide evidence about the outcome of SNS notification delivery.

Typical record fields include:

| Field | Purpose |
|---|---|
| notification.messageId | SNS notification identifier |
| delivery.destination | Subscriber endpoint |
| delivery.providerResponse | Destination service response |
| delivery.attempts | Delivery attempt information, when present |
| delivery.dwellTimeMs | Delivery timing, when present |
| status | SUCCESS or FAILURE |

### Example Successful Record

```json
{
  "notification": {
    "messageId": "EXAMPLE-MESSAGE-ID"
  },
  "delivery": {
    "destination": "arn:aws:sqs:us-east-1:123456789012:example-queue",
    "providerResponse": "EXAMPLE-SUCCESS-RESPONSE"
  },
  "status": "SUCCESS"
}
```

### Example Failed Record

```json
{
  "notification": {
    "messageId": "EXAMPLE-MESSAGE-ID"
  },
  "delivery": {
    "destination": "arn:aws:sqs:us-east-1:123456789012:example-queue",
    "providerResponse": "EXAMPLE-ERROR-RESPONSE"
  },
  "status": "FAILURE"
}
```

These examples are simplified illustrations.

Actual SNS records can contain additional fields and provider-specific response information.

### Key Lesson

The SNS MessageId allows engineers to correlate a published event with its delivery status.

---

## 08. Understanding CloudWatch Logs and Metrics

CloudWatch Logs stores individual event records.

CloudWatch metrics provide aggregated measurements.

### Comparison

| Feature | CloudWatch Logs | CloudWatch Metrics |
|---|---|---|
| Detail | Individual records | Aggregated values |
| MessageId | Can identify individual messages | Not typically available |
| Provider response | Available in delivery records | Not available as a metric |
| Success/failure | Per logged notification | Aggregated counts |
| Troubleshooting | Root cause investigation | Monitoring and trends |

### Production Example

```text
SNS Publish
     |
     v
MessageId = abc-123
     |
     v
CloudWatch Logs
     |
     v
Find MessageId abc-123
     |
     v
Inspect delivery.status
     |
     v
Inspect providerResponse
```

For a production incident, both logs and metrics should be used together.

---

## 09. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Bash.
- jq.
- AWS credentials.

### Relevant IAM Permissions

```text
sts:GetCallerIdentity

sns:CreateTopic
sns:GetTopicAttributes
sns:SetTopicAttributes
sns:Subscribe
sns:Unsubscribe
sns:ListSubscriptionsByTopic
sns:Publish
sns:ListTagsForResource
sns:DeleteTopic

sqs:CreateQueue
sqs:GetQueueUrl
sqs:GetQueueAttributes
sqs:SetQueueAttributes
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:ListQueueTags
sqs:DeleteQueue

iam:CreateRole
iam:PutRolePolicy
iam:GetRole
iam:GetRolePolicy
iam:PassRole
iam:DeleteRolePolicy
iam:DeleteRole
iam:ListRoleTags

logs:CreateLogGroup
logs:DescribeLogGroups
logs:DescribeLogStreams
logs:FilterLogEvents
logs:PutRetentionPolicy
logs:ListTagsForResource
logs:DeleteLogGroup

cloudwatch:GetMetricStatistics
```

These are relevant AWS operations, not a complete identity policy.

### Safety Requirements

- Use dedicated Lab 08 resources.
- Confirm account and Region.
- Do not change production SQS queue policies.
- Use fabricated messages.
- Keep evidence files out of Git.
- Protect the IAM feedback role.
- Keep logging permissions appropriately scoped.
- Verify ownership before cleanup.
- Delete all temporary AWS resources.

### Project Tag

```text
Project = SNS-Troubleshooting-Lab08
```

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-sns-troubleshooting-labs

mkdir -p 08-sns-delivery-status-investigation

cd 08-sns-delivery-status-investigation

mkdir -p evidence
```

### Step 2 — Verify Tools

```bash
aws --version
jq --version
aws sts get-caller-identity
```

### Step 3 — Configure Environment

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

export ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

export TOPIC_NAME="sns-lab08-order-events"
export QUEUE_NAME="sns-lab08-order-queue"
export ROLE_NAME="sns-lab08-feedback-role"

export PROJECT_TAG="SNS-Troubleshooting-Lab08"

export TOPIC_ARN="arn:aws:sns:${AWS_REGION}:${ACCOUNT_ID}:${TOPIC_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"

export ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/${ROLE_NAME}"

export LOG_GROUP="sns/${AWS_REGION}/${ACCOUNT_ID}/${TOPIC_NAME}"
```

### Step 4 — Verify Variables

```bash
echo "$AWS_REGION"
echo "$ACCOUNT_ID"
echo "$TOPIC_ARN"
echo "$QUEUE_ARN"
echo "$ROLE_ARN"
echo "$LOG_GROUP"
```

### Step 5 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# AWS troubleshooting evidence
evidence/

# Generated policies
feedback-role-policy.json
sqs-policy-correct.json
sqs-policy-faulty.json
queue-attributes.json

# Local resource configuration
lab08-resources.env

# Environment files
.env
.env.*

# Logs and credentials
*.log
*.pem
*.key

# Python
__pycache__/
*.pyc
EOF
```

---

## 11. Verify Existing Resources

### Check SNS Topic

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Check SQS Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

### Check IAM Feedback Role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME"
```

### Check CloudWatch Logs

```bash
aws logs describe-log-groups \
  --log-group-name-prefix "$LOG_GROUP" \
  --region "$AWS_REGION"
```

For a new lab, the resources should not already exist.

If they do, verify ownership before proceeding.

---

## 12. Create SNS Topic and SQS Queue

### Step 1 — Create SNS Topic

```bash
aws sns create-topic \
  --name "$TOPIC_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/topic-created.json
```

### Step 2 — Verify Topic

```bash
jq -e \
  --arg arn "$TOPIC_ARN" \
  '.TopicArn == $arn' \
  evidence/topic-created.json
```

Expected:

```text
true
```

### Step 3 — Save Topic Baseline

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-baseline.json
```

### Step 4 — Create SQS Queue

```bash
aws sqs create-queue \
  --queue-name "$QUEUE_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/queue-created.json
```

### Step 5 — Retrieve Queue URL

```bash
export QUEUE_URL=$(aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 6 — Verify Queue

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names QueueArn \
  --region "$AWS_REGION"
```

---

## 13. Configure Secure SNS-to-SQS Permissions

### Step 1 — Generate Correct Queue Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg topic "$TOPIC_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowSNSLab08Delivery",
        Effect: "Allow",
        Principal: {
          Service: "sns.amazonaws.com"
        },
        Action: "sqs:SendMessage",
        Resource: $queue,
        Condition: {
          ArnEquals: {
            "aws:SourceArn": $topic
          }
        }
      }
    ]
  }' > sqs-policy-correct.json
```

### Step 2 — Prepare Queue Attributes

```bash
jq -n \
  --arg policy "$(jq -c . sqs-policy-correct.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json
```

### Step 3 — Apply Queue Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 4 — Save Applied Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/sqs-policy-baseline.json
```

### Step 5 — Verify

```bash
jq -r '.Attributes.Policy' \
  evidence/sqs-policy-baseline.json |
jq -e \
  --arg topic "$TOPIC_ARN" \
  --arg queue "$QUEUE_ARN" '
  [.Statement[]
   | select(
       .Effect == "Allow"
       and .Principal.Service == "sns.amazonaws.com"
       and .Action == "sqs:SendMessage"
       and .Resource == $queue
       and .Condition.ArnEquals["aws:SourceArn"] == $topic
     )]
  | length == 1
'
```

Expected:

```text
true
```

### Security Finding

SNS can deliver messages to the queue only from the intended topic.

---

## 14. Create the SNS Subscription

### Step 1 — Subscribe SQS

```bash
aws sns subscribe \
  --topic-arn "$TOPIC_ARN" \
  --protocol sqs \
  --notification-endpoint "$QUEUE_ARN" \
  --return-subscription-arn \
  --region "$AWS_REGION" \
  > evidence/subscription-created.json
```

### Step 2 — Capture Subscription ARN

```bash
export SUBSCRIPTION_ARN=$(jq -r \
  '.SubscriptionArn' \
  evidence/subscription-created.json)
```

### Step 3 — List Subscriptions

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-baseline.json
```

### Step 4 — Verify

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [.Subscriptions[]
   | select(
       .Protocol == "sqs"
       and .Endpoint == $queue
       and (.SubscriptionArn | startswith("arn:aws:sns:"))
     )]
  | length == 1
' evidence/subscriptions-baseline.json
```

Expected:

```text
true
```

### Expected Result

The SQS queue is now subscribed to the SNS topic.

The subscription should be confirmed automatically for this same-account configuration.

---

## 15. Create CloudWatch Logs Destination

### Step 1 — Create Log Group

```bash
aws logs create-log-group \
  --log-group-name "$LOG_GROUP" \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION"
```

### Step 2 — Configure Retention

```bash
aws logs put-retention-policy \
  --log-group-name "$LOG_GROUP" \
  --retention-in-days 7 \
  --region "$AWS_REGION"
```

### Step 3 — Verify Log Group

```bash
aws logs describe-log-groups \
  --log-group-name-prefix "$LOG_GROUP" \
  --region "$AWS_REGION" \
  > evidence/log-group-baseline.json
```

### Step 4 — Inspect

```bash
jq '.logGroups[]
  | select(.logGroupName == "'"$LOG_GROUP"'")
  | {
      logGroupName,
      retentionInDays
    }' evidence/log-group-baseline.json
```

Expected:

```text
Retention = 7 days
```

### Log Group Naming

SNS commonly uses a log group prefix based on the Region, account ID, and topic name:

```text
sns/<region>/<account-id>/<topic-name>
```

When investigating, discover any SNS-generated log groups under the topic's prefix rather than assuming every event is stored in one fixed stream.

---

## 16. Create the SNS Feedback IAM Role

### Step 1 — Create Trust Policy

Create `sns-feedback-trust.json`:

```bash
cat > sns-feedback-trust.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "sns.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF
```

### Step 2 — Create Role

```bash
aws iam create-role \
  --role-name "$ROLE_NAME" \
  --assume-role-policy-document file://sns-feedback-trust.json \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  > evidence/feedback-role-created.json
```

### Step 3 — Generate Scoped Log Permissions

```bash
jq -n \
  --arg group "arn:aws:logs:${AWS_REGION}:${ACCOUNT_ID}:log-group:${LOG_GROUP}" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "CreateLab08LogGroup",
        Effect: "Allow",
        Action: "logs:CreateLogGroup",
        Resource: $group
      },
      {
        Sid: "WriteLab08DeliveryLogs",
        Effect: "Allow",
        Action: [
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ],
        Resource: ($group + ":*")
      }
    ]
  }' > feedback-role-policy.json
```

The permissions are scoped to the expected lab log group. If AWS creates a distinct suffix-named log group for delivery feedback, review the actual destination and adjust the resource scope safely rather than granting unrestricted access without investigation.

### Step 4 — Attach Inline Policy

```bash
aws iam put-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "SNSLab08DeliveryLogs" \
  --policy-document file://feedback-role-policy.json
```

### Step 5 — Verify IAM Role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME" \
  > evidence/feedback-role-details.json
```

### Step 6 — Verify Inline Policy

```bash
aws iam get-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "SNSLab08DeliveryLogs" \
  > evidence/feedback-role-permissions.json
```

### Step 7 — Inspect

```bash
jq '.PolicyDocument' \
  evidence/feedback-role-permissions.json
```

### IAM Permissions Summary

| Permission | Purpose |
|---|---|
| sts:AssumeRole | SNS assumes feedback role |
| logs:CreateLogGroup | Creates authorized log group |
| logs:CreateLogStream | Creates delivery log streams |
| logs:PutLogEvents | Writes delivery feedback |

### Security Finding

SNS uses a dedicated role to send diagnostic records to CloudWatch Logs.

---

## 17. Enable SNS Delivery Status Logging

### Step 1 — Enable Success Feedback

```bash
aws sns set-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --attribute-name SQSSuccessFeedbackRoleArn \
  --attribute-value "$ROLE_ARN" \
  --region "$AWS_REGION"
```

### Step 2 — Set Success Sampling Rate

```bash
aws sns set-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --attribute-name SQSSuccessFeedbackSampleRate \
  --attribute-value "100" \
  --region "$AWS_REGION"
```

### Step 3 — Enable Failure Feedback

```bash
aws sns set-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --attribute-name SQSFailureFeedbackRoleArn \
  --attribute-value "$ROLE_ARN" \
  --region "$AWS_REGION"
```

### Step 4 — Retrieve Topic Attributes

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-logging-enabled.json
```

### Step 5 — Inspect Logging Configuration

```bash
jq '.Attributes | {
  SQSSuccessFeedbackRoleArn,
  SQSFailureFeedbackRoleArn,
  SQSSuccessFeedbackSampleRate
}' evidence/topic-logging-enabled.json
```

### Step 6 — Validate

```bash
jq -e \
  --arg role "$ROLE_ARN" '
  .Attributes.SQSSuccessFeedbackRoleArn == $role
  and .Attributes.SQSFailureFeedbackRoleArn == $role
  and .Attributes.SQSSuccessFeedbackSampleRate == "100"
' evidence/topic-logging-enabled.json
```

Expected:

```text
true
```

### Important Propagation Note

IAM roles and SNS feedback settings can require time to become effective.

If delivery succeeds but no logging record appears, investigate the feedback role and logging configuration before diagnosing the delivery itself as unsuccessful.

---

## 18. Establish Healthy Delivery Baseline

### Step 1 — Publish ORD-8001

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-8001","status":"BASELINE"}' \
  --region "$AWS_REGION" \
  > evidence/baseline-publish.json
```

### Step 2 — Capture MessageId

```bash
export BASELINE_MESSAGE_ID=$(jq -r \
  '.MessageId' \
  evidence/baseline-publish.json)

echo "$BASELINE_MESSAGE_ID"
```

### Step 3 — Receive Message from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/baseline-receive.json
```

Repeat the receive operation if necessary.

### Step 4 — Verify ORD-8001

```bash
jq -e '
  [.Messages[]?
   | .Body | fromjson
   | .Message | fromjson
   | select(.order_id == "ORD-8001")]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

### Step 5 — Verify the MessageId

```bash
jq -e \
  --arg id "$BASELINE_MESSAGE_ID" '
  [.Messages[]?
   | .Body | fromjson
   | select(.MessageId == $id)]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

### Step 6 — Extract Receipt Handle

```bash
export BASELINE_RECEIPT=$(jq -r \
  --arg id "$BASELINE_MESSAGE_ID" '
  .Messages[]?
  | select((.Body | fromjson | .MessageId) == $id)
  | .ReceiptHandle
' evidence/baseline-receive.json)
```

### Step 7 — Delete Verified Message

```bash
test -n "$BASELINE_RECEIPT" || {
  echo "Baseline message not received."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$BASELINE_RECEIPT" \
  --region "$AWS_REGION"
```

### Baseline Findings

| Check | Expected Result |
|---|---|
| SNS Topic | Healthy |
| Subscription | Confirmed |
| SQS Queue | Healthy |
| Queue Policy | Correct |
| Publish ORD-8001 | Successful |
| SQS Receipt | Verified |
| SNS MessageId | Matches SQS envelope |

---

## 19. Investigate Successful Delivery Logs

### Step 1 — List Log Streams

```bash
aws logs describe-log-streams \
  --log-group-name "$LOG_GROUP" \
  --region "$AWS_REGION" \
  > evidence/log-streams-baseline.json
```

### Step 2 — Inspect Stream Names

```bash
jq -r '.logStreams[]?.logStreamName' \
  evidence/log-streams-baseline.json
```

### Step 3 — Query the Baseline MessageId

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --filter-pattern "$BASELINE_MESSAGE_ID" \
  --region "$AWS_REGION" \
  > evidence/baseline-delivery-logs.json
```

### Step 4 — Inspect Raw Records

```bash
jq '.events[]?.message' \
  evidence/baseline-delivery-logs.json
```

### Step 5 — Parse Records

```bash
jq '
  .events[]?
  | .message
  | fromjson?
' evidence/baseline-delivery-logs.json
```

### Step 6 — Verify SUCCESS Status

```bash
jq -e \
  --arg id "$BASELINE_MESSAGE_ID" '
  [.events[]?
   | .message
   | fromjson?
   | select(
       .notification.messageId == $id
       and .status == "SUCCESS"
     )]
  | length > 0
' evidence/baseline-delivery-logs.json
```

Expected after delivery status logging becomes active:

```text
true
```

If the log is delayed, refresh the query. The successful SQS receipt remains independent evidence.

### Success Evidence

| Evidence | Meaning |
|---|---|
| Publish MessageId | SNS accepted message |
| SQS MessageId correlation | Destination received message |
| SUCCESS delivery log | SNS recorded successful delivery |
| Provider response | Destination response details |

---

## 20. Fault Injection — Incorrect SQS SourceArn

### Objective

Introduce an SQS queue policy condition that prevents the actual SNS topic from delivering notifications.

### Step 1 — Define Incorrect Topic ARN

```bash
export WRONG_TOPIC_ARN="arn:aws:sns:${AWS_REGION}:${ACCOUNT_ID}:sns-lab08-wrong-topic"
```

### Step 2 — Generate Faulty Queue Policy

```bash
jq \
  --arg wrong "$WRONG_TOPIC_ARN" \
  '.Statement |= map(
    if .Sid == "AllowSNSLab08Delivery"
    then .Condition.ArnEquals["aws:SourceArn"] = $wrong
    else .
    end
  )' \
  sqs-policy-correct.json \
  > sqs-policy-faulty.json
```

### Step 3 — Inspect Faulty Policy

```bash
jq . sqs-policy-faulty.json
```

### Step 4 — Validate Mismatch

```bash
jq -e \
  --arg wrong "$WRONG_TOPIC_ARN" '
  [.Statement[]
   | select(
       .Sid == "AllowSNSLab08Delivery"
       and .Condition.ArnEquals["aws:SourceArn"] == $wrong
     )]
  | length == 1
' sqs-policy-faulty.json
```

Expected:

```text
true
```

### Step 5 — Apply Faulty Policy

```bash
jq -n \
  --arg policy "$(jq -c . sqs-policy-faulty.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json

aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 6 — Capture Fault State

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/faulty-policy-applied.json
```

### Step 7 — Verify Applied Policy

```bash
jq -r '.Attributes.Policy' \
  evidence/faulty-policy-applied.json |
jq -e \
  --arg wrong "$WRONG_TOPIC_ARN" '
  [.Statement[]
   | select(
       .Sid == "AllowSNSLab08Delivery"
       and .Condition.ArnEquals["aws:SourceArn"] == $wrong
     )]
  | length == 1
'
```

Expected:

```text
true
```

### Fault Architecture

```text
SNS Topic: sns-lab08-order-events
                 |
                 v
        Active Subscription
                 |
                 v
          SQS Queue Policy
                 |
                 v
Allowed SourceArn: sns-lab08-wrong-topic
                 |
                 X
          Condition Mismatch
                 |
                 v
         Delivery Not Authorized
```

### Important Note

SQS policy updates can take time to propagate.

Confirm the new policy before publishing the fault message and allow propagation before interpreting delivery behavior.

---

## 21. Reproduce the Delivery Failure

### Step 1 — Record Fault Time

```bash
export FAULT_START=$(date -u '+%Y-%m-%dT%H:%M:%SZ')

printf '%s\n' "$FAULT_START" \
  > evidence/fault-start.txt
```

### Step 2 — Verify Subscription Remains Active

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-during-fault.json
```

### Step 3 — Validate Subscription

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [.Subscriptions[]
   | select(
       .Protocol == "sqs"
       and .Endpoint == $queue
       and (.SubscriptionArn | startswith("arn:aws:sns:"))
     )]
  | length == 1
' evidence/subscriptions-during-fault.json
```

Expected:

```text
true
```

### Step 4 — Publish ORD-8002

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-8002","status":"FAULT"}' \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json
```

### Step 5 — Capture Fault MessageId

```bash
export FAULT_MESSAGE_ID=$(jq -r \
  '.MessageId' \
  evidence/fault-publish.json)

echo "$FAULT_MESSAGE_ID"
```

### Step 6 — Poll SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-receive.json
```

### Step 7 — Inspect

```bash
jq . evidence/fault-receive.json
```

A possible empty response:

```json
{}
```

### Step 8 — Check for ORD-8002

```bash
jq -e '
  [.Messages[]?
   | .Body | fromjson?
   | .Message | fromjson?
   | select(.order_id == "ORD-8002")]
  | length == 0
' evidence/fault-receive.json
```

Expected during the fully active faulty policy:

```text
true
```

### Evidence Limitation

A single empty SQS ReceiveMessage response doesn't prove permanent message loss.

The active queue policy and delivery status logs provide stronger evidence.

---

## 22. Investigate Failure Delivery Logs

### Step 1 — Search for Fault MessageId

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --filter-pattern "$FAULT_MESSAGE_ID" \
  --region "$AWS_REGION" \
  > evidence/failure-delivery-logs.json
```

### Step 2 — Inspect Raw Records

```bash
jq '.events[]?.message' \
  evidence/failure-delivery-logs.json
```

### Step 3 — Parse Delivery Status

```bash
jq '
  .events[]?
  | .message
  | fromjson?
  | {
      status,
      messageId: .notification.messageId,
      destination: .delivery.destination,
      providerResponse: .delivery.providerResponse
    }
' evidence/failure-delivery-logs.json
```

### Step 4 — Verify FAILURE Status

```bash
jq -e \
  --arg id "$FAULT_MESSAGE_ID" '
  [.events[]?
   | .message
   | fromjson?
   | select(
       .notification.messageId == $id
       and .status == "FAILURE"
     )]
  | length > 0
' evidence/failure-delivery-logs.json
```

Expected if SNS has recorded the failure:

```text
true
```

### Step 5 — Inspect Provider Response

```bash
jq -r \
  --arg id "$FAULT_MESSAGE_ID" '
  .events[]?
  | .message
  | fromjson?
  | select(.notification.messageId == $id)
  | .delivery.providerResponse
' evidence/failure-delivery-logs.json
```

The provider response can help identify authorization problems, missing queues, and other destination-specific issues.

### Step 6 — Discover Related SNS Log Groups

```bash
aws logs describe-log-groups \
  --log-group-name-prefix "$LOG_GROUP" \
  --region "$AWS_REGION" \
  > evidence/topic-log-groups.json
```

### Step 7 — Inspect Group Names

```bash
jq -r '.logGroups[]?.logGroupName' \
  evidence/topic-log-groups.json
```

### Step 8 — Search Matching Groups

```bash
while IFS= read -r GROUP; do

  echo "Checking: $GROUP"

  aws logs filter-log-events \
    --log-group-name "$GROUP" \
    --filter-pattern "$FAULT_MESSAGE_ID" \
    --region "$AWS_REGION" \
    --query 'events[].message' \
    --output text

done < <(
  jq -r '.logGroups[]?.logGroupName' \
    evidence/topic-log-groups.json
)
```

### Investigation Note

SNS failure logs may not appear immediately because of delivery processing and log ingestion delays.

If logging is absent, inspect the IAM feedback role, log group permissions, SNS topic feedback attributes, and actual delivery state.

Do not assume that missing logs prove delivery success.

### Fault Findings

| Evidence | Expected Interpretation |
|---|---|
| SNS Publish | Accepted |
| Subscription | Confirmed |
| SQS Queue | Available |
| Queue SourceArn | Incorrect |
| SQS Message | Not observed during fault |
| Delivery Log | FAILURE if logged |
| Provider Response | Destination diagnostic |
| Root Cause | SQS policy authorization |

---

## 23. MessageId Correlation and Incident Evidence

### Importance of MessageId

Every SNS Publish response contains a MessageId.

Engineers can use the MessageId to investigate a specific notification.

### Correlation Workflow

```text
SNS Publish
     |
     v
Capture MessageId
     |
     v
Search CloudWatch Logs
     |
     v
Find Matching notification.messageId
     |
     v
Inspect status
     |
     v
Inspect providerResponse
     |
     v
Determine Delivery Outcome
```

### Step 1 — Compare Baseline and Fault IDs

```bash
echo "Baseline: $BASELINE_MESSAGE_ID"
echo "Fault:    $FAULT_MESSAGE_ID"
```

### Step 2 — Generate Incident Summary

```bash
jq -n \
  --arg topic "$TOPIC_ARN" \
  --arg queue "$QUEUE_ARN" \
  --arg baseline "$BASELINE_MESSAGE_ID" \
  --arg fault "$FAULT_MESSAGE_ID" \
  '{
    incident_id: "INC-SNS-008",
    topic_arn: $topic,
    destination_queue: $queue,
    baseline_message_id: $baseline,
    fault_message_id: $fault,
    suspected_root_cause: "SQS queue policy SourceArn mismatch"
  }' > evidence/incident-summary.json
```

### Step 3 — Inspect Evidence

```bash
jq . evidence/incident-summary.json
```

### Evidence Table

| Evidence | Purpose |
|---|---|
| baseline-publish.json | Successful SNS publication |
| baseline-receive.json | Healthy SQS delivery |
| baseline-delivery-logs.json | SNS SUCCESS feedback |
| faulty-policy-applied.json | Faulty destination authorization |
| fault-publish.json | Failed-delivery test publication |
| fault-receive.json | Destination observation |
| failure-delivery-logs.json | SNS failure feedback if recorded |
| incident-summary.json | MessageId correlation |

### Production Lesson

MessageId correlation improves incident investigations by connecting a specific publication to its destination outcome.

---

## 24. Root Cause Analysis — Five Whys

### Primary Root Cause

The SQS queue resource policy referenced an incorrect SNS topic ARN.

This caused the Allow statement's SourceArn condition to fail for notifications originating from the actual topic.

### Five Whys

**Why 1 — Why wasn't ORD-8002 delivered?**

SNS couldn't successfully deliver the notification to SQS.

**Why 2 — Why was delivery unsuccessful?**

The SQS queue policy did not authorize the request from the real SNS topic.

**Why 3 — Why didn't the policy authorize the request?**

The SourceArn condition referenced a different topic.

**Why 4 — Why didn't SNS Publish return an error?**

SNS publishing and destination delivery are separate operations.

**Why 5 — How could this incident be detected earlier?**

Configure SNS delivery status logging, monitor failed deliveries, validate queue policies, and perform end-to-end tests after infrastructure changes.

### Root Cause Diagram

```text
SQS Queue Policy Modified
          |
          v
Incorrect SourceArn
          |
          v
SNS Attempts Delivery
          |
          v
Queue Policy Condition Fails
          |
          v
Delivery Not Authorized
          |
          v
Notification Missing
          |
          v
CloudWatch Delivery Failure Evidence
```

### Root Cause Classification

| Category | Finding |
|---|---|
| Primary Service | SNS |
| Destination Service | SQS |
| Failed Action | sqs:SendMessage |
| Faulty Component | SQS Queue Policy |
| Incorrect Condition | aws:SourceArn |
| Authorization | Implicit Deny |
| SNS Subscription | Confirmed |
| Investigation | Delivery status logs |
| Remediation | Restore correct SQS policy |

---

## 25. Remediation — Restore Correct SQS Policy

### Step 1 — Validate Healthy Policy

```bash
jq -e \
  --arg topic "$TOPIC_ARN" '
  [.Statement[]
   | select(
       .Sid == "AllowSNSLab08Delivery"
       and .Condition.ArnEquals["aws:SourceArn"] == $topic
     )]
  | length == 1
' sqs-policy-correct.json
```

Expected:

```text
true
```

### Step 2 — Restore Policy

```bash
jq -n \
  --arg policy "$(jq -c . sqs-policy-correct.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json

aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Restored Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-restored.json
```

### Step 4 — Verify SourceArn

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-restored.json |
jq -e \
  --arg topic "$TOPIC_ARN" '
  [.Statement[]
   | select(
       .Sid == "AllowSNSLab08Delivery"
       and .Condition.ArnEquals["aws:SourceArn"] == $topic
     )]
  | length == 1
'
```

Expected:

```text
true
```

### Remediation Finding

The destination queue is again authorized to receive messages from the intended SNS topic.

No subscription recreation is required.

---

## 26. Recovery Verification — Publish ORD-8003

### Step 1 — Publish Recovery Message

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-8003","status":"RECOVERY"}' \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 2 — Capture Recovery MessageId

```bash
export RECOVERY_MESSAGE_ID=$(jq -r \
  '.MessageId' \
  evidence/recovery-publish.json)

echo "$RECOVERY_MESSAGE_ID"
```

### Step 3 — Receive from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/recovery-receive.json
```

Repeat if the message isn't immediately available.

### Step 4 — Verify ORD-8003

```bash
jq -e '
  [.Messages[]?
   | .Body | fromjson
   | .Message | fromjson
   | select(.order_id == "ORD-8003")]
  | length > 0
' evidence/recovery-receive.json
```

Expected:

```text
true
```

### Step 5 — Verify MessageId

```bash
jq -e \
  --arg id "$RECOVERY_MESSAGE_ID" '
  [.Messages[]?
   | .Body | fromjson
   | select(.MessageId == $id)]
  | length > 0
' evidence/recovery-receive.json
```

Expected:

```text
true
```

### Step 6 — Query Recovery Delivery Logs

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --filter-pattern "$RECOVERY_MESSAGE_ID" \
  --region "$AWS_REGION" \
  > evidence/recovery-delivery-logs.json
```

### Step 7 — Inspect Delivery Outcome

```bash
jq '
  .events[]?
  | .message
  | fromjson?
  | {
      status,
      messageId: .notification.messageId,
      destination: .delivery.destination,
      providerResponse: .delivery.providerResponse
    }
' evidence/recovery-delivery-logs.json
```

### Step 8 — Verify SUCCESS Status

```bash
jq -e \
  --arg id "$RECOVERY_MESSAGE_ID" '
  [.events[]?
   | .message
   | fromjson?
   | select(
       .notification.messageId == $id
       and .status == "SUCCESS"
     )]
  | length > 0
' evidence/recovery-delivery-logs.json
```

Expected after logging is available:

```text
true
```

### Step 9 — Delete Only the Verified Recovery Message

```bash
export RECOVERY_RECEIPT=$(jq -r \
  --arg id "$RECOVERY_MESSAGE_ID" '
  .Messages[]?
  | select((.Body | fromjson | .MessageId) == $id)
  | .ReceiptHandle
' evidence/recovery-receive.json)

test -n "$RECOVERY_RECEIPT" || {
  echo "Recovery message not received."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$RECOVERY_RECEIPT" \
  --region "$AWS_REGION"
```

### Recovery Comparison

| Check | Baseline | Fault | Recovery |
|---|---|---|---|
| SNS Publish | Successful | Successful | Successful |
| Subscription | Confirmed | Confirmed | Confirmed |
| Queue Policy | Correct | Incorrect | Correct |
| SQS Receipt | ORD-8001 | Not observed | ORD-8003 |
| Delivery Log | SUCCESS | FAILURE if recorded | SUCCESS |
| Root Cause | None | SourceArn mismatch | Resolved |

### Retry Consideration

ORD-8002 could be delivered after remediation if SNS still has pending delivery attempts.

Do not assume it was permanently discarded.

When recovery involves republishing business events, use an authoritative event source and idempotent downstream processing.

---

## 27. CloudWatch Metrics, Security, and Cost Management

### Relevant SNS Metrics

| Metric | Purpose |
|---|---|
| NumberOfMessagesPublished | SNS accepted publications |
| NumberOfNotificationsDelivered | Successful notifications |
| NumberOfNotificationsFailed | Terminal delivery failures |
| NumberOfNotificationsFilteredOut | Notifications excluded by filtering |

### Step 1 — Define Monitoring Window

```bash
export START_TIME=$(date -u -d '60 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 2 — Retrieve Published Metrics

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/SNS \
  --metric-name NumberOfMessagesPublished \
  --dimensions Name=TopicName,Value="$TOPIC_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/messages-published.json
```

### Step 3 — Retrieve Successful Delivery Metrics

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/SNS \
  --metric-name NumberOfNotificationsDelivered \
  --dimensions Name=TopicName,Value="$TOPIC_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/notifications-delivered.json
```

### Step 4 — Retrieve Failed Delivery Metrics

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/SNS \
  --metric-name NumberOfNotificationsFailed \
  --dimensions Name=TopicName,Value="$TOPIC_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/notifications-failed.json
```

### Step 5 — Inspect Metrics

```bash
jq . evidence/messages-published.json

jq . evidence/notifications-delivered.json

jq . evidence/notifications-failed.json
```

### Metrics Interpretation

SNS metrics are aggregated and may arrive with a delay.

A successful Publish doesn't guarantee delivery.

The failure metric generally reflects notifications whose delivery ultimately failed after applicable attempts, not every individual unsuccessful attempt.

### Cloud Security Considerations

**Least Privilege:** Scope the feedback role to the intended CloudWatch Logs resources.

**Trust Policy:** Allow SNS to assume the dedicated feedback role.

**SQS Authorization:** Keep the queue policy restricted to the intended SNS topic.

**Log Protection:** Avoid publicly exposing delivery logs containing infrastructure identifiers.

**Log Retention:** Use an appropriate retention period. This lab uses seven days.

**Monitoring:** Combine delivery logs with CloudWatch metrics and SQS evidence.

**Incident Correlation:** Use SNS MessageIds to investigate individual notifications.

**Failure Recovery:** Consider subscription dead-letter queues for messages that cannot be delivered.

### Cost Management

| Resource | Cost Consideration |
|---|---|
| SNS Topic | Publish and delivery usage |
| SQS Queue | API request usage |
| CloudWatch Logs | Ingestion and storage |
| IAM Feedback Role | No separate standard role charge |
| CloudWatch Metrics | Applicable metric usage |

For production topics, 100% success logging may create significant log volume.

Sampling can reduce successful-delivery logging costs, while failures remain important for incident investigation.

---

## 28. Save Environment and Cleanup

### Step 1 — Save Variables

```bash
cat > lab08-resources.env <<EOF
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export ACCOUNT_ID="$ACCOUNT_ID"
export TOPIC_NAME="$TOPIC_NAME"
export TOPIC_ARN="$TOPIC_ARN"
export QUEUE_NAME="$QUEUE_NAME"
export QUEUE_ARN="$QUEUE_ARN"
export QUEUE_URL="$QUEUE_URL"
export ROLE_NAME="$ROLE_NAME"
export ROLE_ARN="$ROLE_ARN"
export LOG_GROUP="$LOG_GROUP"
export SUBSCRIPTION_ARN="$SUBSCRIPTION_ARN"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab08-resources.env
```

### Step 2 — Restore Later

```bash
source lab08-resources.env
```

### Step 3 — Verify SNS Topic Tag

```bash
aws sns list-tags-for-resource \
  --resource-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 4 — Verify SQS Queue Tag

```bash
aws sqs list-queue-tags \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Step 5 — Verify IAM Role Tag

```bash
aws iam list-role-tags \
  --role-name "$ROLE_NAME"
```

### Step 6 — Verify CloudWatch Log Group Tag

```bash
aws logs list-tags-for-resource \
  --resource-arn \
  "arn:aws:logs:${AWS_REGION}:${ACCOUNT_ID}:log-group:${LOG_GROUP}" \
  --region "$AWS_REGION"
```

Confirm that the resources belong to:

```text
SNS-Troubleshooting-Lab08
```

### Step 7 — Save Final Delivery Evidence

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --region "$AWS_REGION" \
  > evidence/final-delivery-logs.json
```

### Step 8 — Remove SNS Subscription

```bash
aws sns unsubscribe \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION"
```

### Step 9 — Delete SNS Topic

```bash
aws sns delete-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 10 — Delete SQS Queue

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Step 11 — List Lab Log Groups

```bash
aws logs describe-log-groups \
  --log-group-name-prefix "$LOG_GROUP" \
  --region "$AWS_REGION" \
  > evidence/log-groups-before-cleanup.json
```

### Step 12 — Inspect Exact Names

```bash
jq -r '.logGroups[]?.logGroupName' \
  evidence/log-groups-before-cleanup.json
```

### Step 13 — Delete Verified Lab Log Groups

After verifying that each matching group belongs exclusively to this lab:

```bash
while IFS= read -r GROUP; do

  echo "Deleting lab log group: $GROUP"

  aws logs delete-log-group \
    --log-group-name "$GROUP" \
    --region "$AWS_REGION"

done < <(
  jq -r '.logGroups[]?.logGroupName' \
    evidence/log-groups-before-cleanup.json
)
```

### Step 14 — Delete Feedback Role Inline Policy

```bash
aws iam delete-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-name "SNSLab08DeliveryLogs"
```

### Step 15 — Delete Feedback Role

```bash
aws iam delete-role \
  --role-name "$ROLE_NAME"
```

### Step 16 — Verify Cleanup

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

```bash
aws iam get-role \
  --role-name "$ROLE_NAME"
```

Expected: resource-not-found responses after deletion.

### Cleanup Summary

| Resource | Expected Final State |
|---|---|
| SNS Topic | Deleted |
| SNS Subscription | Removed |
| SQS Queue | Deleted |
| IAM Feedback Role | Deleted |
| IAM Inline Policy | Deleted |
| CloudWatch Log Groups | Deleted |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-SNS-008 |
| AWS Services | SNS, SQS, IAM, CloudWatch |
| Region | us-east-1 |
| SNS Topic | sns-lab08-order-events |
| SQS Queue | sns-lab08-order-queue |
| Feedback Role | sns-lab08-feedback-role |
| Fault Type | Delivery authorization |
| Incorrect Condition | aws:SourceArn |
| Baseline Message | ORD-8001 |
| Fault Message | ORD-8002 |
| Recovery Message | ORD-8003 |
| Investigation | SNS delivery status logs |
| Root Cause | Incorrect SQS queue policy |
| Remediation | Restore correct policy |
| Verification | SQS receipt and delivery feedback |
| Incident Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured WSL2 Ubuntu |
| SNS Setup | Created topic |
| SQS Setup | Created queue |
| Authorization | Applied secure queue policy |
| Subscription | Connected SNS to SQS |
| Observability | Created IAM feedback role |
| Logging | Enabled delivery feedback |
| Baseline | Delivered ORD-8001 |
| Success Investigation | Captured SUCCESS feedback |
| Fault Injection | Changed queue SourceArn |
| Detection | ORD-8002 not received |
| Failure Investigation | Inspected delivery logs |
| Root Cause | SQS policy mismatch |
| Remediation | Restored queue policy |
| Recovery | Delivered ORD-8003 |
| Verification | Correlated SUCCESS record |
| Monitoring | Reviewed CloudWatch metrics |
| Cleanup | Removed temporary resources |

This timeline represents the simulated lab sequence, not actual measured timestamps.

### Interview Questions and Answers

**Q1. What is SNS delivery status logging?**

A feature that records successful and failed notification delivery information in CloudWatch Logs.

**Q2. Why isn't a successful SNS Publish response enough?**

It confirms publication acceptance, not successful delivery to a specific subscriber.

**Q3. What is SQSSuccessFeedbackRoleArn?**

An IAM role SNS uses to write successful SQS delivery feedback.

**Q4. What is SQSFailureFeedbackRoleArn?**

An IAM role SNS uses to record unsuccessful SQS delivery feedback.

**Q5. What does SQSSuccessFeedbackSampleRate control?**

The percentage of successful deliveries selected for logging.

**Q6. Why does SNS need an IAM feedback role?**

SNS assumes the role to write delivery records into CloudWatch Logs.

**Q7. What trust principal should the feedback role use?**

`sns.amazonaws.com`.

**Q8. Which CloudWatch Logs permissions are relevant?**

CreateLogGroup, CreateLogStream, and PutLogEvents.

**Q9. What information appears in delivery feedback?**

Notification identification, destination, status, and provider response information.

**Q10. What does providerResponse help explain?**

How the destination responded to the delivery attempt.

**Q11. How can you correlate SNS Publish with delivery feedback?**

Using the SNS MessageId.

**Q12. What is the difference between SNS logs and metrics?**

Logs provide per-notification detail; metrics provide aggregated measurements.

**Q13. Why might a delivery failure not appear immediately in CloudWatch Logs?**

Delivery handling, retries, feedback-role permissions, and log ingestion can affect when records appear.

**Q14. Why would SQS reject an SNS notification?**

The queue policy may not authorize the actual SNS topic.

**Q15. What does aws:SourceArn do?**

It restricts service-to-service authorization to the intended source resource.

**Q16. What is an implicit deny?**

An authorization failure where no applicable Allow statement grants the requested action.

**Q17. What is the difference between SNS delivery logging and an SNS subscription DLQ?**

Logging records delivery outcomes. A subscription DLQ retains notifications that SNS cannot successfully deliver after applicable attempts.

**Q18. Why is 100% success logging not always recommended?**

High-volume systems may generate significant logging costs.

**Q19. How would you prevent this incident?**

Use infrastructure as code, review resource policies, monitor deliveries, and perform end-to-end testing.

**Q20. How would you describe this lab in an interview?**

I created an Amazon SNS-to-SQS messaging integration and configured SNS delivery status logging using a dedicated IAM feedback role.

I enabled successful and failed delivery feedback in CloudWatch Logs and configured 100% successful-delivery sampling for the lab.

I published a baseline event, verified that it arrived in SQS, and correlated the SNS MessageId with a SUCCESS delivery record.

Next, I deliberately changed the queue policy SourceArn to reference an incorrect SNS topic.

SNS continued accepting messages, but the queue could no longer authorize the delivery requests.

I investigated the topic, subscription, queue resource policy, CloudWatch Logs, and delivery feedback.

I identified the incorrect SQS SourceArn as the root cause.

I restored the correct policy, published a recovery message, verified successful SQS receipt, and checked the corresponding delivery status.

Finally, I reviewed monitoring, IAM least privilege, logging security, costs, and cleanup.

This demonstrated AWS messaging observability, service-to-service authorization troubleshooting, root cause analysis, and production incident investigation.

---

## 30. Repository Structure, Lessons Learned, and Final Outcome

### Repository Structure

```text
aws-sns-troubleshooting-labs/
│
├── README.md
├── .gitignore
│
├── 01-sns-publish-accessdenied/
│   └── README.md
│
├── 02-email-subscription-not-confirmed/
│   └── README.md
│
├── 03-sns-notification-not-delivered/
│   └── README.md
│
├── 04-sns-topic-policy-misconfiguration/
│   └── README.md
│
├── 05-sns-to-sqs-delivery-failure/
│   └── README.md
│
├── 06-sns-message-filter-misconfiguration/
│   └── README.md
│
├── 07-sns-to-lambda-invocation-failure/
│   └── README.md
│
└── 08-sns-delivery-status-investigation/
    ├── README.md
    ├── .gitignore
    ├── sns-feedback-trust.json
    ├── feedback-role-policy.json
    ├── sqs-policy-correct.json
    ├── sqs-policy-faulty.json
    ├── queue-attributes.json
    ├── lab08-resources.env
    │
    └── evidence/
        ├── topic-created.json
        ├── topic-baseline.json
        ├── queue-created.json
        ├── sqs-policy-baseline.json
        ├── subscription-created.json
        ├── subscriptions-baseline.json
        ├── log-group-baseline.json
        ├── feedback-role-created.json
        ├── feedback-role-details.json
        ├── feedback-role-permissions.json
        ├── topic-logging-enabled.json
        ├── baseline-publish.json
        ├── baseline-receive.json
        ├── log-streams-baseline.json
        ├── baseline-delivery-logs.json
        ├── faulty-policy-applied.json
        ├── fault-start.txt
        ├── subscriptions-during-fault.json
        ├── fault-publish.json
        ├── fault-receive.json
        ├── failure-delivery-logs.json
        ├── topic-log-groups.json
        ├── incident-summary.json
        ├── queue-policy-restored.json
        ├── recovery-publish.json
        ├── recovery-receive.json
        ├── recovery-delivery-logs.json
        ├── messages-published.json
        ├── notifications-delivered.json
        ├── notifications-failed.json
        ├── final-delivery-logs.json
        └── log-groups-before-cleanup.json
```

### Recommended Public GitHub Structure

```text
08-sns-delivery-status-investigation/
├── README.md
├── .gitignore
└── sns-feedback-trust.json
```

Account-specific policies, local environment variables, and AWS evidence are excluded from Git by default.

All necessary commands to recreate those files are documented in this README.

### Recommended `.gitignore`

```gitignore
# Private AWS evidence
evidence/

# Generated AWS policies
feedback-role-policy.json
sqs-policy-correct.json
sqs-policy-faulty.json
queue-attributes.json

# Local resource variables
lab08-resources.env

# Environment and credentials
.env
.env.*
*.log
*.pem
*.key

# Python
__pycache__/
*.pyc
.venv/
```

### Skills Demonstrated

- Amazon SNS.
- Amazon SQS.
- SNS delivery status logging.
- CloudWatch Logs.
- CloudWatch metrics.
- SNS success feedback.
- SNS failure feedback.
- Feedback sample rates.
- IAM service trust policies.
- IAM inline policies.
- SNS service principals.
- CloudWatch Logs permissions.
- SQS resource-based policies.
- `sqs:SendMessage`.
- `aws:SourceArn`.
- SNS Publish.
- SNS Subscribe.
- SNS MessageId correlation.
- SUCCESS and FAILURE records.
- Provider response investigation.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq.
- Controlled fault injection.
- Production log analysis.
- Authorization troubleshooting.
- Root cause analysis.
- Least-privilege remediation.
- Cloud security engineering.
- AWS cleanup.

### Lessons Learned

This lab demonstrates how SNS delivery status logging improves troubleshooting of event-driven applications.

We created an SNS topic and SQS queue, configured a secure delivery policy, and established a confirmed subscription.

We created a dedicated IAM feedback role and enabled successful and failed delivery logging.

We published ORD-8001 and verified successful delivery using SQS message receipt and SNS feedback.

Next, we deliberately introduced an incorrect SourceArn condition in the queue policy.

SNS accepted ORD-8002, but the SQS queue could no longer authorize the intended delivery.

We investigated the queue policy, CloudWatch Logs, and MessageId correlation to identify the authorization problem.

We restored the correct policy and verified the successful delivery of ORD-8003.

Finally, we reviewed CloudWatch metrics, security controls, logging permissions, cost considerations, and resource cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-SNS-008 |
| Scenario | SNS Delivery Status Investigation |
| SNS Topic | sns-lab08-order-events |
| SQS Queue | sns-lab08-order-queue |
| AWS Region | us-east-1 |
| IAM Feedback Role | sns-lab08-feedback-role |
| Success Logging | Enabled |
| Failure Logging | Enabled |
| Success Sample Rate | 100% |
| Baseline Message | ORD-8001 |
| Baseline Delivery | Successful |
| Baseline Feedback | SUCCESS |
| Fault Injection | Incorrect SourceArn |
| Fault Message | ORD-8002 |
| Fault Delivery | Not authorized |
| Fault Feedback | FAILURE if recorded |
| Root Cause | SQS queue policy mismatch |
| Remediation | Restore correct policy |
| Recovery Message | ORD-8003 |
| Recovery Delivery | Successful |
| Recovery Feedback | SUCCESS |
| Monitoring | Investigated |
| Security Review | Covered |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon SNS delivery status logging is an important troubleshooting capability for event-driven architectures.

A successful SNS Publish response does not guarantee delivery to a subscribed endpoint.

Cloud Engineers and Cloud Security Engineers need visibility into the complete delivery process, including publication, subscription configuration, destination authorization, delivery responses, and actual message receipt.

This lab demonstrates how to configure SNS delivery feedback logging, investigate failed notifications, correlate message identifiers, identify authorization problems, restore delivery, and verify recovery.

**Key Takeaway:** Use SNS delivery status logs, MessageId correlation, CloudWatch metrics, and destination evidence together to investigate whether an SNS notification was successfully delivered and why failures occurred.

---

## Official AWS Documentation

- [Amazon SNS Developer Guide](https://docs.aws.amazon.com/sns/latest/dg/welcome.html)
- [Configuring SNS Delivery Status Logging](https://docs.aws.amazon.com/sns/latest/dg/topics-attrib.html)
- [Prerequisites for SNS Delivery Status Logging](https://docs.aws.amazon.com/sns/latest/dg/topics-attrib-prereq.html)
- [Configuring SNS Delivery Feedback Using SDKs](https://docs.aws.amazon.com/sns/latest/dg/msg-status-sdk.html)
- [SNS Delivery Status Logging with CloudFormation](https://docs.aws.amazon.com/sns/latest/dg/msg-status-cloudformation.html)
- [Monitoring SNS Using CloudWatch](https://docs.aws.amazon.com/sns/latest/dg/sns-monitoring-using-cloudwatch.html)
- [SNS Message Delivery Retries](https://docs.aws.amazon.com/sns/latest/dg/sns-message-delivery-retries.html)
- [SNS Dead-Letter Queues](https://docs.aws.amazon.com/sns/latest/dg/sns-dead-letter-queues.html)
- [AWS CLI — SetTopicAttributes](https://docs.aws.amazon.com/cli/latest/reference/sns/set-topic-attributes.html)
- [AWS CLI — FilterLogEvents](https://docs.aws.amazon.com/cli/latest/reference/logs/filter-log-events.html)
- [Amazon SNS Pricing](https://aws.amazon.com/sns/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)
- [Amazon CloudWatch Pricing](https://aws.amazon.com/cloudwatch/pricing/)