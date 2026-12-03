# Lab 03 — Amazon SNS Notification Not Delivered

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to investigate an Amazon SNS notification delivery failure caused by a missing SNS-to-SQS subscription.

Amazon Simple Notification Service (SNS) is a managed publish/subscribe messaging service used in event-driven architectures, cloud applications, monitoring, and distributed systems.

SNS topics can publish notifications to multiple endpoints, including Amazon SQS, AWS Lambda, email, and HTTP/HTTPS services.

A successful SNS Publish API response does not guarantee that a particular subscriber received the message.

In production, messages can be published successfully while a destination receives nothing because of:

- Missing subscriptions.
- Pending subscriptions.
- Incorrect subscription endpoints.
- Subscription filtering.
- Destination resource policy problems.
- Encryption permissions.
- Delivery errors.
- Endpoint configuration changes.

In this lab, we build a working SNS-to-SQS integration and verify message delivery.

We then deliberately remove the SNS subscription while keeping the topic and SQS queue operational.

The publisher continues sending notifications successfully, but the destination queue no longer receives messages.

We investigate the missing notification using AWS CLI, inspect the subscription configuration, examine the SQS queue policy, and identify the root cause.

Finally, we restore the subscription, verify successful message delivery, examine CloudWatch metrics, review security considerations, and clean up the AWS resources.

### Troubleshooting Workflow

```text
Create SNS Topic
       |
       v
Create SQS Queue
       |
       v
Configure SQS Queue Policy
       |
       v
Create SNS Subscription
       |
       v
Publish ORD-3001
       |
       v
Verify SQS Delivery
       |
       v
Delete Subscription
       |
       v
Publish ORD-3002
       |
       v
Notification Not Delivered
       |
       v
Investigate Topic and Queue
       |
       v
Identify Missing Subscription
       |
       v
Restore Subscription
       |
       v
Publish ORD-3003
       |
       v
Verify Message Receipt
       |
       v
CloudWatch Investigation
       |
       v
Security Review
       |
       v
Cleanup
```

**Primary Learning Outcome:** An SNS topic can successfully accept a published message even when no subscription connects it to the expected destination.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-SNS-003 |
| Lab Name | SNS Notification Not Delivered |
| Difficulty | Intermediate |
| Primary Service | Amazon SNS |
| Destination Service | Amazon SQS |
| Supporting Services | IAM, AWS STS, CloudWatch |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| SNS Topic | `sns-lab03-order-events` |
| SQS Queue | `sns-lab03-order-queue` |
| Subscription Protocol | `sqs` |
| Fault Type | Missing subscription |
| Fault Injection | Unsubscribe SQS endpoint |
| Healthy Test | ORD-3001 |
| Fault Test | ORD-3002 |
| Recovery Test | ORD-3003 |
| Root Cause | SNS subscription deleted |
| Remediation | Recreate subscription |
| Verification | Actual SQS message receipt |
| Project Tag | SNS-Troubleshooting-Lab03 |
| Cleanup | Remove SNS subscription, topic, and SQS queue |

### Incident Classification

**Category:** AWS Messaging Integration Failure

**Affected Component:** SNS-to-SQS Subscription

**Business Impact:** Published order events are not delivered to the expected downstream SQS consumer.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon SNS publish/subscribe architecture.
2. Amazon SQS integration.
3. SNS topics.
4. SNS subscriptions.
5. Subscription ARNs.
6. SNS Publish API.
7. SNS Subscribe API.
8. SNS Unsubscribe API.
9. SQS queue resource policies.
10. `sqs:SendMessage` authorization.
11. SNS service principals.
12. `aws:SourceArn` conditions.
13. SNS JSON notification envelopes.
14. Difference between publication and delivery.
15. SQS ReceiveMessage.
16. SQS DeleteMessage.
17. AWS CLI troubleshooting.
18. Subscription configuration drift.
19. Root cause analysis.
20. Controlled remediation.
21. CloudWatch SNS metrics.
22. Cloud security engineering principles.
23. Reliable event-driven systems.
24. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce application publishes customer order events to Amazon SNS.

An Amazon SQS queue subscribes to the topic.

A background worker processes order events from the queue.

### Normal Processing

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
SNS Subscription
       |
       v
Amazon SQS Queue
       |
       v
Background Worker
```

### Production Incident

An infrastructure deployment accidentally deletes the SNS subscription.

The SNS topic and SQS queue remain available.

However, the delivery relationship between them no longer exists.

The application continues publishing messages successfully.

SNS returns valid MessageIds, but the SQS queue does not receive the order events.

### Symptoms

- SNS Publish succeeds.
- SNS topic remains available.
- SQS queue remains available.
- Queue policy remains correct.
- No subscription connects the topic to the queue.
- New order events do not arrive in SQS.
- Downstream processing stops receiving new work.

### Potential Business Impact

- Missing order-processing events.
- Delayed inventory operations.
- Delayed order notifications.
- Incomplete background workflows.
- Data consistency problems.
- Interrupted microservice communication.
- Lost opportunities for downstream processing.

### Incident Objective

Identify why successfully published notifications are not reaching the expected SQS destination and restore the integration without unnecessarily changing security policies.

---

## 04. AWS Architecture

### Healthy Architecture

```text
              E-Commerce Application
                       |
                       v
                  SNS Publish
                       |
                       v
                  Amazon SNS
                 Order Topic
                       |
                       v
               Active Subscription
                       |
                       v
                 Amazon SQS
                  Order Queue
                       |
                       v
                 ReceiveMessage
                       |
                       v
                Order Processed
```

### Faulty Architecture

```text
              E-Commerce Application
                       |
                       v
                  SNS Publish
                       |
                       v
                  Amazon SNS
                 Order Topic
                       |
                       X
               Subscription Deleted
                       |
                       X
                 Amazon SQS
                  Order Queue
                       |
                       v
                No New Notification
```

### Recovered Architecture

```text
                  Amazon SNS
                       |
                       v
              Subscription Restored
                       |
                       v
                  Amazon SQS
                       |
                       v
                 ReceiveMessage
                       |
                       v
                 ORD-3003 Found
                       |
                       v
                Recovery Verified
```

### AWS Components

| Component | Purpose |
|---|---|
| SNS Topic | Accepts published order events |
| SNS Subscription | Connects SNS to the destination |
| SQS Queue | Receives notifications |
| SQS Queue Policy | Authorizes SNS message delivery |
| IAM | Controls administrative and publishing actions |
| AWS STS | Verifies AWS caller identity |
| CloudWatch | Provides messaging metrics |
| AWS CLI | Creates and investigates resources |
| Bash | Runs lab operations |
| jq | Inspects JSON and message contents |

---

## 05. Understanding SNS Publish/Subscribe

Amazon SNS distributes published messages to active subscriptions.

### Basic Architecture

```text
                 Publisher
                     |
                     v
                 SNS Topic
                     |
          +----------+----------+
          |          |          |
          v          v          v
         SQS       Lambda      Email
```

### Main Components

**Publisher:** Application or AWS service sending messages.

**Topic:** SNS resource receiving publications.

**Subscription:** Configuration connecting a topic to an endpoint.

**Endpoint:** Destination receiving notifications.

### Important Concept

The topic and the subscription are separate resources.

Creating an SNS topic does not automatically connect it to a destination.

A subscription must exist for notifications to be routed to that endpoint.

---

## 06. Understanding SNS-to-SQS Integration

SNS can deliver notifications to an SQS queue through an SQS subscription.

### Message Flow

```text
SNS Publish
     |
     v
SNS Topic
     |
     v
Subscription
     |
     v
SQS Queue Policy Evaluation
     |
     v
SQS SendMessage
     |
     v
Message Available in Queue
```

### Requirements

For successful delivery:

1. The SNS topic must exist.
2. The SQS queue must exist.
3. An active subscription must connect them.
4. The queue policy must permit delivery from the SNS topic.
5. Encryption permissions must be correct when applicable.
6. Subscription filtering must permit the message.

### Important Distinction

The queue policy authorizes delivery, but it does not create an SNS subscription.

Even a correctly configured SQS queue policy cannot cause SNS to deliver messages when the subscription is missing.

---

## 07. Understanding SQS Queue Resource Policies

Amazon SQS uses resource-based policies to control which principals can send messages to a queue.

For SNS delivery, the queue must authorize the SNS service to perform `sqs:SendMessage`.

### Example

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowSNSDelivery",
      "Effect": "Allow",
      "Principal": {
        "Service": "sns.amazonaws.com"
      },
      "Action": "sqs:SendMessage",
      "Resource": "arn:aws:sqs:us-east-1:123456789012:example-queue",
      "Condition": {
        "ArnEquals": {
          "aws:SourceArn": "arn:aws:sns:us-east-1:123456789012:example-topic"
        }
      }
    }
  ]
}
```

The account number is illustrative.

### Important Fields

| Field | Purpose |
|---|---|
| Principal | SNS service |
| Action | `sqs:SendMessage` |
| Resource | Destination SQS queue |
| aws:SourceArn | Restricts delivery to the intended SNS topic |

### Cloud Security Principle

Use `aws:SourceArn` to reduce the risk of unintended SNS topics publishing into the queue.

---

## 08. Understanding Subscription Deletion

An SNS subscription connects a topic to a destination.

Removing the subscription breaks that delivery relationship.

### Before Deletion

```text
SNS Topic
    |
    v
Active Subscription
    |
    v
SQS Queue
```

### After Deletion

```text
SNS Topic
    |
    X
Subscription Missing
    |
    X
SQS Queue
```

### Consequences

- SNS can still accept published messages.
- The SQS queue remains available.
- The queue policy can remain unchanged.
- Notifications are not routed to the unsubscribed destination.
- Restoring the subscription enables future deliveries.

### Important Limitation

A Standard SNS topic does not automatically replay messages that were published while a subscription was absent.

Missed business events may require recovery from an authoritative event source.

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
sns:Publish
sns:Subscribe
sns:Unsubscribe
sns:ListSubscriptionsByTopic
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

cloudwatch:GetMetricStatistics
```

These are relevant operations, not a complete IAM policy document.

### Safety Requirements

- Create dedicated Lab 03 resources.
- Do not unsubscribe production endpoints.
- Use fabricated order events.
- Verify AWS identity and Region.
- Verify ownership before changing or deleting resources.
- Keep the SQS queue policy correctly scoped.
- Preserve evidence files locally.
- Remove temporary resources after completing the exercise.

### Project Tag

```text
Project = SNS-Troubleshooting-Lab03
```

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-sns-troubleshooting-labs

mkdir -p 03-sns-notification-not-delivered

cd 03-sns-notification-not-delivered

mkdir -p evidence
```

### Step 2 — Verify Tools

```bash
aws --version

jq --version

aws sts get-caller-identity
```

### Step 3 — Install jq If Necessary

```bash
sudo apt update

sudo apt install -y jq
```

### Step 4 — Configure Environment Variables

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

export ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

export TOPIC_NAME="sns-lab03-order-events"

export QUEUE_NAME="sns-lab03-order-queue"

export PROJECT_TAG="SNS-Troubleshooting-Lab03"

export TOPIC_ARN="arn:aws:sns:${AWS_REGION}:${ACCOUNT_ID}:${TOPIC_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"
```

### Step 5 — Verify Environment

```bash
echo "$ACCOUNT_ID"

echo "$AWS_REGION"

echo "$TOPIC_ARN"

echo "$QUEUE_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Private troubleshooting evidence
evidence/

# Generated AWS resource policies
sqs-queue-policy.json
queue-attributes.json

# Environment configuration
lab03-resources.env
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

### Step 1 — Check SNS Topic

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected for a new lab: topic-not-found response.

### Step 2 — Check SQS Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

Expected: queue does not exist.

### Safety Check

If either resource exists, verify that it belongs to the intended disposable lab before proceeding.

---

## 12. Create the SNS Topic

### Step 1 — Create Topic

```bash
aws sns create-topic \
  --name "$TOPIC_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/topic-created.json
```

### Step 2 — Inspect Topic

```bash
jq . evidence/topic-created.json
```

Expected structure:

```json
{
  "TopicArn": "arn:aws:sns:us-east-1:123456789012:sns-lab03-order-events"
}
```

### Step 3 — Verify Topic ARN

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

### Step 4 — Save Topic Configuration

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-baseline.json
```

### Step 5 — Inspect Subscription Counts

```bash
jq '{
  Confirmed: .Attributes.SubscriptionsConfirmed,
  Pending: .Attributes.SubscriptionsPending
}' evidence/topic-baseline.json
```

Expected for a new topic:

```json
{
  "Confirmed": "0",
  "Pending": "0"
}
```

---

## 13. Create the SQS Subscriber Queue

### Step 1 — Create Queue

```bash
aws sqs create-queue \
  --queue-name "$QUEUE_NAME" \
  --attributes \
    VisibilityTimeout=30,ReceiveMessageWaitTimeSeconds=10 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/queue-created.json
```

### Step 2 — Retrieve Queue URL

```bash
export QUEUE_URL=$(aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --query QueueUrl \
  --output text \
  --region "$AWS_REGION")
```

### Step 3 — Verify Queue ARN

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names QueueArn \
  --region "$AWS_REGION"
```

### Step 4 — Capture Queue Baseline

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names All \
  --region "$AWS_REGION" \
  > evidence/queue-baseline.json
```

### Step 5 — Verify Queue Configuration

```bash
jq '{
  QueueArn: .Attributes.QueueArn,
  VisibilityTimeout: .Attributes.VisibilityTimeout,
  Visible: .Attributes.ApproximateNumberOfMessages
}' evidence/queue-baseline.json
```

### Expected Result

The SQS queue exists with a visibility timeout of 30 seconds and long polling configured.

---

## 14. Configure SNS-to-SQS Delivery Permissions

### Objective

Allow the dedicated SNS topic to send messages to the dedicated SQS queue.

### Step 1 — Create Queue Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg topic "$TOPIC_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowSNSDeliveryFromLab03Topic",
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
  }' > sqs-queue-policy.json
```

### Step 2 — Inspect Policy

```bash
jq . sqs-queue-policy.json
```

### Step 3 — Prepare Queue Attributes

```bash
jq -n \
  --arg policy "$(jq -c . sqs-queue-policy.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json
```

### Step 4 — Apply Queue Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 5 — Save Applied Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-applied.json
```

### Step 6 — Inspect Policy

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-applied.json |
jq .
```

### Step 7 — Validate Permissions

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-applied.json |
jq -e \
  --arg topic "$TOPIC_ARN" \
  --arg queue "$QUEUE_ARN" '
  [
    .Statement[]
    | select(
        .Effect == "Allow"
        and .Action == "sqs:SendMessage"
        and .Resource == $queue
        and .Condition.ArnEquals["aws:SourceArn"] == $topic
      )
  ]
  | length == 1
'
```

Expected:

```text
true
```

### Security Finding

The queue policy permits delivery from the intended SNS topic without granting unrestricted SQS publishing permissions.

This policy will remain unchanged during the fault injection.

---

## 15. Create the SNS-to-SQS Subscription

### Step 1 — Subscribe the Queue

```bash
aws sns subscribe \
  --topic-arn "$TOPIC_ARN" \
  --protocol sqs \
  --notification-endpoint "$QUEUE_ARN" \
  --return-subscription-arn \
  --region "$AWS_REGION" \
  > evidence/subscription-created.json
```

### Step 2 — Retrieve Subscription ARN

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

### Step 4 — Inspect Subscription

```bash
jq '.Subscriptions[] | {
  Protocol,
  Endpoint,
  SubscriptionArn
}' evidence/subscriptions-baseline.json
```

Expected:

```text
Protocol = sqs

Endpoint = Lab 03 SQS Queue ARN

SubscriptionArn = Confirmed subscription ARN
```

### Step 5 — Verify Subscription

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [
    .Subscriptions[]
    | select(
        .Protocol == "sqs"
        and .Endpoint == $queue
        and (.SubscriptionArn | startswith("arn:aws:sns:"))
      )
  ]
  | length == 1
' evidence/subscriptions-baseline.json
```

Expected:

```text
true
```

### Important Note

Same-account SNS-to-SQS subscriptions normally confirm automatically when the appropriate permissions are available.

Cross-account integrations may have additional confirmation and permission requirements.

---

## 16. Establish Healthy Delivery Baseline

### Step 1 — Publish ORD-3001

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-3001","status":"CREATED"}' \
  --region "$AWS_REGION" \
  > evidence/baseline-publish.json
```

### Step 2 — Verify Publish

```bash
jq -e '.MessageId != null' \
  evidence/baseline-publish.json
```

Expected:

```text
true
```

### Step 3 — Receive SQS Message

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/baseline-receive.json
```

If the delivery is not immediately visible, repeat the receive operation.

### Step 4 — Inspect SNS Envelope

```bash
jq '
  .Messages[]?
  | .Body
  | fromjson
' evidence/baseline-receive.json
```

### Example SNS Envelope

The message body contains an SNS JSON envelope similar to:

```json
{
  "Type": "Notification",
  "MessageId": "EXAMPLE-MESSAGE-ID",
  "TopicArn": "arn:aws:sns:us-east-1:123456789012:sns-lab03-order-events",
  "Subject": "OrderCreated",
  "Message": "{\"order_id\":\"ORD-3001\",\"status\":\"CREATED\"}"
}
```

Additional fields may be present.

### Step 5 — Verify ORD-3001

```bash
jq -e '
  [
    .Messages[]?
    | .Body
    | fromjson
    | .Message
    | fromjson
    | select(.order_id == "ORD-3001")
  ]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

### Step 6 — Extract Exact Receipt Handle

```bash
export BASELINE_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .Message | fromjson | .order_id)
      == "ORD-3001"
    )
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

### Healthy Baseline Findings

| Check | Expected Result |
|---|---|
| SNS Topic | Exists |
| SQS Queue | Exists |
| Queue Policy | Correct |
| SNS Subscription | Active |
| Publish ORD-3001 | Successful |
| MessageId | Returned |
| SQS Delivery | Successful |
| ORD-3001 | Received and verified |

---

## 17. Fault Injection — Delete SNS Subscription

### Fault Description

A deployment accidentally removes an SNS-to-SQS subscription.

We reproduce the failure using the SNS Unsubscribe API.

### Step 1 — Save Original Subscription ARN

```bash
printf '%s\n' "$SUBSCRIPTION_ARN" \
  > evidence/original-subscription-arn.txt
```

### Step 2 — Delete the Subscription

```bash
aws sns unsubscribe \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Fault-State Subscriptions

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-after-fault.json
```

### Step 4 — Inspect Result

```bash
jq . evidence/subscriptions-after-fault.json
```

Expected after removal:

```json
{
  "Subscriptions": []
}
```

### Step 5 — Verify Endpoint Is Missing

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [
    .Subscriptions[]
    | select(.Endpoint == $queue)
  ]
  | length == 0
' evidence/subscriptions-after-fault.json
```

Expected:

```text
true
```

### Fault Architecture

```text
SNS Topic
    |
    v
Subscription Deleted
    |
    X
SQS Queue
```

### Fault Finding

The SNS topic and SQS queue remain available, but the subscription connecting them has been removed.

---

## 18. Reproduce Missing Notification Delivery

### Step 1 — Publish ORD-3002

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-3002","status":"CREATED"}' \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json
```

### Step 2 — Verify Publish Success

```bash
jq -e '.MessageId != null' \
  evidence/fault-publish.json
```

Expected:

```text
true
```

### Step 3 — Attempt SQS Receive

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-receive.json
```

### Step 4 — Inspect Response

```bash
jq . evidence/fault-receive.json
```

For an empty queue, a response such as the following is possible:

```json
{}
```

### Step 5 — Verify ORD-3002 Is Absent

```bash
jq -e '
  [
    .Messages[]?
    | .Body
    | fromjson?
    | .Message
    | fromjson?
    | select(.order_id == "ORD-3002")
  ]
  | length == 0
' evidence/fault-receive.json
```

Expected:

```text
true
```

### Important Verification Detail

A single empty ReceiveMessage result is not sufficient proof that an SQS delivery failed.

The primary evidence is the missing SNS subscription.

The empty SQS receive result supports that finding.

### Fault Results

| Component | Finding |
|---|---|
| SNS Topic | Healthy |
| SNS Publish | Successful |
| MessageId | Returned |
| SQS Queue | Healthy |
| Queue Policy | Correct |
| Subscription | Missing |
| ORD-3002 | Not routed to queue |
| Root Cause | Deleted subscription |

---

## 19. Investigate the Incident

### Step 1 — Verify AWS Identity

```bash
aws sts get-caller-identity
```

### Step 2 — Inspect SNS Topic

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-during-fault.json
```

### Step 3 — Inspect Subscription Counts

```bash
jq '{
  Confirmed: .Attributes.SubscriptionsConfirmed,
  Pending: .Attributes.SubscriptionsPending
}' evidence/topic-during-fault.json
```

Expected after counters update:

```text
Confirmed = 0

Pending = 0
```

### Step 4 — Inspect Subscriptions

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected: no active subscription for the queue.

### Step 5 — Verify SQS Queue

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names QueueArn \
  --region "$AWS_REGION"
```

### Step 6 — Inspect Queue Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-during-fault.json
```

### Step 7 — Verify Policy Remains Correct

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-during-fault.json |
jq -e \
  --arg topic "$TOPIC_ARN" '
  [
    .Statement[]
    | select(
        .Effect == "Allow"
        and .Action == "sqs:SendMessage"
        and .Condition.ArnEquals["aws:SourceArn"] == $topic
      )
  ]
  | length == 1
'
```

Expected:

```text
true
```

### Step 8 — Compare Subscription State

```bash
jq -n \
  --slurpfile baseline evidence/subscriptions-baseline.json \
  --slurpfile fault evidence/subscriptions-after-fault.json \
  '{
    baseline_subscriptions:
      ($baseline[0].Subscriptions | length),
    fault_subscriptions:
      ($fault[0].Subscriptions | length)
  }'
```

Expected:

```json
{
  "baseline_subscriptions": 1,
  "fault_subscriptions": 0
}
```

### Investigation Conclusion

SNS publishing is operational.

The SQS queue is operational.

The SQS resource policy still permits delivery.

The missing SNS subscription is the root cause of the notification problem.

---

## 20. Root Cause Analysis — Five Whys

### Primary Root Cause

The SNS-to-SQS subscription was deleted.

This disconnected the queue from the SNS topic.

### Five Whys

**Why 1 — Why wasn't ORD-3002 delivered?**

There was no active SNS subscription connecting the topic to the queue.

**Why 2 — Why was the subscription missing?**

It was deleted during the controlled fault injection.

**Why 3 — Why did SNS Publish still succeed?**

Publishing to a topic does not require an active subscription.

**Why 4 — Why didn't the queue policy restore delivery?**

A queue policy authorizes delivery but does not create a subscription.

**Why 5 — How can the incident be prevented?**

Use infrastructure as code, configuration monitoring, change reviews, and end-to-end delivery verification.

### Root Cause Diagram

```text
SNS Subscription Removed
          |
          v
Topic-to-Queue Connection Lost
          |
          v
SNS Publish Still Successful
          |
          v
No Active SQS Subscription
          |
          v
Order Notification Not Delivered
```

### Root Cause Classification

| Category | Finding |
|---|---|
| SNS Infrastructure | Healthy |
| SQS Infrastructure | Healthy |
| IAM Publishing | Working |
| Queue Policy | Correct |
| SNS Subscription | Missing |
| Failure Type | Configuration drift |
| Root Cause | Deleted subscription |
| Remediation | Recreate subscription |

---

## 21. Remediation — Restore SNS Subscription

### Step 1 — Recreate Subscription

```bash
aws sns subscribe \
  --topic-arn "$TOPIC_ARN" \
  --protocol sqs \
  --notification-endpoint "$QUEUE_ARN" \
  --return-subscription-arn \
  --region "$AWS_REGION" \
  > evidence/subscription-restored.json
```

### Step 2 — Capture New Subscription ARN

```bash
export SUBSCRIPTION_ARN=$(jq -r \
  '.SubscriptionArn' \
  evidence/subscription-restored.json)
```

### Step 3 — Retrieve Subscriptions

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-recovered.json
```

### Step 4 — Verify Subscription

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [
    .Subscriptions[]
    | select(
        .Protocol == "sqs"
        and .Endpoint == $queue
        and (.SubscriptionArn | startswith("arn:aws:sns:"))
      )
  ]
  | length == 1
' evidence/subscriptions-recovered.json
```

Expected:

```text
true
```

### Step 5 — Verify Queue Policy Is Unchanged

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION"
```

### Remediation Finding

The SQS queue has been resubscribed to the SNS topic.

The original secure queue policy remains in place.

No IAM role or unrelated AWS resource needs modification.

---

## 22. Verify Recovery — Publish ORD-3003

### Step 1 — Publish Recovery Message

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-3003","status":"CREATED"}' \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 2 — Verify SNS Publish

```bash
jq -e '.MessageId != null' \
  evidence/recovery-publish.json
```

Expected:

```text
true
```

### Step 3 — Receive Message

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/recovery-receive.json
```

Repeat the receive operation if delivery has not yet become visible.

### Step 4 — Inspect Message

```bash
jq '
  .Messages[]?
  | .Body
  | fromjson
' evidence/recovery-receive.json
```

### Step 5 — Verify ORD-3003

```bash
jq -e '
  [
    .Messages[]?
    | .Body
    | fromjson
    | .Message
    | fromjson
    | select(.order_id == "ORD-3003")
  ]
  | length > 0
' evidence/recovery-receive.json
```

Expected:

```text
true
```

### Step 6 — Extract Matching Receipt Handle

```bash
export RECOVERY_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .Message | fromjson | .order_id)
      == "ORD-3003"
    )
  | .ReceiptHandle
' evidence/recovery-receive.json)
```

### Step 7 — Delete Verified Message

```bash
test -n "$RECOVERY_RECEIPT" || {
  echo "Recovery message not received."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$RECOVERY_RECEIPT" \
  --region "$AWS_REGION"
```

### Recovery Result

| Check | Fault State | Recovery State |
|---|---|---|
| SNS Topic | Healthy | Healthy |
| Publish | Successful | Successful |
| SQS Queue | Healthy | Healthy |
| Queue Policy | Correct | Correct |
| SNS Subscription | Missing | Restored |
| Message | ORD-3002 absent | ORD-3003 received |
| Delivery | Not routed | Verified |

### Important Production Limitation

Recreating a subscription does not automatically deliver ORD-3002.

A recovery process must obtain missed events from an authoritative source when necessary.

If events are republished, use stable business identifiers and idempotent consumer processing to prevent duplicates.

---

## 23. CloudWatch Metrics Investigation

### Relevant SNS Metrics

| Metric | Purpose |
|---|---|
| NumberOfMessagesPublished | Measures SNS topic publications |
| NumberOfNotificationsDelivered | Measures successfully delivered notifications |
| NumberOfNotificationsFailed | Measures delivery failures |
| NumberOfNotificationsFilteredOut | Measures notifications excluded by filters |

### Step 1 — Configure Monitoring Window

```bash
export START_TIME=$(date -u -d '30 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 2 — Retrieve Published Messages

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

### Step 3 — Retrieve Delivered Notifications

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

### Step 4 — Retrieve Failed Notifications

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

### Production Interpretation

The published-message metric may increase while the subscription is absent.

A missing subscription does not represent a failed delivery attempt to an existing subscriber.

Therefore, the failed-notifications metric may remain at zero.

CloudWatch metrics can arrive with a delay.

For this lab, the subscription configuration and actual SQS message contents are the strongest verification evidence.

---

## 24. Cloud Security Engineering Considerations

### IAM Least Privilege

Limit the permissions required to manage SNS subscriptions.

### SQS Resource Policy

Authorize the SNS service to deliver messages only from intended topics.

### SourceArn Conditions

Use the `aws:SourceArn` condition to limit which SNS topic can access the queue.

### Configuration Integrity

Control who can perform SNS Unsubscribe operations.

### CloudTrail Auditing

Review relevant CloudTrail management events when investigating unexpected subscription deletion.

### Encryption

For queues using customer-managed KMS keys, verify the permissions needed for encrypted SNS-to-SQS delivery.

### Message Reliability

Critical event workflows should have a recoverable source of truth for important missed events.

### Idempotency

Replayed events may cause duplicate business actions.

Design consumers with durable idempotency controls.

### Security Principle

**A correct resource policy does not guarantee delivery. A reliable SNS integration also requires the intended subscription to exist and remain operational.**

---

## 25. Production Prevention and Best Practices

### Infrastructure as Code

Manage SNS topics, SQS queues, queue policies, and subscriptions using Terraform or CloudFormation.

### Configuration Monitoring

Detect unexpected subscription changes.

### End-to-End Testing

Verify actual SQS receipt rather than only a successful SNS Publish response.

### Change Management

Review infrastructure deployments that modify messaging resources.

### CloudTrail Investigation

Audit subscription creation and deletion events when relevant.

### Monitoring

Use CloudWatch metrics alongside application-level delivery checks.

### Recovery Planning

Maintain a strategy for safely recovering missed business events from an authoritative source.

### Reliable Architecture

For important workloads, consider durable event stores, transactional outbox patterns, or other mechanisms that preserve events independently of an SNS subscription's temporary configuration state.

---

## 26. Cost Management

### Potential Costs

| Resource | Billing Consideration |
|---|---|
| SNS Standard Topic | Publication and delivery requests |
| SQS Standard Queue | API request usage |
| CloudWatch Metrics | Applicable monitoring charges |
| IAM | No separate standard IAM charge |

### Cost Controls

- Create only one SNS topic.
- Create one SQS queue.
- Send three fabricated order messages.
- Avoid uncontrolled publishing loops.
- Keep SQS polling bounded.
- Delete temporary resources after verification.

### Important Note

This lab is designed to generate minimal usage.

Actual charges depend on AWS pricing and account usage.

---

## 27. Save Environment and Cleanup

### Step 1 — Save Environment Variables

```bash
cat > lab03-resources.env <<EOF
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export ACCOUNT_ID="$ACCOUNT_ID"
export TOPIC_NAME="$TOPIC_NAME"
export TOPIC_ARN="$TOPIC_ARN"
export QUEUE_NAME="$QUEUE_NAME"
export QUEUE_ARN="$QUEUE_ARN"
export QUEUE_URL="$QUEUE_URL"
export PROJECT_TAG="$PROJECT_TAG"
export SUBSCRIPTION_ARN="$SUBSCRIPTION_ARN"
EOF

chmod 600 lab03-resources.env
```

### Step 2 — Restore Later

```bash
source lab03-resources.env
```

### Step 3 — Verify SNS Topic Ownership

```bash
aws sns list-tags-for-resource \
  --resource-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 4 — Verify SQS Queue Ownership

```bash
aws sqs list-queue-tags \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

Confirm both resources belong to:

```text
SNS-Troubleshooting-Lab03
```

### Step 5 — Verify Subscription

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 6 — Remove Subscription

```bash
aws sns unsubscribe \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION"
```

### Step 7 — Delete SNS Topic

```bash
aws sns delete-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 8 — Delete SQS Queue

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Step 9 — Verify SNS Deletion

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected: topic-not-found response.

### Step 10 — Verify SQS Deletion

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

Expected after deletion propagates: queue-not-found response.

### Cleanup Summary

| Resource | Expected Final State |
|---|---|
| SNS Topic | Deleted |
| SNS Subscription | Removed |
| SQS Queue | Deleted |
| Queue Resource Policy | Removed with queue |
| IAM Roles | None created |
| IAM Policies | None attached |
| Local Evidence | Retained privately |

---

## 28. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-SNS-003 |
| AWS Services | SNS, SQS |
| Region | us-east-1 |
| SNS Topic | sns-lab03-order-events |
| SQS Queue | sns-lab03-order-queue |
| Subscription Protocol | sqs |
| Fault Type | Deleted subscription |
| Healthy Test | ORD-3001 |
| Fault Test | ORD-3002 |
| Recovery Test | ORD-3003 |
| Root Cause | Missing subscription |
| Remediation | Recreate subscription |
| Verification | Actual SQS message receipt |
| Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Created lab directory |
| SNS Setup | Created topic |
| SQS Setup | Created queue |
| Authorization | Configured queue policy |
| Integration | Created subscription |
| Baseline | Delivered ORD-3001 |
| Fault Injection | Deleted subscription |
| Detection | ORD-3002 not delivered |
| Investigation | Examined subscriptions and policy |
| Root Cause | Missing subscription |
| Remediation | Recreated subscription |
| Recovery | Delivered ORD-3003 |
| Monitoring | Reviewed CloudWatch metrics |
| Closure | Deleted temporary resources |

The timeline represents the simulated exercise, not actual measured timestamps.

### Interview Questions and Answers

**Q1. Why might SNS Publish succeed but SQS receive no message?**

The subscription may be missing, filtered, or misconfigured, or the destination may have a delivery permission problem.

**Q2. What is an SNS subscription?**

A configuration connecting an SNS topic to a receiving endpoint.

**Q3. What happens when an SNS subscription is deleted?**

The destination no longer receives new notifications through that subscription.

**Q4. Does SNS require a subscription to accept Publish requests?**

No.

**Q5. What is the purpose of an SQS queue resource policy?**

It controls which principals or services can send messages to the queue.

**Q6. What permission does SNS require on the queue?**

`sqs:SendMessage`.

**Q7. Why use aws:SourceArn?**

To limit delivery permissions to the intended SNS topic.

**Q8. How do you list SNS subscriptions?**

Use `aws sns list-subscriptions-by-topic`.

**Q9. How do you restore a missing SNS-to-SQS subscription?**

Use Subscribe with the topic ARN, SQS protocol, and queue ARN.

**Q10. Does restoring the subscription replay messages published while it was missing?**

No, not automatically for a Standard SNS topic.

**Q11. How do you verify successful SNS-to-SQS delivery?**

Publish a test message and inspect the actual SQS message body.

**Q12. What is the SNS message envelope?**

A JSON structure containing notification metadata and the original message.

**Q13. Why might NumberOfNotificationsFailed remain zero?**

SNS may have made no delivery attempt because the subscription was absent.

**Q14. How could CloudTrail help investigate the incident?**

It can help identify relevant subscription-management events.

**Q15. What are the benefits of infrastructure as code for SNS integrations?**

Consistent configuration, version control, repeatable deployment, and easier drift remediation.

**Q16. Can a correct queue policy restore a missing subscription?**

No.

**Q17. What is the difference between publishing and delivering?**

Publishing sends a message to SNS; delivery sends it to an active destination subscription.

**Q18. How should security engineers prevent unauthorized subscription deletion?**

Use least-privilege IAM permissions, change control, and appropriate monitoring.

**Q19. How would you recover missed business events?**

Use a trusted event source and controlled republishing with idempotency protections.

**Q20. How would you explain this lab in an interview?**

I created an Amazon SNS topic and an Amazon SQS subscriber using AWS CLI.

I configured a secure SQS queue resource policy that allowed delivery from the specific SNS topic.

I established a healthy baseline by publishing an order event and verifying that it arrived in SQS.

Next, I intentionally deleted the SNS subscription to simulate a production configuration problem.

The SNS Publish API continued to succeed, but the queue no longer received notifications.

I investigated the SNS topic, subscription list, SQS queue, and resource policy.

I identified the missing subscription as the root cause.

I recreated the subscription and published a new test event.

After verifying successful SQS delivery, I reviewed CloudWatch monitoring, security considerations, configuration drift, and cleanup.

This demonstrated SNS-to-SQS delivery troubleshooting, root cause analysis, and production-style remediation.

---

## 29. Repository Structure and Skills Demonstrated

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
│   ├── README.md
│   ├── .gitignore
│   ├── sqs-queue-policy.json
│   ├── queue-attributes.json
│   ├── lab03-resources.env
│   │
│   └── evidence/
│       ├── topic-created.json
│       ├── topic-baseline.json
│       ├── queue-created.json
│       ├── queue-baseline.json
│       ├── queue-policy-applied.json
│       ├── subscription-created.json
│       ├── subscriptions-baseline.json
│       ├── baseline-publish.json
│       ├── baseline-receive.json
│       ├── original-subscription-arn.txt
│       ├── subscriptions-after-fault.json
│       ├── fault-publish.json
│       ├── fault-receive.json
│       ├── topic-during-fault.json
│       ├── queue-policy-during-fault.json
│       ├── subscription-restored.json
│       ├── subscriptions-recovered.json
│       ├── recovery-publish.json
│       ├── recovery-receive.json
│       ├── messages-published.json
│       ├── notifications-delivered.json
│       └── notifications-failed.json
│
├── 04-sns-topic-policy-misconfiguration/
├── 05-sns-to-sqs-delivery-failure/
├── 06-sns-message-filter-misconfiguration/
├── 07-sns-to-lambda-invocation-failure/
└── 08-sns-delivery-status-investigation/
```

### Recommended Public GitHub Structure

```text
03-sns-notification-not-delivered/
├── README.md
└── .gitignore
```

The generated policy files contain account-specific ARNs and are excluded from Git by default. The README contains the complete commands needed to regenerate them.

### Recommended `.gitignore`

```gitignore
# Private troubleshooting evidence
evidence/

# Generated AWS configuration
sqs-queue-policy.json
queue-attributes.json

# Local environment variables
lab03-resources.env

# Logs and credentials
*.log
*.pem
*.key

# Environment files
.env
.env.*

# Python
__pycache__/
*.pyc
.venv/
```

### Skills Demonstrated

- Amazon SNS.
- Amazon SQS.
- SNS topics.
- SNS subscriptions.
- SNS Publish.
- SNS Subscribe.
- SNS Unsubscribe.
- ListSubscriptionsByTopic.
- SNS-to-SQS integration.
- SQS queue policies.
- `sqs:SendMessage`.
- SNS service principal.
- `aws:SourceArn`.
- SQS ReceiveMessage.
- SQS DeleteMessage.
- SNS notification envelopes.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq.
- CloudWatch monitoring.
- Configuration drift investigation.
- Root cause analysis.
- Production remediation.
- Cloud security engineering.
- AWS resource cleanup.

---

## 30. Lessons Learned and Final Outcome

### Lessons Learned

This lab demonstrates how SNS publishing can succeed while notifications fail to reach the expected destination.

We created an SNS topic and an SQS subscriber queue.

We configured the SQS queue resource policy to permit message delivery from the dedicated SNS topic.

We established a healthy baseline by publishing ORD-3001 and verifying its receipt.

Next, we deliberately deleted the subscription.

SNS continued accepting notifications, but the SQS queue no longer received new order messages.

We investigated the subscription list, topic configuration, and queue policy.

The root cause was a missing subscription rather than an authorization or publishing failure.

We restored the subscription and verified successful delivery of ORD-3003.

Finally, we reviewed CloudWatch monitoring, cloud security controls, operational prevention, and resource cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-SNS-003 |
| Scenario | SNS Notification Not Delivered |
| SNS Topic | sns-lab03-order-events |
| SQS Queue | sns-lab03-order-queue |
| Region | us-east-1 |
| Healthy Order | ORD-3001 |
| Healthy Delivery | Successful |
| Fault Injection | Delete subscription |
| Fault Order | ORD-3002 |
| Fault Delivery | Not routed |
| Root Cause | Missing SNS subscription |
| Remediation | Recreate subscription |
| Recovery Order | ORD-3003 |
| Recovery Delivery | Verified |
| Security Review | Covered |
| Monitoring | Investigated |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

A successful SNS Publish response does not guarantee successful delivery to a specific destination.

Production Cloud Engineers must investigate SNS topics, subscriptions, destination policies, endpoint configuration, and delivery evidence together.

This lab demonstrates how to identify a missing subscription, distinguish configuration drift from authorization failures, restore SNS-to-SQS connectivity, and verify end-to-end message delivery.

**Key Takeaway:** A missing SNS subscription prevents notification routing even when the topic, publisher, SQS queue, and queue policy are functioning correctly.

---

## Official AWS Documentation

- [Amazon SNS Developer Guide](https://docs.aws.amazon.com/sns/latest/dg/welcome.html)
- [Subscribe an SQS Queue to an SNS Topic](https://docs.aws.amazon.com/sns/latest/dg/subscribe-sqs-queue-to-sns-topic.html)
- [SNS-to-SQS Integration](https://docs.aws.amazon.com/sns/latest/dg/sns-sqs-as-subscriber.html)
- [SNS Access Policy Examples](https://docs.aws.amazon.com/sns/latest/dg/sns-access-policy-use-cases.html)
- [AWS CLI — CreateTopic](https://docs.aws.amazon.com/cli/latest/reference/sns/create-topic.html)
- [AWS CLI — Subscribe](https://docs.aws.amazon.com/cli/latest/reference/sns/subscribe.html)
- [AWS CLI — Unsubscribe](https://docs.aws.amazon.com/cli/latest/reference/sns/unsubscribe.html)
- [AWS CLI — ListSubscriptionsByTopic](https://docs.aws.amazon.com/cli/latest/reference/sns/list-subscriptions-by-topic.html)
- [AWS CLI — Publish](https://docs.aws.amazon.com/cli/latest/reference/sns/publish.html)
- [AWS CLI — ReceiveMessage](https://docs.aws.amazon.com/cli/latest/reference/sqs/receive-message.html)
- [Monitoring Amazon SNS with CloudWatch](https://docs.aws.amazon.com/sns/latest/dg/sns-monitoring-using-cloudwatch.html)
- [Amazon SNS Pricing](https://aws.amazon.com/sns/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)