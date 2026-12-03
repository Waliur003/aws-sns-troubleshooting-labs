# Lab 05 — Amazon SNS-to-SQS Delivery Failure

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to troubleshoot an Amazon Simple Notification Service (SNS) delivery failure caused by an incorrect Amazon Simple Queue Service (SQS) resource policy.

Amazon SNS is commonly used in event-driven architectures to distribute messages to multiple subscribers. Amazon SQS provides durable message queues that allow downstream applications to process these events asynchronously.

A common production architecture uses SNS to publish an event and SQS to receive it.

However, a successful SNS Publish operation does not guarantee successful delivery to the subscribed SQS queue.

For SNS to deliver messages, the destination SQS resource policy must authorize the SNS service to perform `sqs:SendMessage`.

The queue policy can restrict delivery using the `aws:SourceArn` condition.

If this condition references the wrong SNS topic, delivery authorization fails even when the SNS topic, subscription, and queue are operational.

In this lab, we build a working SNS-to-SQS integration, verify successful delivery, deliberately introduce an incorrect SourceArn condition, investigate the resulting failure, and restore the original configuration.

We then verify recovery through actual SQS message receipt.

### Troubleshooting Workflow

```text
Create SNS Topic
       |
       v
Create SQS Queue
       |
       v
Configure Correct Queue Policy
       |
       v
Create SNS Subscription
       |
       v
Publish ORD-5001
       |
       v
Verify Healthy Delivery
       |
       v
Inject Incorrect SourceArn
       |
       v
Publish ORD-5002
       |
       v
SNS Accepts Message
       |
       v
SQS Delivery Authorization Fails
       |
       v
Investigate Subscription and Policy
       |
       v
Identify SourceArn Mismatch
       |
       v
Restore Correct Queue Policy
       |
       v
Publish ORD-5003
       |
       v
Verify SQS Receipt
       |
       v
Review Monitoring and Security
       |
       v
Cleanup Resources
```

**Primary learning outcome:** A confirmed SNS subscription cannot deliver notifications if the destination SQS queue policy does not authorize the SNS topic.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-SNS-005 |
| Lab Name | SNS-to-SQS Delivery Failure |
| Difficulty | Intermediate–Advanced |
| Primary AWS Service | Amazon SNS |
| Destination Service | Amazon SQS |
| Supporting Services | IAM, STS, CloudWatch |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| SNS Topic | `sns-lab05-order-events` |
| SQS Queue | `sns-lab05-order-queue` |
| Subscription Protocol | `sqs` |
| Fault Type | Destination authorization failure |
| Fault Injection | Incorrect `aws:SourceArn` |
| Required Action | `sqs:SendMessage` |
| Healthy Message | ORD-5001 |
| Fault Message | ORD-5002 |
| Recovery Message | ORD-5003 |
| Root Cause | Incorrect SQS queue resource policy |
| Remediation | Restore correct SourceArn |
| Verification | Receive ORD-5003 from SQS |
| Project Tag | SNS-Troubleshooting-Lab05 |
| Cleanup | Delete subscription, topic and queue |

### Incident Classification

**Category:** AWS Messaging Integration Failure

**Affected Component:** SQS Queue Resource Policy

**Failure Type:** Implicit Deny from a Nonmatching Policy Condition

**Business Impact:** Order events are accepted by SNS but cannot be delivered to the downstream SQS queue.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon SNS publish/subscribe architecture.
2. Amazon SQS message queues.
3. SNS-to-SQS integrations.
4. SNS Publish API.
5. SNS subscription confirmation.
6. SQS queue resource policies.
7. `sqs:SendMessage` authorization.
8. SNS service principals.
9. `aws:SourceArn` conditions.
10. IAM implicit deny.
11. Resource-based policy evaluation.
12. SNS message envelopes.
13. SQS ReceiveMessage.
14. SQS DeleteMessage.
15. AWS CLI troubleshooting.
16. JSON policy generation with jq.
17. Controlled fault injection.
18. Configuration validation.
19. Root cause analysis.
20. Production remediation.
21. CloudWatch SNS metrics.
22. Message delivery retries.
23. Subscription dead-letter queues.
24. Cloud security best practices.
25. Infrastructure configuration management.
26. Resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce application publishes order events through Amazon SNS.

An SQS queue subscribes to the SNS topic so that a background worker can process incoming orders.

The application publishes events such as:

- Order created.
- Payment completed.
- Inventory reserved.
- Shipment started.
- Order cancelled.

### Expected Behavior

```text
Order Application
       |
       v
Amazon SNS Topic
       |
       v
Confirmed Subscription
       |
       v
SQS Queue Policy Allows Delivery
       |
       v
SQS Queue
       |
       v
Order Processing Worker
```

### Production Incident

After an infrastructure security update, the SQS queue policy is modified.

The `aws:SourceArn` condition accidentally references a different SNS topic.

The actual topic continues publishing messages.

The SNS subscription remains active.

However, requests from SNS to the destination queue no longer match the queue policy's Allow statement.

### Symptoms

- SNS Publish succeeds.
- SNS returns a MessageId.
- SNS subscription remains confirmed.
- SQS queue exists.
- Destination queue receives no new notifications during the fault.
- The SQS policy contains `sqs:SendMessage`.
- The SourceArn condition references the wrong topic.

### Potential Business Impact

- Delayed order processing.
- Missing event notifications.
- Interrupted microservice workflows.
- Increased processing latency.
- Unreliable downstream integrations.
- Potential message loss after delivery retries are exhausted.
- Customer-facing delays.

### Incident Objective

Identify the incorrect destination resource policy, restore authorized SNS delivery, and verify message receipt without granting broad SQS permissions.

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
                     SNS Topic
                          |
                          v
                 Active Subscription
                          |
                          v
                  SQS Queue Policy
                          |
                          v
                   SourceArn Matches
                          |
                          v
                   sqs:SendMessage
                          |
                          v
                     SQS Queue
                          |
                          v
                    ORD-5001 Received
```

### Faulty Architecture

```text
                 E-Commerce Application
                          |
                          v
                    SNS Publish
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
                   Incorrect SourceArn
                          |
                          X
                   sqs:SendMessage
                          |
                          v
                    Delivery Rejected
                          |
                          v
                   No ORD-5002 Receipt
```

### Recovered Architecture

```text
                      SNS Topic
                          |
                          v
                  Active Subscription
                          |
                          v
                Restored Queue Policy
                          |
                          v
                  Correct SourceArn
                          |
                          v
                    SQS Queue
                          |
                          v
                    ORD-5003 Received
```

### AWS Components

| Component | Purpose |
|---|---|
| SNS Topic | Receives published order events |
| SNS Subscription | Connects topic to queue |
| SQS Queue | Receives notifications |
| SQS Queue Policy | Authorizes delivery |
| IAM | Controls access to AWS operations |
| STS | Identifies the AWS caller |
| CloudWatch | Provides SNS delivery metrics |
| AWS CLI | Manages and investigates resources |
| Bash | Automates commands |
| jq | Generates and validates JSON policies |

---

## 05. Understanding SNS-to-SQS Delivery

SNS supports fan-out messaging architectures.

One SNS topic can distribute an event to multiple SQS queues.

### Example

```text
                 Order Application
                         |
                         v
                     SNS Topic
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
      Order Queue   Inventory Queue  Shipping Queue
          |              |              |
          v              v              v
      Order Worker   Inventory Worker Shipping Worker
```

### Delivery Requirements

Successful SNS-to-SQS delivery requires:

1. A valid SNS topic.
2. An existing SQS queue.
3. An active SNS subscription.
4. Correct subscription endpoint ARN.
5. A matching destination queue resource policy.
6. Correct encryption permissions where applicable.
7. A subscription filter that permits the message, if filtering is configured.

### Important Difference

Publishing and delivery are separate operations.

```text
SNS Publish Success != Guaranteed SQS Delivery
```

A MessageId confirms SNS accepted the publication.

Actual delivery must be verified through the destination or appropriate delivery evidence.

---

## 06. Understanding SQS Resource Policies

Amazon SQS supports resource-based policies.

These policies control which identities or AWS services may access a queue.

For SNS delivery, the queue policy must authorize the SNS service to perform:

```text
sqs:SendMessage
```

### Example Correct Policy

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

The account ID and resource names are illustrative.

### Important Fields

| Field | Purpose |
|---|---|
| Effect | Allows or denies access |
| Principal | Identifies the SNS service |
| Action | Required SQS operation |
| Resource | Destination queue |
| Condition | Restricts the authorized source |
| aws:SourceArn | Matches the source SNS topic ARN |

---

## 07. Understanding `aws:SourceArn`

The `aws:SourceArn` global condition key can restrict which AWS resource is authorized to invoke another service.

In SNS-to-SQS integrations, it can restrict message delivery to a specific SNS topic.

### Correct Condition

```text
Actual SNS Topic:
arn:aws:sns:us-east-1:ACCOUNT_ID:sns-lab05-order-events

Queue Policy SourceArn:
arn:aws:sns:us-east-1:ACCOUNT_ID:sns-lab05-order-events
```

Result:

```text
MATCH → Allow statement applies
```

### Incorrect Condition

```text
Actual SNS Topic:
arn:aws:sns:us-east-1:ACCOUNT_ID:sns-lab05-order-events

Queue Policy SourceArn:
arn:aws:sns:us-east-1:ACCOUNT_ID:sns-lab05-wrong-topic
```

Result:

```text
MISMATCH → Allow statement does not apply
```

### Authorization Concept

The matching condition is part of the Allow statement.

If the condition does not match, that statement does not grant permission.

Without another applicable Allow, the operation is implicitly denied.

### Security Importance

Correct SourceArn restrictions prevent unintended SNS topics from publishing messages to the SQS queue.

---

## 08. Understanding Implicit Deny Versus Explicit Deny

### Explicit Deny

A policy explicitly denies an operation.

```json
{
  "Effect": "Deny",
  "Action": "sqs:SendMessage",
  "Resource": "*"
}
```

### Implicit Deny

No applicable Allow authorizes the operation.

For example, an Allow statement might contain a condition that does not match the request.

### Lab Failure

```text
Allow sns.amazonaws.com
         |
         v
Action = sqs:SendMessage
         |
         v
SourceArn = Wrong Topic
         |
         X
Condition Does Not Match
         |
         v
No Applicable Allow
         |
         v
Implicit Deny
```

### Key Lesson

A policy may contain the expected action and principal but still fail authorization because its conditions are incorrect.

---

## 09. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Bash.
- jq.
- Valid AWS credentials.

### Relevant IAM Permissions

```text
sts:GetCallerIdentity

sns:CreateTopic
sns:GetTopicAttributes
sns:Publish
sns:Subscribe
sns:Unsubscribe
sns:ListSubscriptionsByTopic
sns:GetSubscriptionAttributes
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

These are the relevant actions, not a complete ready-to-attach IAM policy.

### Safety Requirements

- Use only dedicated lab resources.
- Verify AWS account and Region.
- Never modify production SQS policies.
- Save the original configuration.
- Apply the faulty policy only to the lab queue.
- Restore the correct policy during remediation.
- Use fabricated order IDs.
- Keep evidence out of public GitHub commits.
- Verify resource ownership before deletion.

### Project Tag

```text
Project = SNS-Troubleshooting-Lab05
```

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-sns-troubleshooting-labs

mkdir -p 05-sns-to-sqs-delivery-failure

cd 05-sns-to-sqs-delivery-failure

mkdir -p evidence
```

### Step 2 — Verify Tools

```bash
aws --version
jq --version
aws sts get-caller-identity
```

### Step 3 — Install jq if Necessary

```bash
sudo apt update
sudo apt install -y jq
```

### Step 4 — Configure Environment

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

export ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

export TOPIC_NAME="sns-lab05-order-events"
export QUEUE_NAME="sns-lab05-order-queue"

export PROJECT_TAG="SNS-Troubleshooting-Lab05"

export TOPIC_ARN="arn:aws:sns:${AWS_REGION}:${ACCOUNT_ID}:${TOPIC_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"
```

### Step 5 — Verify Environment

```bash
echo "$AWS_REGION"
echo "$ACCOUNT_ID"
echo "$TOPIC_ARN"
echo "$QUEUE_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Local evidence
evidence/

# Generated policies
correct-queue-policy.json
faulty-queue-policy.json
queue-attributes.json

# Local resource configuration
lab05-resources.env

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
.venv/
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

Expected for a new lab: topic-not-found response.

### Check SQS Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

Expected: queue-not-found response.

### Safety Check

If either resource exists, verify that it belongs to the intended lab before proceeding.

Do not overwrite or delete resources that belong to another workload.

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

### Step 2 — Inspect the Response

```bash
jq . evidence/topic-created.json
```

Expected structure:

```json
{
  "TopicArn": "arn:aws:sns:us-east-1:123456789012:sns-lab05-order-events"
}
```

The account number is illustrative.

### Step 3 — Validate Topic ARN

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

### Step 5 — Inspect Topic Information

```bash
jq '{
  TopicArn: .Attributes.TopicArn,
  Owner: .Attributes.Owner,
  SubscriptionsConfirmed: .Attributes.SubscriptionsConfirmed
}' evidence/topic-baseline.json
```

---

## 13. Create the SQS Queue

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
  --attribute-names QueueArn VisibilityTimeout \
  --region "$AWS_REGION"
```

### Step 4 — Save Queue Baseline

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names All \
  --region "$AWS_REGION" \
  > evidence/queue-baseline.json
```

### Step 5 — Back Up Initial Policy

```bash
jq -r '.Attributes.Policy // empty' \
  evidence/queue-baseline.json \
  > evidence/original-queue-policy.json
```

A newly created queue may not have an existing resource policy.

The next section creates the complete healthy policy used in this lab.

---

## 14. Create the Correct SQS Queue Policy

### Step 1 — Generate Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg topic "$TOPIC_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowSNSLab05Delivery",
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
  }' > correct-queue-policy.json
```

### Step 2 — Inspect Policy

```bash
jq . correct-queue-policy.json
```

### Step 3 — Prepare Queue Attributes

```bash
jq -n \
  --arg policy "$(jq -c . correct-queue-policy.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json
```

### Step 4 — Apply Policy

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
  > evidence/correct-policy-applied.json
```

### Step 6 — Inspect Active Policy

```bash
jq -r '.Attributes.Policy' \
  evidence/correct-policy-applied.json |
jq .
```

### Step 7 — Validate

```bash
jq -r '.Attributes.Policy' \
  evidence/correct-policy-applied.json |
jq -e \
  --arg topic "$TOPIC_ARN" \
  --arg queue "$QUEUE_ARN" '
  [
    .Statement[]
    | select(
        .Effect == "Allow"
        and .Principal.Service == "sns.amazonaws.com"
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

The queue authorizes delivery from the intended SNS topic without granting unrestricted SQS access.

---

## 15. Create the SNS Subscription

### Step 1 — Subscribe Queue

```bash
aws sns subscribe \
  --topic-arn "$TOPIC_ARN" \
  --protocol sqs \
  --notification-endpoint "$QUEUE_ARN" \
  --return-subscription-arn \
  --region "$AWS_REGION" \
  > evidence/subscription-created.json
```

### Step 2 — Extract Subscription ARN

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
' evidence/subscriptions-baseline.json
```

Expected:

```text
true
```

### Step 5 — Inspect Attributes

```bash
aws sns get-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscription-attributes.json
```

```bash
jq '{
  TopicArn: .Attributes.TopicArn,
  Protocol: .Attributes.Protocol,
  Endpoint: .Attributes.Endpoint,
  PendingConfirmation: .Attributes.PendingConfirmation
}' evidence/subscription-attributes.json
```

Expected:

```text
Protocol = sqs

PendingConfirmation = false
```

For this same-account configuration, automatic confirmation is normally expected.

---

## 16. Establish the Healthy Baseline

### Step 1 — Publish ORD-5001

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-5001","status":"CREATED"}' \
  --region "$AWS_REGION" \
  > evidence/baseline-publish.json
```

### Step 2 — Verify SNS Publication

```bash
jq -e '.MessageId != null' \
  evidence/baseline-publish.json
```

Expected:

```text
true
```

### Step 3 — Receive from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/baseline-receive.json
```

Repeat if the message is not immediately available.

### Step 4 — Inspect SNS Envelope

```bash
jq '.Messages[]?.Body | fromjson' \
  evidence/baseline-receive.json
```

### Example Message Structure

```json
{
  "Type": "Notification",
  "MessageId": "EXAMPLE-MESSAGE-ID",
  "TopicArn": "arn:aws:sns:us-east-1:123456789012:sns-lab05-order-events",
  "Subject": "OrderCreated",
  "Message": "{\"order_id\":\"ORD-5001\",\"status\":\"CREATED\"}"
}
```

Additional SNS metadata may be included.

### Step 5 — Verify Order ID

```bash
jq -e '
  [
    .Messages[]?
    | .Body
    | fromjson
    | .Message
    | fromjson
    | select(.order_id == "ORD-5001")
  ]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

### Step 6 — Extract Matching Receipt Handle

```bash
export BASELINE_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .Message | fromjson | .order_id)
      == "ORD-5001"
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

### Healthy Baseline Results

| Check | Expected Result |
|---|---|
| SNS Topic | Exists |
| SQS Queue | Exists |
| Subscription | Confirmed |
| SQS Policy | Correct |
| SourceArn | Matches |
| SNS Publish | Successful |
| SQS Delivery | Successful |
| ORD-5001 | Received |

---

## 17. Fault Injection — Incorrect SourceArn

### Objective

Modify the SQS queue policy so the SourceArn references an incorrect SNS topic.

### Step 1 — Define Incorrect Topic

```bash
export WRONG_TOPIC_ARN="arn:aws:sns:${AWS_REGION}:${ACCOUNT_ID}:sns-lab05-wrong-topic"
```

### Step 2 — Generate Faulty Policy

```bash
jq \
  --arg wrong "$WRONG_TOPIC_ARN" \
  '.Statement |= map(
    if .Sid == "AllowSNSLab05Delivery"
    then .Condition.ArnEquals["aws:SourceArn"] = $wrong
    else .
    end
  )' \
  correct-queue-policy.json \
  > faulty-queue-policy.json
```

### Step 3 — Inspect Faulty Policy

```bash
jq . faulty-queue-policy.json
```

### Step 4 — Compare Policies

```bash
diff \
  <(jq -S . correct-queue-policy.json) \
  <(jq -S . faulty-queue-policy.json)
```

Expected difference: the SourceArn now references `sns-lab05-wrong-topic`.

### Step 5 — Validate the Fault

```bash
jq -e \
  --arg wrong "$WRONG_TOPIC_ARN" '
  [
    .Statement[]
    | select(
        .Sid == "AllowSNSLab05Delivery"
        and .Condition.ArnEquals["aws:SourceArn"] == $wrong
      )
  ]
  | length == 1
' faulty-queue-policy.json
```

Expected:

```text
true
```

### Step 6 — Prepare Faulty Attributes

```bash
jq -n \
  --arg policy "$(jq -c . faulty-queue-policy.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json
```

### Step 7 — Apply Faulty Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 8 — Verify Applied Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/faulty-policy-applied.json
```

```bash
jq -r '.Attributes.Policy' \
  evidence/faulty-policy-applied.json |
jq .
```

### Step 9 — Confirm SourceArn Mismatch

```bash
jq -r '.Attributes.Policy' \
  evidence/faulty-policy-applied.json |
jq -e \
  --arg wrong "$WRONG_TOPIC_ARN" '
  [
    .Statement[]
    | select(
        .Sid == "AllowSNSLab05Delivery"
        and .Condition.ArnEquals["aws:SourceArn"] == $wrong
      )
  ]
  | length == 1
'
```

Expected:

```text
true
```

### Important Propagation Consideration

SQS queue policy updates can take time to propagate.

For a reliable fault test, confirm that the retrieved policy contains the incorrect SourceArn before publishing ORD-5002.

A recently changed policy may not be enforced consistently at every endpoint immediately.

### Fault Architecture

```text
Actual SNS Topic
sns-lab05-order-events
         |
         v
Active SNS Subscription
         |
         v
SQS Queue Policy
         |
         v
Allowed SourceArn:
sns-lab05-wrong-topic
         |
         X
Condition Mismatch
         |
         v
No Applicable Allow
         |
         v
SNS Delivery Rejected
```

---

## 18. Reproduce the Delivery Failure

### Step 1 — Verify Subscription Is Still Active

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-during-fault.json
```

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
' evidence/subscriptions-during-fault.json
```

Expected:

```text
true
```

### Step 2 — Record Fault Time

```bash
export FAULT_START=$(date -u '+%Y-%m-%dT%H:%M:%SZ')

echo "$FAULT_START" \
  > evidence/fault-start.txt
```

### Step 3 — Publish ORD-5002

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-5002","status":"CREATED"}' \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json
```

### Step 4 — Verify Successful Publish

```bash
jq -e '.MessageId != null' \
  evidence/fault-publish.json
```

Expected:

```text
true
```

### Step 5 — Attempt to Receive from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-receive.json
```

### Step 6 — Inspect Results

```bash
jq . evidence/fault-receive.json
```

A possible empty-queue result:

```json
{}
```

### Step 7 — Search for ORD-5002

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson?
    | .Message | fromjson?
    | select(.order_id == "ORD-5002")
  ]
  | length == 0
' evidence/fault-receive.json
```

Expected during the failure:

```text
true
```

### Step 8 — Inspect Queue Counts

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names \
    ApproximateNumberOfMessages \
    ApproximateNumberOfMessagesNotVisible \
  --region "$AWS_REGION" \
  > evidence/fault-queue-counts.json
```

### Step 9 — Inspect

```bash
jq . evidence/fault-queue-counts.json
```

### Important Evidence Limitation

SQS queue counts are approximate.

A single ReceiveMessage response cannot conclusively establish permanent message loss.

The stronger evidence is the combination of a confirmed SNS subscription, successful publication, incorrect SQS resource policy, and failure to observe the expected message.

SNS may also retry deliveries according to service behavior.

### Fault Findings

| Component | Expected Finding |
|---|---|
| SNS Topic | Healthy |
| Publish API | Successful |
| Subscription | Confirmed |
| SQS Queue | Exists |
| Queue Policy | Incorrect SourceArn |
| sqs:SendMessage | Not authorized by the mismatched Allow |
| ORD-5002 | Not received during fault |
| Root Cause | SourceArn mismatch |

---

## 19. Investigate the Root Cause

### Step 1 — Verify Caller Identity

```bash
aws sts get-caller-identity \
  > evidence/caller-identity.json
```

```bash
jq '{Account,Arn}' \
  evidence/caller-identity.json
```

### Step 2 — Verify SNS Topic

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-during-fault.json
```

### Step 3 — Verify Subscription Attributes

```bash
aws sns get-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscription-during-fault.json
```

```bash
jq '{
  TopicArn: .Attributes.TopicArn,
  Protocol: .Attributes.Protocol,
  Endpoint: .Attributes.Endpoint,
  PendingConfirmation: .Attributes.PendingConfirmation,
  FilterPolicy: .Attributes.FilterPolicy
}' evidence/subscription-during-fault.json
```

### Step 4 — Retrieve Queue Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-investigation.json
```

### Step 5 — Extract Active Policy

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-investigation.json \
  > evidence/active-queue-policy.json
```

### Step 6 — Inspect Configured SourceArn

```bash
jq -r '
  .Statement[]
  | select(.Sid == "AllowSNSLab05Delivery")
  | .Condition.ArnEquals["aws:SourceArn"]
' evidence/active-queue-policy.json
```

Expected: the wrong SNS topic ARN.

### Step 7 — Compare Actual and Configured ARNs

```bash
export POLICY_SOURCE_ARN=$(jq -r '
  .Statement[]
  | select(.Sid == "AllowSNSLab05Delivery")
  | .Condition.ArnEquals["aws:SourceArn"]
' evidence/active-queue-policy.json)

echo "Actual SNS Topic: $TOPIC_ARN"

echo "Policy SourceArn: $POLICY_SOURCE_ARN"
```

### Step 8 — Detect Mismatch

```bash
if [[ "$TOPIC_ARN" != "$POLICY_SOURCE_ARN" ]]; then

  echo "ROOT CAUSE FOUND"
  echo "Queue policy SourceArn does not match the SNS topic."

else

  echo "SourceArn matches."
  echo "Investigate other authorization conditions."

fi
```

Expected:

```text
ROOT CAUSE FOUND
Queue policy SourceArn does not match the SNS topic.
```

### Investigation Findings

| Check | Result |
|---|---|
| SNS Topic | Exists |
| SNS Publish | Successful |
| SQS Queue | Exists |
| Subscription | Confirmed |
| Protocol | sqs |
| SNS Principal | Correct |
| Required Action | sqs:SendMessage |
| Resource | Correct queue ARN |
| SourceArn | Incorrect |
| Authorization | Implicit deny |
| Root Cause | Queue policy condition mismatch |

### Production Lesson

The presence of an Allow statement does not guarantee authorization.

All applicable conditions must also match.

---

## 20. Root Cause Analysis — Five Whys

### Primary Root Cause

The SQS queue resource policy contained an incorrect `aws:SourceArn` condition that prevented the actual SNS topic from delivering messages.

### Five Whys

**Why 1 — Why wasn't ORD-5002 delivered?**

SNS could not successfully send the notification to SQS.

**Why 2 — Why couldn't SNS deliver the message?**

The queue policy didn't authorize the request from the real SNS topic.

**Why 3 — Why didn't the policy authorize it?**

The SourceArn condition referenced another topic.

**Why 4 — Why didn't the Allow statement grant access?**

The condition didn't match the actual SNS topic ARN.

**Why 5 — How can this be prevented?**

Use infrastructure as code, validate resource references, implement policy testing, and perform end-to-end messaging checks after deployment.

### Root Cause Diagram

```text
SQS Queue Policy Modified
          |
          v
Incorrect SourceArn
          |
          v
SNS Delivery Request
          |
          v
SourceArn Does Not Match
          |
          v
Allow Statement Not Applicable
          |
          v
Implicit Deny
          |
          v
Notification Not Delivered
```

### Root Cause Classification

| Category | Finding |
|---|---|
| Primary AWS Service | SNS |
| Destination Service | SQS |
| Failed Authorization | sqs:SendMessage |
| Faulty Component | SQS Queue Policy |
| Faulty Condition | aws:SourceArn |
| Authorization Result | Implicit Deny |
| SNS Publish | Operational |
| SNS Subscription | Operational |
| Remediation | Restore correct SourceArn |

---

## 21. Remediation — Restore Correct Queue Policy

### Step 1 — Validate Original Healthy Policy

```bash
jq -e \
  --arg topic "$TOPIC_ARN" \
  --arg queue "$QUEUE_ARN" '
  [
    .Statement[]
    | select(
        .Sid == "AllowSNSLab05Delivery"
        and .Effect == "Allow"
        and .Principal.Service == "sns.amazonaws.com"
        and .Action == "sqs:SendMessage"
        and .Resource == $queue
        and .Condition.ArnEquals["aws:SourceArn"] == $topic
      )
  ]
  | length == 1
' correct-queue-policy.json
```

Expected:

```text
true
```

### Step 2 — Prepare Correct Attributes

```bash
jq -n \
  --arg policy "$(jq -c . correct-queue-policy.json)" \
  '{Policy:$policy}' \
  > queue-attributes.json
```

### Step 3 — Restore the Queue Policy

```bash
aws sqs set-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attributes file://queue-attributes.json \
  --region "$AWS_REGION"
```

### Step 4 — Retrieve Restored Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-restored.json
```

### Step 5 — Verify Correct SourceArn

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-restored.json |
jq -e \
  --arg topic "$TOPIC_ARN" '
  [
    .Statement[]
    | select(
        .Sid == "AllowSNSLab05Delivery"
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

### Step 6 — Save Restored Policy

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-restored.json \
  > evidence/restored-queue-policy.json
```

### Step 7 — Compare Policies

```bash
diff \
  <(jq -S . correct-queue-policy.json) \
  <(jq -S . evidence/restored-queue-policy.json)
```

Expected: no differences.

### Remediation Finding

The original least-privilege queue policy has been restored.

SNS is once again authorized to send messages from the intended topic.

No broader queue permissions were required.

---

## 22. Recovery Verification — Publish ORD-5003

### Step 1 — Verify Subscription Is Active

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-recovered.json
```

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

### Step 2 — Publish ORD-5003

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-5003","status":"CREATED"}' \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 3 — Verify SNS Publication

```bash
jq -e '.MessageId != null' \
  evidence/recovery-publish.json
```

Expected:

```text
true
```

### Step 4 — Receive SQS Message

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/recovery-receive.json
```

Repeat if ORD-5003 is not immediately visible.

### Step 5 — Inspect Message Envelope

```bash
jq '.Messages[]?.Body | fromjson' \
  evidence/recovery-receive.json
```

### Step 6 — Verify ORD-5003

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | .Message | fromjson
    | select(.order_id == "ORD-5003")
  ]
  | length > 0
' evidence/recovery-receive.json
```

Expected:

```text
true
```

### Step 7 — Extract Matching Receipt Handle

```bash
export RECOVERY_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .Message | fromjson | .order_id)
      == "ORD-5003"
    )
  | .ReceiptHandle
' evidence/recovery-receive.json)
```

### Step 8 — Delete Verified Message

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

### Recovery Findings

| Check | Healthy | Fault | Recovery |
|---|---|---|---|
| SNS Topic | Healthy | Healthy | Healthy |
| Subscription | Confirmed | Confirmed | Confirmed |
| SQS Queue | Healthy | Healthy | Healthy |
| SourceArn | Correct | Incorrect | Correct |
| Delivery Authorization | Allowed | Not allowed | Allowed |
| Test Order | ORD-5001 | ORD-5002 | ORD-5003 |
| Message Receipt | Verified | Not observed during fault | Verified |

### Important Retry Behavior

Restoring the queue policy does not guarantee ORD-5002 is permanently lost or automatically recovered.

SNS may retry failed SQS deliveries.

If retries are still pending when the policy is repaired, the original message may arrive.

If retries are exhausted, SNS can discard the message unless a subscription dead-letter queue is configured.

For production systems, review the actual delivery outcome before deciding whether a missed event must be republished.

---

## 23. CloudWatch Monitoring and Delivery Investigation

### Relevant SNS Metrics

| Metric | Purpose |
|---|---|
| NumberOfMessagesPublished | Messages published to SNS |
| NumberOfNotificationsDelivered | Successful deliveries |
| NumberOfNotificationsFailed | Failed deliveries after SNS stops attempting |
| NumberOfNotificationsFilteredOut | Messages filtered by subscription rules |

### Step 1 — Configure Time Window

```bash
export START_TIME=$(date -u -d '30 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 2 — Retrieve Published-Message Metrics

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

### Step 3 — Retrieve Delivered-Notification Metrics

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

### Step 4 — Retrieve Failed-Notification Metrics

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

### Step 5 — Inspect Evidence

```bash
jq . evidence/messages-published.json

jq . evidence/notifications-delivered.json

jq . evidence/notifications-failed.json
```

### Production Interpretation

Publishing metrics can increase while delivery is unsuccessful.

Delivery-failure metrics for SQS may reflect final failed deliveries after SNS stops retrying, not every individual rejected attempt.

CloudWatch metrics can arrive with a delay.

For detailed delivery-attempt information, configure SNS delivery status logging where supported.

We will explore this in Lab 08.

### SNS Subscription Dead-Letter Queues

An SNS subscription can be configured with an SQS dead-letter queue to retain messages that SNS cannot deliver after its retry policy is exhausted.

An SNS subscription DLQ is different from the destination queue's own redrive-policy DLQ.

The former handles failures delivering from SNS to the subscribed endpoint; the latter handles messages that have already entered SQS but cannot be processed successfully.

---

## 24. Production Troubleshooting Decision Tree

```text
           SNS-to-SQS Notification Missing
                        |
                        v
                  Verify Publish
                        |
                   Successful?
                    /      \
                  No        Yes
                  |          |
                  v          v
              Check IAM   Check Subscription
                             |
                         Confirmed?
                          /      \
                        No        Yes
                        |          |
                        v          v
                  Fix State     Check Filters
                                   |
                                   v
                              Check Queue
                                   |
                                   v
                            Inspect SQS Policy
                                   |
                                   v
                         Allow sqs:SendMessage?
                              /        \
                            No          Yes
                            |            |
                            v            v
                        Fix Policy   Check Principal
                                         |
                                         v
                                  Check SourceArn
                                         |
                                         v
                                    Match Topic?
                                     /      \
                                   No        Yes
                                   |          |
                                   v          v
                               Fix ARN     Check KMS
                                   |          |
                                   +----+-----+
                                        |
                                        v
                                  Publish Test
                                        |
                                        v
                                  Verify SQS Receipt
```

### Common Causes

| Symptom | Possible Root Cause |
|---|---|
| Publish AccessDenied | Publisher IAM or SNS topic policy |
| Subscription missing | Incorrect subscription configuration |
| Pending subscription | Confirmation incomplete |
| Queue receives nothing | Destination permissions or filtering |
| Wrong SourceArn | SQS policy condition mismatch |
| Wrong principal | SQS policy does not authorize SNS |
| Wrong queue ARN | Invalid subscription endpoint |
| Encrypted queue failure | KMS permission problem |
| Filtered notification | SNS subscription FilterPolicy |
| Repeated delivery failures | Destination access or availability problem |

---

## 25. Cloud Security Engineering Considerations

### Least Privilege

Grant only the SQS permissions required for SNS delivery.

### Resource-Based Authorization

Remember that publishing to SNS and delivering to SQS are separate authorization steps.

### Confused-Deputy Protection

Restrict the queue policy with the intended SNS topic ARN.

### SourceArn Validation

Validate source ARNs after infrastructure changes.

### Configuration Management

Manage SNS and SQS policies through reviewed infrastructure as code.

### Encryption

If using customer-managed KMS keys, ensure the applicable policies permit encrypted SNS-to-SQS delivery.

### Monitoring

Use SNS CloudWatch metrics, delivery status logging, and subscription DLQs as appropriate for production workloads.

### Event Reliability

Plan for delivery retries, duplicate messages, and recovery of events that could not reach the destination.

### Idempotent Processing

Consumers should be able to recognize duplicate business events using stable identifiers.

### Security Principle

**A correctly configured SNS topic and subscription are not sufficient for secure delivery. The destination resource policy must also authorize the actual SNS source.**

---

## 26. Production Prevention and Best Practices

### Infrastructure as Code

Use Terraform or CloudFormation to define SNS topics, subscriptions, SQS queues, and policies.

### Avoid Hardcoded Incorrect ARNs

Reference the actual SNS topic resource when constructing SourceArn conditions.

### Policy Validation

Review the principal, action, resource, and condition together.

### Deployment Testing

After changes to queue policies, verify actual SNS-to-SQS message delivery.

### Change Control

Require review for security policy modifications affecting messaging infrastructure.

### Delivery Monitoring

Monitor successful and failed notification deliveries.

### Subscription DLQ

Use an appropriately configured subscription dead-letter queue for workloads requiring protection against exhausted SNS delivery attempts.

### Retry Awareness

Do not assume a temporarily failed SNS message is immediately discarded.

### Recovery Planning

Maintain a recoverable source of critical business events when delivery guarantees require one.

### Idempotency

Design downstream consumers to safely handle possible duplicate deliveries or republished events.

---

## 27. Cost Management

### Potential Charges

| Resource | Billing Consideration |
|---|---|
| SNS Standard Topic | Publish and delivery usage |
| SQS Standard Queue | Request usage |
| CloudWatch Metrics | Applicable monitoring usage |
| IAM | No separate standard IAM charge |

### Cost Controls

- Create one SNS topic.
- Create one SQS queue.
- Publish only the three planned test messages.
- Avoid continuous receive loops.
- Keep the workload small.
- Do not create unnecessary EC2 instances.
- Delete temporary resources after verification.

Actual costs depend on the AWS account's usage and current pricing.

---

## 28. Save Environment and Cleanup

### Step 1 — Save Variables

```bash
cat > lab05-resources.env <<EOF
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export ACCOUNT_ID="$ACCOUNT_ID"
export TOPIC_NAME="$TOPIC_NAME"
export TOPIC_ARN="$TOPIC_ARN"
export QUEUE_NAME="$QUEUE_NAME"
export QUEUE_ARN="$QUEUE_ARN"
export QUEUE_URL="$QUEUE_URL"
export SUBSCRIPTION_ARN="$SUBSCRIPTION_ARN"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab05-resources.env
```

### Step 2 — Restore Later

```bash
source lab05-resources.env
```

### Step 3 — Verify SNS Ownership

```bash
aws sns list-tags-for-resource \
  --resource-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 4 — Verify SQS Ownership

```bash
aws sqs list-queue-tags \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

Confirm both resources contain:

```text
Project = SNS-Troubleshooting-Lab05
```

### Step 5 — Verify Queue Policy Restored

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" |
jq -r '.Attributes.Policy' |
jq -e \
  --arg topic "$TOPIC_ARN" '
  [
    .Statement[]
    | select(
        .Sid == "AllowSNSLab05Delivery"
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

### Step 6 — Verify Active Subscription

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 7 — Unsubscribe SQS

```bash
aws sns unsubscribe \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION"
```

### Step 8 — Delete SNS Topic

```bash
aws sns delete-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 9 — Delete SQS Queue

```bash
aws sqs delete-queue \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

### Step 10 — Verify SNS Deletion

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected: topic-not-found error.

### Step 11 — Verify SQS Deletion

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

Expected after deletion propagates: queue-not-found error.

### Cleanup Summary

| Resource | Expected Final State |
|---|---|
| SNS Topic | Deleted |
| SNS Subscription | Removed |
| SQS Queue | Deleted |
| Faulty Queue Policy | Corrected before deletion |
| Original Healthy Policy | Restored before cleanup |
| IAM Roles | None created |
| IAM Users | Unchanged |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-SNS-005 |
| AWS Services | SNS, SQS |
| Region | us-east-1 |
| SNS Topic | sns-lab05-order-events |
| SQS Queue | sns-lab05-order-queue |
| Subscription | Confirmed |
| Fault Type | SQS policy misconfiguration |
| Incorrect Field | aws:SourceArn |
| Healthy Message | ORD-5001 |
| Fault Message | ORD-5002 |
| Recovery Message | ORD-5003 |
| Root Cause | Incorrect SourceArn |
| Remediation | Restore correct queue policy |
| Verification | SQS receipt |
| Incident Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured AWS CLI and lab directory |
| SNS Setup | Created topic |
| SQS Setup | Created queue |
| Authorization | Applied correct SQS policy |
| Integration | Created SNS subscription |
| Baseline | Delivered ORD-5001 |
| Fault Injection | Changed SourceArn |
| Detection | ORD-5002 not received during fault |
| Investigation | Compared source ARNs |
| Root Cause | Queue-policy mismatch |
| Remediation | Restored correct policy |
| Recovery | Delivered ORD-5003 |
| Monitoring | Investigated SNS metrics |
| Closure | Deleted temporary resources |

This is the simulated lab sequence, not measured production incident timing.

### Interview Questions and Answers

**Q1. Why might SNS Publish succeed but SQS receive no message?**

The subscription might be missing or filtered, the destination queue policy might deny SNS, or encryption permissions might be incorrect.

**Q2. What permission must SQS grant SNS?**

`sqs:SendMessage`.

**Q3. What is the SNS service principal?**

`sns.amazonaws.com` for the standard same-Region SNS-to-SQS configuration used here.

**Q4. What is aws:SourceArn?**

A condition key used to restrict access based on the AWS resource making the service-to-service request.

**Q5. Why did this lab's delivery fail?**

The queue policy's SourceArn referenced a topic different from the actual publisher.

**Q6. Was this an explicit deny?**

No. The incorrect condition prevented the Allow statement from applying, resulting in an implicit deny.

**Q7. What is the difference between a topic policy and a queue policy?**

The SNS topic policy controls access to SNS. The SQS queue policy controls access to the destination queue.

**Q8. Why did SNS Subscribe remain successful?**

The faulty policy was applied to SQS delivery authorization, not SNS subscription creation.

**Q9. How can you inspect the queue policy?**

Use `aws sqs get-queue-attributes --attribute-names Policy`.

**Q10. How do you update the queue policy?**

Use `aws sqs set-queue-attributes` with the Policy attribute.

**Q11. What does a successful SNS MessageId prove?**

SNS accepted the published message, not that a subscriber received it.

**Q12. How do you verify actual SQS delivery?**

Receive and inspect the message from the queue.

**Q13. Does SNS retry failed SQS deliveries?**

SNS has delivery retry behavior, and outcomes depend on the failure type and retry policy.

**Q14. What is an SNS subscription DLQ?**

An SQS queue configured to retain notifications that SNS could not deliver after exhausting applicable delivery attempts.

**Q15. Why are DLQs useful?**

They help preserve undelivered notifications for investigation and recovery.

**Q16. Can KMS cause SNS-to-SQS delivery failures?**

Yes. Customer-managed encryption keys may require additional permissions.

**Q17. Why use SourceArn instead of allowing all SNS topics?**

It reduces unintended access to the queue.

**Q18. How can CloudWatch help?**

It provides publication and delivery metrics that support investigation.

**Q19. How would you prevent the issue?**

Use infrastructure as code, review resource policies, validate ARNs, and run end-to-end deployment tests.

**Q20. How would you explain this lab in an interview?**

I created a production-style Amazon SNS-to-SQS messaging integration using AWS CLI and Bash.

I configured a secure SQS resource policy allowing the SNS service to send messages from the intended topic.

I established a healthy baseline by publishing an order event and verifying its receipt in SQS.

Next, I deliberately changed the SQS queue policy's SourceArn condition to reference another SNS topic.

SNS publishing continued to succeed, and the subscription remained confirmed, but the queue stopped receiving the expected notification.

I investigated the topic, subscription, queue policy, and SourceArn condition.

I identified the incorrect queue resource policy as the root cause.

I restored the original least-privilege policy and verified successful delivery of a new order event.

Finally, I reviewed CloudWatch metrics, delivery retries, security controls, and resource cleanup.

This demonstrated SNS-to-SQS authorization troubleshooting, policy evaluation, root cause analysis, and production-style remediation.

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
│   ├── README.md
│   ├── .gitignore
│   ├── correct-queue-policy.json
│   ├── faulty-queue-policy.json
│   ├── queue-attributes.json
│   ├── lab05-resources.env
│   │
│   └── evidence/
│       ├── topic-created.json
│       ├── topic-baseline.json
│       ├── queue-created.json
│       ├── queue-baseline.json
│       ├── original-queue-policy.json
│       ├── correct-policy-applied.json
│       ├── subscription-created.json
│       ├── subscriptions-baseline.json
│       ├── subscription-attributes.json
│       ├── baseline-publish.json
│       ├── baseline-receive.json
│       ├── faulty-policy-applied.json
│       ├── subscriptions-during-fault.json
│       ├── fault-start.txt
│       ├── fault-publish.json
│       ├── fault-receive.json
│       ├── fault-queue-counts.json
│       ├── caller-identity.json
│       ├── topic-during-fault.json
│       ├── subscription-during-fault.json
│       ├── queue-policy-investigation.json
│       ├── active-queue-policy.json
│       ├── queue-policy-restored.json
│       ├── restored-queue-policy.json
│       ├── subscriptions-recovered.json
│       ├── recovery-publish.json
│       ├── recovery-receive.json
│       ├── messages-published.json
│       ├── notifications-delivered.json
│       └── notifications-failed.json
│
├── 06-sns-message-filter-misconfiguration/
├── 07-sns-to-lambda-invocation-failure/
└── 08-sns-delivery-status-investigation/
```

### Recommended Public GitHub Structure

```text
05-sns-to-sqs-delivery-failure/
├── README.md
└── .gitignore
```

The generated account-specific policies and private evidence are excluded from Git by default.

All required commands for recreating the policy files are documented in this README.

### Recommended `.gitignore`

```gitignore
# AWS evidence
evidence/

# Generated AWS policies
correct-queue-policy.json
faulty-queue-policy.json
queue-attributes.json

# Local resource configuration
lab05-resources.env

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
- SNS-to-SQS architecture.
- SNS Publish API.
- SNS Subscribe API.
- SQS resource policies.
- `sqs:SendMessage`.
- SNS service principals.
- `aws:SourceArn`.
- IAM implicit deny.
- Resource-based authorization.
- SNS notification envelopes.
- SQS ReceiveMessage.
- SQS DeleteMessage.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq.
- JSON policy generation.
- Controlled fault injection.
- Authorization troubleshooting.
- Root cause analysis.
- Least-privilege remediation.
- CloudWatch metrics.
- Delivery retry awareness.
- Dead-letter queue concepts.
- Cloud security engineering.
- Resource cleanup.

### Lessons Learned

This lab demonstrates how a destination resource policy can interrupt SNS-to-SQS message delivery even when SNS publishing and subscription configuration are healthy.

We built a working integration and verified the successful delivery of ORD-5001.

We then introduced an incorrect `aws:SourceArn` into the SQS queue policy.

The topic continued accepting published messages, and the subscription remained confirmed.

However, the queue policy no longer authorized delivery from the actual SNS topic.

We investigated the active policy, compared the configured SourceArn with the real topic ARN, and identified the mismatch.

We restored the original policy and verified successful delivery of ORD-5003.

Finally, we reviewed monitoring, retry behavior, security controls, and cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-SNS-005 |
| Scenario | SNS-to-SQS Delivery Failure |
| SNS Topic | sns-lab05-order-events |
| SQS Queue | sns-lab05-order-queue |
| Region | us-east-1 |
| Baseline Order | ORD-5001 |
| Baseline Delivery | Successful |
| Fault Injection | Incorrect SourceArn |
| Fault Order | ORD-5002 |
| Fault Observation | Message not received during fault |
| Root Cause | SQS resource policy |
| Authorization | Implicit Deny |
| Remediation | Restore correct policy |
| Recovery Order | ORD-5003 |
| Recovery Delivery | Verified |
| Security Review | Covered |
| Monitoring | Investigated |
| Cleanup | Temporary resources deleted |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon SNS-to-SQS delivery requires more than a healthy SNS topic and confirmed subscription.

The destination queue must authorize the SNS service using an applicable resource-based permission.

An incorrect `aws:SourceArn` condition can prevent delivery without causing the original Publish API to fail.

Cloud Engineers and Cloud Security Engineers must understand how service-to-service authorization works and how to validate message delivery at the destination.

This lab demonstrates how to reproduce a policy-related delivery failure, isolate the root cause, restore least-privilege access, and verify recovery.

**Key Takeaway:** A confirmed SNS subscription does not guarantee successful SQS delivery. The destination queue policy must authorize `sqs:SendMessage` from the actual publishing SNS topic.

---

## Official AWS Documentation

- [Amazon SNS Developer Guide](https://docs.aws.amazon.com/sns/latest/dg/welcome.html)
- [Subscribe an SQS Queue to an SNS Topic](https://docs.aws.amazon.com/sns/latest/dg/subscribe-sqs-queue-to-sns-topic.html)
- [Amazon SNS-to-SQS Integration](https://docs.aws.amazon.com/sns/latest/dg/sns-sqs-as-subscriber.html)
- [Troubleshoot SNS-to-SQS Delivery Failures](https://repost.aws/knowledge-center/sns-sqs-subscriptions-notifications)
- [Amazon SNS Message Delivery Retries](https://docs.aws.amazon.com/sns/latest/dg/sns-message-delivery-retries.html)
- [Amazon SNS Dead-Letter Queues](https://docs.aws.amazon.com/sns/latest/dg/sns-dead-letter-queues.html)
- [Monitoring Amazon SNS with CloudWatch](https://docs.aws.amazon.com/sns/latest/dg/sns-monitoring-using-cloudwatch.html)
- [AWS CLI — SNS Publish](https://docs.aws.amazon.com/cli/latest/reference/sns/publish.html)
- [AWS CLI — SNS Subscribe](https://docs.aws.amazon.com/cli/latest/reference/sns/subscribe.html)
- [AWS CLI — SQS GetQueueAttributes](https://docs.aws.amazon.com/cli/latest/reference/sqs/get-queue-attributes.html)
- [AWS CLI — SQS SetQueueAttributes](https://docs.aws.amazon.com/cli/latest/reference/sqs/set-queue-attributes.html)
- [AWS CLI — SQS ReceiveMessage](https://docs.aws.amazon.com/cli/latest/reference/sqs/receive-message.html)
- [Amazon SNS Pricing](https://aws.amazon.com/sns/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)