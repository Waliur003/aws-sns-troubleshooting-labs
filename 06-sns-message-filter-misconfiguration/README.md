# Lab 06 — Amazon SNS Message Filter Misconfiguration

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to troubleshoot an Amazon Simple Notification Service (SNS) message delivery problem caused by an incorrectly configured subscription filter policy.

Amazon SNS supports message filtering, allowing subscribers to receive only messages that match specified conditions.

Organizations use SNS filtering in event-driven systems to route different event types to different microservices.

For example, an e-commerce application might publish order, payment, and shipping events through the same SNS topic.

An order-processing service might need only `ORDER_CREATED` events, while a payment-processing service needs `PAYMENT_COMPLETED` events.

This is accomplished using SNS subscription filter policies.

However, incorrect filter conditions can prevent legitimate notifications from reaching their destinations.

In this lab, we create a working Amazon SNS-to-SQS integration and verify successful message delivery.

We then deliberately configure the SNS subscription to accept `PAYMENT_COMPLETED` events instead of `ORDER_CREATED` events.

SNS continues accepting publications, and the SQS subscription remains confirmed, but the intended order messages are filtered out.

We investigate the subscription configuration, compare the filter policy with the published message attributes, identify the root cause, restore the correct filter, and verify recovery.

Finally, we review CloudWatch metrics, security considerations, production prevention strategies, and resource cleanup.

### Primary Learning Outcome

A successful SNS Publish response and a confirmed subscription do not guarantee delivery when an SNS filter policy excludes the published message.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-SNS-006 |
| Lab Name | SNS Message Filter Misconfiguration |
| Difficulty | Intermediate–Advanced |
| Primary Service | Amazon SNS |
| Destination Service | Amazon SQS |
| Supporting Services | IAM, STS, CloudWatch |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| SNS Topic | `sns-lab06-order-events` |
| SQS Queue | `sns-lab06-order-queue` |
| Subscription Protocol | `sqs` |
| Filter Scope | `MessageAttributes` |
| Filter Key | `event_type` |
| Correct Filter | `ORDER_CREATED` |
| Faulty Filter | `PAYMENT_COMPLETED` |
| Baseline Message | ORD-6001 |
| Control Message | PAY-6002 |
| Fault Message | ORD-6003 |
| Recovery Message | ORD-6004 |
| Root Cause | Incorrect subscription FilterPolicy |
| Remediation | Restore correct event filter |
| Verification | Successful SQS receipt |
| Project Tag | SNS-Troubleshooting-Lab06 |
| Cleanup | Delete subscription, topic, and queue |

### Incident Classification

**Category:** AWS Event-Driven Messaging Failure

**Affected Component:** SNS Subscription FilterPolicy

**Failure Type:** Incorrect Event Routing

**Business Impact:** Order-created events are published successfully but are not delivered to the order-processing queue.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon SNS message filtering.
2. Amazon SNS topics.
3. Amazon SQS subscriptions.
4. SNS Publish API.
5. SNS subscription attributes.
6. SNS FilterPolicy.
7. FilterPolicyScope.
8. MessageAttributes filtering.
9. MessageBody filtering.
10. SNS message attributes.
11. Exact string matching.
12. Filter policy propagation.
13. SNS-to-SQS delivery.
14. SQS resource-based policies.
15. `sqs:SendMessage`.
16. `aws:SourceArn`.
17. AWS CLI troubleshooting.
18. Linux Bash.
19. jq JSON processing.
20. Controlled fault injection.
21. SNS delivery investigation.
22. CloudWatch filtering metrics.
23. Root cause analysis.
24. Configuration remediation.
25. End-to-end verification.
26. Cloud security engineering.
27. Operational incident prevention.
28. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce application publishes multiple event types to one SNS topic.

Examples include:

```text
ORDER_CREATED
PAYMENT_COMPLETED
ORDER_CANCELLED
SHIPMENT_CREATED
```

Different consumers subscribe to the topic.

The order-processing service uses an SQS queue and should receive only `ORDER_CREATED` events.

### Expected Behavior

When the application publishes:

```json
{
  "order_id": "ORD-6001",
  "event_type": "ORDER_CREATED"
}
```

The message should be delivered to the order-processing SQS queue.

### Production Failure

After a Terraform deployment, the subscription filter policy accidentally changes from:

```json
{
  "event_type": ["ORDER_CREATED"]
}
```

to:

```json
{
  "event_type": ["PAYMENT_COMPLETED"]
}
```

The publisher continues operating.

The SNS topic remains available.

The SQS subscription remains confirmed.

The SQS queue policy continues allowing delivery.

However, order-created notifications are excluded by the subscription filter.

### Production Symptoms

- SNS Publish succeeds.
- SNS returns MessageId.
- SQS subscription exists.
- SQS permissions are correct.
- Payment events can reach the queue.
- Order-created events do not reach the queue.
- SNS filtered-notification metrics may increase.

### Potential Business Impact

- Missing order-processing events.
- Delayed fulfillment.
- Incorrect event routing.
- Missing inventory updates.
- Unprocessed orders.
- Increased operational incidents.
- Potential business workflow disruption.

### Incident Objective

Identify the incorrect filter condition, restore event routing, and verify delivery of the intended messages.

---

## 04. AWS Architecture

### Healthy Architecture

```text
                E-Commerce Application
                         |
                         v
                    Amazon SNS
                     Order Topic
                         |
                         v
                  SNS Subscription
                         |
                         v
                   FilterPolicy
             event_type = ORDER_CREATED
                         |
                         v
                    Filter Matches
                         |
                         v
                     SQS Queue
                         |
                         v
                 Order Processing
```

### Faulty Architecture

```text
                E-Commerce Application
                         |
                         v
                     SNS Topic
                         |
                         v
                  SNS Subscription
                         |
                         v
                   FilterPolicy
           event_type = PAYMENT_COMPLETED
                         |
                         v
               Published Event Type
                    ORDER_CREATED
                         |
                         X
                   Filter Mismatch
                         |
                         v
                Notification Excluded
                         |
                         X
                     SQS Queue
```

### Recovered Architecture

```text
                     SNS Topic
                         |
                         v
                Correct FilterPolicy
               event_type = ORDER_CREATED
                         |
                         v
                    Match Found
                         |
                         v
                   SQS Delivery
                         |
                         v
                    ORD-6004
                         |
                         v
                  Recovery Verified
```

### AWS Components

| Component | Purpose |
|---|---|
| SNS Topic | Receives application events |
| SNS Subscription | Connects SNS to SQS |
| FilterPolicy | Controls which events are delivered |
| FilterPolicyScope | Selects the source evaluated by the filter |
| MessageAttributes | Carries routing metadata |
| SQS Queue | Receives matching notifications |
| SQS Queue Policy | Authorizes SNS delivery |
| IAM | Controls AWS operations |
| STS | Identifies the AWS caller |
| CloudWatch | Provides filtering and delivery metrics |
| AWS CLI | Executes lab operations |
| Bash | Automates troubleshooting |
| jq | Processes JSON configuration and evidence |

---

## 05. Understanding SNS Message Filtering

Amazon SNS message filtering allows subscriptions to accept or reject notifications based on configured criteria.

### Basic Architecture

```text
                  Event Publisher
                         |
                         v
                     SNS Topic
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
     Order Filter    Payment Filter   Shipping Filter
          |              |              |
          v              v              v
     Order Queue     Payment Queue    Shipping Queue
```

### Example

A subscription has:

```json
{
  "event_type": ["ORDER_CREATED"]
}
```

It receives matching `ORDER_CREATED` events.

A `PAYMENT_COMPLETED` event does not match and is excluded.

### Important Concept

SNS filtering happens before notification delivery to the subscriber.

A filtered notification is not the same as a failed delivery attempt.

SNS intentionally excludes it based on the subscription's routing conditions.

---

## 06. Understanding FilterPolicy

`FilterPolicy` is a subscription attribute containing JSON-based filtering conditions.

### Example

```json
{
  "event_type": ["ORDER_CREATED"]
}
```

### Main Components

| Component | Meaning |
|---|---|
| `event_type` | Filter key |
| `ORDER_CREATED` | Accepted string value |
| JSON array | Accepted values |
| FilterPolicy | Subscription routing configuration |

### Exact String Matching

For ordinary exact string matching, SNS compares the message attribute value with the allowed values.

The comparison is case-sensitive.

Example:

```text
ORDER_CREATED != order_created
```

### Multiple Values

A subscription can accept multiple values:

```json
{
  "event_type": [
    "ORDER_CREATED",
    "ORDER_CANCELLED"
  ]
}
```

This accepts either event type for the specified key.

### Multiple Keys

Example:

```json
{
  "event_type": ["ORDER_CREATED"],
  "environment": ["production"]
}
```

For this policy, the message must satisfy both filter keys.

---

## 07. Understanding FilterPolicyScope

The `FilterPolicyScope` subscription attribute determines which part of an SNS notification is evaluated.

SNS supports two main scopes.

### MessageAttributes

SNS evaluates message attributes attached to the published notification.

Example:

```json
{
  "event_type": {
    "DataType": "String",
    "StringValue": "ORDER_CREATED"
  }
}
```

Subscription filter:

```json
{
  "event_type": ["ORDER_CREATED"]
}
```

### MessageBody

SNS evaluates properties within the JSON message body.

Example message body:

```json
{
  "order_id": "ORD-6001",
  "event_type": "ORDER_CREATED"
}
```

### Comparison

| Scope | Evaluated Source |
|---|---|
| MessageAttributes | SNS message attributes |
| MessageBody | JSON properties in the message body |

### Lab Configuration

```text
FilterPolicyScope = MessageAttributes
```

This is also the default scope.

### Production Lesson

A filter policy can be logically correct but still fail to match if its scope points to the wrong source.

---

## 08. Understanding Filter Policy Propagation

Amazon SNS uses a distributed service architecture.

Changes to subscription filter policies may require time to become fully effective.

AWS documents that additions and changes to filter policies can take up to 15 minutes to propagate.

### Why This Matters

Immediately after changing a filter, different delivery workers may not yet apply the latest configuration.

### Example

```text
FilterPolicy Updated
        |
        v
GetSubscriptionAttributes Shows New Policy
        |
        v
Policy Propagation Still Occurring
        |
        v
Delivery Behavior May Be Transitional
        |
        v
Policy Fully Effective
```

### Production Rule

Do not diagnose filtering failures based only on a test performed immediately after a filter update.

Inspect the applied configuration and allow propagation before evaluating delivery behavior.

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
sns:SetSubscriptionAttributes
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

These are relevant actions, not a complete IAM policy.

### Safety Requirements

- Use only dedicated Lab 06 resources.
- Verify account and Region.
- Do not modify production SNS filters.
- Use fabricated order and payment events.
- Keep resource-specific evidence private.
- Confirm the subscription before testing.
- Validate the SQS queue policy.
- Avoid unnecessary AWS resources.
- Clean up after completing the lab.

### Project Tag

```text
Project = SNS-Troubleshooting-Lab06
```

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-sns-troubleshooting-labs

mkdir -p 06-sns-message-filter-misconfiguration

cd 06-sns-message-filter-misconfiguration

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

export TOPIC_NAME="sns-lab06-order-events"
export QUEUE_NAME="sns-lab06-order-queue"

export PROJECT_TAG="SNS-Troubleshooting-Lab06"

export TOPIC_ARN="arn:aws:sns:${AWS_REGION}:${ACCOUNT_ID}:${TOPIC_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"
```

### Step 5 — Verify Variables

```bash
echo "$AWS_REGION"
echo "$ACCOUNT_ID"
echo "$TOPIC_ARN"
echo "$QUEUE_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Private incident evidence
evidence/

# Generated account-specific configuration
sqs-queue-policy.json
queue-attributes.json

# Local resource variables
lab06-resources.env

# Environment files
.env
.env.*

# Credentials and logs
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

## 11. Verify Existing AWS Resources

### Step 1 — Check SNS Topic

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected for a fresh lab: topic-not-found response.

### Step 2 — Check SQS Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

Expected: queue-not-found response.

### Safety Finding

If either resource already exists, verify that it belongs to this disposable lab before proceeding.

Do not overwrite another workload's resources.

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
  "TopicArn": "arn:aws:sns:us-east-1:123456789012:sns-lab06-order-events"
}
```

The account number is illustrative.

### Step 3 — Verify ARN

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

### Step 4 — Save Topic Baseline

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-baseline.json
```

### Step 5 — Inspect

```bash
jq '{
  TopicArn: .Attributes.TopicArn,
  Owner: .Attributes.Owner,
  SubscriptionsConfirmed: .Attributes.SubscriptionsConfirmed
}' evidence/topic-baseline.json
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

### Expected Configuration

```text
Queue Type = Standard
VisibilityTimeout = 30 seconds
ReceiveMessageWaitTimeSeconds = 10 seconds
```

---

## 14. Configure Secure SNS-to-SQS Delivery

### Step 1 — Generate Queue Policy

```bash
jq -n \
  --arg queue "$QUEUE_ARN" \
  --arg topic "$TOPIC_ARN" \
  '{
    Version: "2012-10-17",
    Statement: [
      {
        Sid: "AllowSNSLab06Delivery",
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

### Step 6 — Inspect Active Policy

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

The SQS queue permits delivery from the intended SNS topic.

The queue policy will remain unchanged during this lab's fault injection.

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

### Step 2 — Extract Subscription ARN

```bash
export SUBSCRIPTION_ARN=$(jq -r \
  '.SubscriptionArn' \
  evidence/subscription-created.json)
```

### Step 3 — Verify Subscription List

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-baseline.json
```

### Step 4 — Validate Subscription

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

### Step 5 — Save Subscription Attributes

```bash
aws sns get-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscription-baseline.json
```

### Step 6 — Inspect Filtering Configuration

```bash
jq '{
  Protocol: .Attributes.Protocol,
  Endpoint: .Attributes.Endpoint,
  FilterPolicy: .Attributes.FilterPolicy,
  FilterPolicyScope: .Attributes.FilterPolicyScope
}' evidence/subscription-baseline.json
```

### Expected Baseline

The SNS-to-SQS subscription exists and is confirmed.

No explicit filter policy has been configured yet.

---

## 16. Establish the Healthy Baseline

### Step 1 — Create Order Message Attributes

```bash
cat > order-attributes.json <<'EOF'
{
  "event_type": {
    "DataType": "String",
    "StringValue": "ORDER_CREATED"
  }
}
EOF
```

### Step 2 — Validate JSON

```bash
jq . order-attributes.json
```

### Step 3 — Publish ORD-6001

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-6001","event_type":"ORDER_CREATED"}' \
  --message-attributes file://order-attributes.json \
  --region "$AWS_REGION" \
  > evidence/baseline-publish.json
```

### Step 4 — Verify Publication

```bash
jq -e '.MessageId != null' \
  evidence/baseline-publish.json
```

Expected:

```text
true
```

### Step 5 — Receive from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/baseline-receive.json
```

Repeat if the message is not immediately available.

### Step 6 — Inspect SNS Envelope

```bash
jq '.Messages[]?.Body | fromjson' \
  evidence/baseline-receive.json
```

### Step 7 — Verify ORD-6001

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | .Message | fromjson
    | select(.order_id == "ORD-6001")
  ]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

### Step 8 — Extract Matching Receipt Handle

```bash
export BASELINE_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .Message | fromjson | .order_id)
      == "ORD-6001"
    )
  | .ReceiptHandle
' evidence/baseline-receive.json)
```

### Step 9 — Delete Verified Message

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

| Component | Expected Result |
|---|---|
| SNS Topic | Healthy |
| SQS Queue | Healthy |
| SQS Policy | Correct |
| Subscription | Confirmed |
| Filter Policy | Not configured |
| ORD-6001 | Published |
| SQS Delivery | Successful |
| Message Receipt | Verified |

---

## 17. Fault Injection — Incorrect FilterPolicy

### Objective

Configure the subscription to accept payment events instead of order-created events.

### Step 1 — Create Faulty Filter

```bash
cat > faulty-filter-policy.json <<'EOF'
{
  "event_type": ["PAYMENT_COMPLETED"]
}
EOF
```

### Step 2 — Inspect Filter

```bash
jq . faulty-filter-policy.json
```

### Step 3 — Configure Filter Scope

```bash
aws sns set-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --attribute-name FilterPolicyScope \
  --attribute-value MessageAttributes \
  --region "$AWS_REGION"
```

### Step 4 — Apply Faulty Filter

```bash
aws sns set-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --attribute-name FilterPolicy \
  --attribute-value file://faulty-filter-policy.json \
  --region "$AWS_REGION"
```

### Step 5 — Save Fault Configuration

```bash
aws sns get-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscription-after-fault.json
```

### Step 6 — Inspect Applied Filter

```bash
jq '{
  FilterPolicy: .Attributes.FilterPolicy,
  FilterPolicyScope: .Attributes.FilterPolicyScope,
  PendingConfirmation: .Attributes.PendingConfirmation
}' evidence/subscription-after-fault.json
```

### Step 7 — Validate Incorrect Filter

```bash
jq -r '.Attributes.FilterPolicy' \
  evidence/subscription-after-fault.json |
jq -e '.event_type == ["PAYMENT_COMPLETED"]'
```

Expected:

```text
true
```

### Step 8 — Validate Scope

```bash
jq -e \
  '.Attributes.FilterPolicyScope == "MessageAttributes"' \
  evidence/subscription-after-fault.json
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
Subscription Filter
    |
    v
Expected: PAYMENT_COMPLETED
    |
    v
Actual: ORDER_CREATED
    |
    X
No Match
    |
    v
Notification Filtered Out
```

### Propagation Warning

SNS filter updates can take up to 15 minutes to fully propagate.

Wait until the policy has become effective before evaluating the fault results. A successful attribute readback is necessary configuration evidence but does not prove completed delivery-side propagation.

---

## 18. Control Test — Verify the Faulty Filter Works

### Objective

Demonstrate that the queue still receives messages matching the incorrectly configured filter.

This distinguishes a filtering problem from a broken subscription or SQS permission issue.

### Step 1 — Create Payment Attributes

```bash
cat > payment-attributes.json <<'EOF'
{
  "event_type": {
    "DataType": "String",
    "StringValue": "PAYMENT_COMPLETED"
  }
}
EOF
```

### Step 2 — Validate

```bash
jq . payment-attributes.json
```

### Step 3 — Publish PAY-6002

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "PaymentCompleted" \
  --message '{"event_id":"PAY-6002","event_type":"PAYMENT_COMPLETED"}' \
  --message-attributes file://payment-attributes.json \
  --region "$AWS_REGION" \
  > evidence/control-publish.json
```

### Step 4 — Verify Publication

```bash
jq -e '.MessageId != null' \
  evidence/control-publish.json
```

Expected:

```text
true
```

### Step 5 — Receive from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/control-receive.json
```

Repeat if necessary.

### Step 6 — Verify PAY-6002

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | .Message | fromjson
    | select(.event_id == "PAY-6002")
  ]
  | length > 0
' evidence/control-receive.json
```

Expected:

```text
true
```

### Step 7 — Extract Receipt Handle

```bash
export CONTROL_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .Message | fromjson | .event_id)
      == "PAY-6002"
    )
  | .ReceiptHandle
' evidence/control-receive.json)
```

### Step 8 — Delete Control Message

```bash
test -n "$CONTROL_RECEIPT" || {
  echo "Control event not received."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$CONTROL_RECEIPT" \
  --region "$AWS_REGION"
```

### Control Findings

| Check | Expected Result |
|---|---|
| SNS Publish | Successful |
| Filter | PAYMENT_COMPLETED |
| Published Event | PAYMENT_COMPLETED |
| Filter Match | Yes |
| SQS Receipt | Successful |

### Interpretation

The queue receives payment events because they match the current filter.

This demonstrates that the SNS subscription and SQS delivery permissions remain functional.

---

## 19. Reproduce Missing Order Notification

### Step 1 — Publish ORD-6003

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-6003","event_type":"ORDER_CREATED"}' \
  --message-attributes file://order-attributes.json \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json
```

### Step 2 — Verify Publish

```bash
jq -e '.MessageId != null' \
  evidence/fault-publish.json
```

Expected:

```text
true
```

### Step 3 — Poll SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/fault-receive.json
```

### Step 4 — Inspect Result

```bash
jq . evidence/fault-receive.json
```

A possible empty response:

```json
{}
```

### Step 5 — Verify ORD-6003 Is Absent

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson?
    | .Message | fromjson?
    | select(.order_id == "ORD-6003")
  ]
  | length == 0
' evidence/fault-receive.json
```

Expected after the faulty filter has fully propagated:

```text
true
```

### Important Evidence Limitation

A single empty SQS receive response does not prove a message was permanently lost.

The stronger evidence is the active subscription filter, the published attributes, the successfully received matching control event, and the absence of the intended order event after propagation.

### Fault Results

| Component | Expected Result |
|---|---|
| SNS Topic | Healthy |
| SNS Publish | Successful |
| Subscription | Confirmed |
| SQS Queue | Healthy |
| Queue Policy | Correct |
| FilterPolicy | PAYMENT_COMPLETED |
| Published Event | ORDER_CREATED |
| Matching Result | No match |
| Message Receipt | Not observed |
| Root Cause | Wrong filter value |

---

## 20. Investigate the Root Cause

### Step 1 — Verify Topic

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-during-fault.json
```

### Step 2 — Verify Subscription

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-during-fault.json
```

### Step 3 — Confirm Queue Endpoint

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

### Step 4 — Verify Queue Policy

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/queue-policy-during-fault.json
```

```bash
jq -r '.Attributes.Policy' \
  evidence/queue-policy-during-fault.json |
jq .
```

### Step 5 — Retrieve Active Filter

```bash
aws sns get-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION" \
  > evidence/filter-investigation.json
```

### Step 6 — Inspect FilterPolicy and Scope

```bash
jq '{
  FilterPolicy: .Attributes.FilterPolicy,
  FilterPolicyScope: .Attributes.FilterPolicyScope,
  PendingConfirmation: .Attributes.PendingConfirmation
}' evidence/filter-investigation.json
```

### Step 7 — Compare Publisher Attributes

```bash
echo "Published message attributes:"

jq . order-attributes.json

echo "Active subscription filter:"

jq -r '.Attributes.FilterPolicy' \
  evidence/filter-investigation.json |
jq .
```

### Step 8 — Detect the Mismatch

```bash
export PUBLISHED_EVENT=$(jq -r \
  '.event_type.StringValue' \
  order-attributes.json)

export ALLOWED_EVENT=$(jq -r \
  '.Attributes.FilterPolicy' \
  evidence/filter-investigation.json |
  jq -r '.event_type[0]')

echo "Published Event: $PUBLISHED_EVENT"

echo "Allowed Event: $ALLOWED_EVENT"

if [[ "$PUBLISHED_EVENT" != "$ALLOWED_EVENT" ]]; then
  echo "ROOT CAUSE FOUND"
  echo "FilterPolicy does not match published event_type."
fi
```

Expected:

```text
Published Event: ORDER_CREATED
Allowed Event: PAYMENT_COMPLETED

ROOT CAUSE FOUND
FilterPolicy does not match published event_type.
```

### Investigation Findings

| Investigation | Finding |
|---|---|
| Topic | Healthy |
| Publish | Successful |
| Subscription | Confirmed |
| SQS Queue | Healthy |
| SQS Policy | Correct |
| FilterPolicyScope | MessageAttributes |
| Published Attribute | ORDER_CREATED |
| Allowed Filter Value | PAYMENT_COMPLETED |
| Root Cause | Filter mismatch |

---

## 21. Root Cause Analysis — Five Whys

### Primary Root Cause

An incorrect subscription FilterPolicy caused SNS to exclude legitimate order-created events.

### Five Whys

**Why 1 — Why wasn't ORD-6003 delivered?**

SNS filtered out the order notification.

**Why 2 — Why did the message fail filtering?**

Its `event_type` did not match the subscription filter.

**Why 3 — Why didn't the values match?**

The subscription expected `PAYMENT_COMPLETED`, but the message contained `ORDER_CREATED`.

**Why 4 — Why did SNS Publish still succeed?**

Publication and subscription filter evaluation are separate operations.

**Why 5 — How can this be prevented?**

Use reviewed infrastructure as code, validate filter policies, test matching and nonmatching events, and monitor filtered-notification metrics.

### Root Cause Diagram

```text
Subscription FilterPolicy Modified
             |
             v
Expected Event = PAYMENT_COMPLETED
             |
             v
Order Event Published
event_type = ORDER_CREATED
             |
             v
Filter Condition Mismatch
             |
             v
Notification Filtered Out
             |
             v
Order Queue Receives No Event
```

### Root Cause Classification

| Category | Finding |
|---|---|
| Primary Service | Amazon SNS |
| Destination Service | Amazon SQS |
| Failure Type | Subscription filtering |
| Faulty Component | FilterPolicy |
| Incorrect Condition | event_type |
| SNS Authorization | Healthy |
| SQS Authorization | Healthy |
| Remediation | Correct FilterPolicy |

---

## 22. Remediation — Restore Correct FilterPolicy

### Step 1 — Generate Correct Filter

```bash
cat > correct-filter-policy.json <<'EOF'
{
  "event_type": ["ORDER_CREATED"]
}
EOF
```

### Step 2 — Validate

```bash
jq -e '.event_type == ["ORDER_CREATED"]' \
  correct-filter-policy.json
```

Expected:

```text
true
```

### Step 3 — Apply Correct Filter

```bash
aws sns set-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --attribute-name FilterPolicy \
  --attribute-value file://correct-filter-policy.json \
  --region "$AWS_REGION"
```

### Step 4 — Verify Scope

```bash
aws sns set-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --attribute-name FilterPolicyScope \
  --attribute-value MessageAttributes \
  --region "$AWS_REGION"
```

### Step 5 — Retrieve Corrected Configuration

```bash
aws sns get-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION" \
  > evidence/filter-after-remediation.json
```

### Step 6 — Verify FilterPolicy

```bash
jq -r '.Attributes.FilterPolicy' \
  evidence/filter-after-remediation.json |
jq -e '.event_type == ["ORDER_CREATED"]'
```

Expected:

```text
true
```

### Step 7 — Verify Scope

```bash
jq -e \
  '.Attributes.FilterPolicyScope == "MessageAttributes"' \
  evidence/filter-after-remediation.json
```

Expected:

```text
true
```

### Propagation Requirement

Allow the corrected policy to propagate before treating delivery tests as conclusive. AWS documents that changes can require up to 15 minutes.

### Remediation Finding

The subscription now accepts the intended `ORDER_CREATED` event type.

No IAM policy or SQS resource-policy changes were required.

---

## 23. Recovery Verification — Publish ORD-6004

### Step 1 — Publish Recovery Message

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-6004","event_type":"ORDER_CREATED"}' \
  --message-attributes file://order-attributes.json \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 2 — Verify Publication

```bash
jq -e '.MessageId != null' \
  evidence/recovery-publish.json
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
  > evidence/recovery-receive.json
```

Repeat the receive operation if necessary.

### Step 4 — Inspect Message

```bash
jq '.Messages[]?.Body | fromjson' \
  evidence/recovery-receive.json
```

### Step 5 — Verify ORD-6004

```bash
jq -e '
  [
    .Messages[]?
    | .Body | fromjson
    | .Message | fromjson
    | select(.order_id == "ORD-6004")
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
      == "ORD-6004"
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

### Before-and-After Comparison

| Check | Baseline | Fault | Recovery |
|---|---|---|---|
| SNS Topic | Healthy | Healthy | Healthy |
| Subscription | Confirmed | Confirmed | Confirmed |
| SQS Policy | Correct | Correct | Correct |
| FilterPolicy | None | PAYMENT_COMPLETED | ORDER_CREATED |
| Published Event | ORD-6001 | ORD-6003 | ORD-6004 |
| Filter Match | No filter | No | Yes |
| SQS Receipt | Successful | Not observed | Successful |

### Important Recovery Detail

Correcting the filter does not automatically replay ORD-6003.

For a Standard SNS topic, events filtered out by a subscription are not retained for later automatic delivery when the filter changes.

If a critical business event must be recovered, use a trusted event source and idempotent reprocessing.

---

## 24. CloudWatch Filtering Investigation

### Relevant SNS Metrics

| Metric | Purpose |
|---|---|
| NumberOfMessagesPublished | Messages published to the topic |
| NumberOfNotificationsDelivered | Notifications successfully delivered |
| NumberOfNotificationsFilteredOut | Notifications excluded by filtering |
| NumberOfNotificationsFilteredOut-MessageAttributes | Attribute-filter rejections |
| NumberOfNotificationsFilteredOut-NoMessageAttributes | Rejections due to missing attributes |
| NumberOfNotificationsFilteredOut-InvalidAttributes | Rejections due to invalid attributes |

### Step 1 — Configure Monitoring Window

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

### Step 3 — Retrieve Delivered Metrics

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

### Step 4 — Retrieve Filtered-Out Metrics

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/SNS \
  --metric-name NumberOfNotificationsFilteredOut \
  --dimensions Name=TopicName,Value="$TOPIC_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/notifications-filtered-out.json
```

### Step 5 — Retrieve Attribute-Filtering Metrics

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/SNS \
  --metric-name NumberOfNotificationsFilteredOut-MessageAttributes \
  --dimensions Name=TopicName,Value="$TOPIC_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/filtered-message-attributes.json
```

### Step 6 — Inspect Metrics

```bash
jq . evidence/messages-published.json

jq . evidence/notifications-delivered.json

jq . evidence/notifications-filtered-out.json

jq . evidence/filtered-message-attributes.json
```

### Production Interpretation

A filter mismatch can increase filtered-notification metrics while SNS publishing continues to succeed.

Filtered-out messages are not necessarily delivery failures.

CloudWatch metrics are aggregated and may arrive with a delay.

Use the subscription configuration and message-attribute evidence alongside the metrics when investigating.

---

## 25. Production Troubleshooting Decision Tree

```text
           SNS Notification Not Received
                        |
                        v
                  Check Publish
                        |
                        v
               Verify Subscription
                        |
                        v
                 Confirm SQS Policy
                        |
                        v
                Inspect FilterPolicy
                        |
                        v
              Inspect FilterPolicyScope
                        |
                        v
              Check Message Attributes
                        |
                  +-----+-----+
                  |           |
                  v           v
                Match      No Match
                  |           |
                  v           v
             Investigate   Correct Filter
              Delivery         |
                  |            v
                  |      Allow Propagation
                  |            |
                  +------+-----+
                         |
                         v
                   Publish New Test
                         |
                         v
                    Receive in SQS
                         |
                         v
                  Recovery Verified
```

### Common Filtering Problems

| Problem | Example |
|---|---|
| Wrong value | PAYMENT_COMPLETED instead of ORDER_CREATED |
| Wrong attribute key | eventType instead of event_type |
| Case mismatch | order_created instead of ORDER_CREATED |
| Missing attribute | Publisher omits event_type |
| Wrong scope | MessageBody instead of MessageAttributes |
| Multiple conditions | Publisher does not satisfy all required keys |
| Invalid attributes | Incorrect attribute value or type |
| Propagation delay | Filter recently updated |

### Production Recommendation

Always test both matching and nonmatching events when validating SNS subscription filters.

---

## 26. Cloud Security Engineering Considerations

### Least Privilege

Restrict who can modify subscription attributes.

### Filter Integrity

Protect routing policies from unauthorized or accidental changes.

### Message Routing Security

Filters may control which workloads receive different event types.

### Authorization Boundaries

SNS filter policies do not replace IAM policies or resource-based authorization.

### Sensitive Data

Do not depend on filter policies alone to protect confidential event contents.

### CloudTrail Auditing

Review relevant SNS subscription-management events when investigating unexpected filter modifications.

### Infrastructure as Code

Manage subscription filters through reviewed Terraform or CloudFormation configurations.

### Monitoring

Monitor unexpected changes in filtered-notification and delivered-notification metrics.

### Recovery Planning

Prepare recovery procedures for critical events excluded by incorrect filters.

### Security Principle

**Subscription filter policies control event routing, but IAM and resource-based policies must independently enforce access permissions.**

---

## 27. Production Prevention and Cost Management

### Prevention Strategies

**Infrastructure as Code:** Define subscription filters declaratively.

**Policy Validation:** Test JSON structure and expected values before deployment.

**Positive Tests:** Verify matching messages are delivered.

**Negative Tests:** Verify nonmatching messages are excluded.

**Propagation Awareness:** Allow filter changes to become effective before evaluating results.

**Change Reviews:** Review subscription filter modifications.

**Monitoring:** Track filtered and delivered notification metrics.

**Incident Recovery:** Use an authoritative event source when business-critical notifications must be recovered.

### AWS Resources and Costs

| Resource | Cost Consideration |
|---|---|
| SNS Standard Topic | Publish and delivery usage |
| SQS Standard Queue | API request usage |
| CloudWatch | Applicable monitoring charges |
| IAM | No separate standard IAM charge |

### Cost Controls

- Create one SNS topic.
- Create one SQS queue.
- Publish only the planned test events.
- Keep SQS polling bounded.
- Avoid unnecessary cloud resources.
- Delete temporary resources after verification.

Actual charges depend on AWS pricing and account usage.

---

## 28. Save Environment and Cleanup

### Step 1 — Save Resource Variables

```bash
cat > lab06-resources.env <<EOF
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

chmod 600 lab06-resources.env
```

### Step 2 — Restore Later

```bash
source lab06-resources.env
```

### Step 3 — Verify Topic Ownership

```bash
aws sns list-tags-for-resource \
  --resource-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 4 — Verify Queue Ownership

```bash
aws sqs list-queue-tags \
  --queue-url "$QUEUE_URL" \
  --region "$AWS_REGION"
```

Confirm both resources contain:

```text
Project = SNS-Troubleshooting-Lab06
```

### Step 5 — Verify Corrected Filter

```bash
aws sns get-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION" \
  > evidence/final-subscription-attributes.json
```

```bash
jq -r '.Attributes.FilterPolicy' \
  evidence/final-subscription-attributes.json |
jq -e '.event_type == ["ORDER_CREATED"]'
```

Expected:

```text
true
```

### Step 6 — Unsubscribe SQS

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
| Faulty FilterPolicy | Corrected before removal |
| SQS Resource Policy | Removed with queue |
| IAM Roles | None created |
| IAM Users | Unchanged |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-SNS-006 |
| AWS Services | SNS, SQS |
| Region | us-east-1 |
| SNS Topic | sns-lab06-order-events |
| SQS Queue | sns-lab06-order-queue |
| Fault Type | Message filter misconfiguration |
| Filter Scope | MessageAttributes |
| Correct Value | ORDER_CREATED |
| Faulty Value | PAYMENT_COMPLETED |
| Baseline Event | ORD-6001 |
| Control Event | PAY-6002 |
| Fault Event | ORD-6003 |
| Recovery Event | ORD-6004 |
| Root Cause | Incorrect FilterPolicy |
| Remediation | Correct filter |
| Verification | SQS message receipt |
| Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Created lab directory |
| SNS Setup | Created topic |
| SQS Setup | Created queue |
| Authorization | Applied secure queue policy |
| Integration | Created SNS subscription |
| Baseline | Delivered ORD-6001 |
| Fault Injection | Configured wrong filter |
| Control Test | Delivered PAY-6002 |
| Detection | ORD-6003 filtered out |
| Investigation | Compared FilterPolicy and attributes |
| Root Cause | Event type mismatch |
| Remediation | Restored ORDER_CREATED filter |
| Recovery | Delivered ORD-6004 |
| Monitoring | Investigated filtering metrics |
| Closure | Deleted temporary resources |

This timeline describes the simulated exercise rather than measured production timestamps.

### Interview Questions and Answers

**Q1. What is an SNS subscription filter policy?**

A JSON policy that controls which messages a subscription accepts.

**Q2. What is FilterPolicyScope?**

It determines whether SNS evaluates message attributes or JSON message body properties.

**Q3. What is the default filtering scope?**

MessageAttributes.

**Q4. Why might SNS Publish succeed but SQS receive no message?**

A subscription filter may exclude the message, or delivery may fail for another reason.

**Q5. Are SNS exact string filters case-sensitive?**

Yes, for ordinary exact string matching.

**Q6. Can one filter accept several values?**

Yes. A filter key can contain multiple accepted values.

**Q7. How are multiple filter keys evaluated?**

The message must satisfy the required conditions for each specified key.

**Q8. What happens to a message that does not match the filter?**

SNS excludes it from delivery to that subscription.

**Q9. Does a filtered-out notification mean SNS Publish failed?**

No.

**Q10. What is the difference between filtering and delivery failure?**

Filtering intentionally excludes a message according to subscription conditions. Delivery failure occurs when a message selected for delivery cannot reach its destination.

**Q11. How do you inspect an SNS FilterPolicy?**

Use `aws sns get-subscription-attributes`.

**Q12. How do you modify an SNS FilterPolicy?**

Use `aws sns set-subscription-attributes`.

**Q13. What is the propagation period for SNS filtering changes?**

AWS documents up to 15 minutes for changes to become fully effective.

**Q14. Which CloudWatch metric helps identify filter mismatches?**

NumberOfNotificationsFilteredOut and related filtering metrics.

**Q15. Can a message match a MessageBody filter if only its SNS attributes contain the required values?**

Not unless the message body also satisfies the configured body-based filter.

**Q16. Is an SNS filter policy a security authorization boundary?**

No. Use IAM and resource-based policies for authorization.

**Q17. Why do we use a control message in this lab?**

To demonstrate that the destination works for an event that matches the active filter.

**Q18. Does correcting a filter automatically replay previously filtered-out messages?**

No, not for the Standard SNS topic used in this lab.

**Q19. How would you prevent this incident?**

Use infrastructure as code, policy reviews, positive and negative delivery tests, and monitoring.

**Q20. How would you explain this lab in an interview?**

I created an Amazon SNS-to-SQS integration using AWS CLI and Bash.

I configured the destination SQS resource policy to allow notifications from the SNS topic and verified healthy delivery.

Next, I deliberately misconfigured the SNS subscription filter to accept PAYMENT_COMPLETED events instead of ORDER_CREATED events.

SNS publishing continued working, and the subscription remained confirmed.

I verified that a matching payment event reached the queue, while the intended order-created event was filtered out.

I investigated the subscription FilterPolicy, FilterPolicyScope, and published message attributes.

I identified the incorrect event type as the root cause.

I corrected the filter, accounted for policy propagation, and verified successful delivery of a new order event.

Finally, I reviewed CloudWatch metrics, security considerations, operational prevention, and resource cleanup.

This lab demonstrated SNS message filtering, event-routing troubleshooting, root cause analysis, and production-style remediation.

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
│   ├── README.md
│   ├── .gitignore
│   ├── order-attributes.json
│   ├── payment-attributes.json
│   ├── correct-filter-policy.json
│   ├── faulty-filter-policy.json
│   ├── sqs-queue-policy.json
│   ├── queue-attributes.json
│   ├── lab06-resources.env
│   │
│   └── evidence/
│       ├── topic-created.json
│       ├── topic-baseline.json
│       ├── queue-created.json
│       ├── queue-baseline.json
│       ├── queue-policy-applied.json
│       ├── subscription-created.json
│       ├── subscriptions-baseline.json
│       ├── subscription-baseline.json
│       ├── baseline-publish.json
│       ├── baseline-receive.json
│       ├── subscription-after-fault.json
│       ├── control-publish.json
│       ├── control-receive.json
│       ├── fault-publish.json
│       ├── fault-receive.json
│       ├── topic-during-fault.json
│       ├── subscriptions-during-fault.json
│       ├── queue-policy-during-fault.json
│       ├── filter-investigation.json
│       ├── filter-after-remediation.json
│       ├── recovery-publish.json
│       ├── recovery-receive.json
│       ├── messages-published.json
│       ├── notifications-delivered.json
│       ├── notifications-filtered-out.json
│       ├── filtered-message-attributes.json
│       └── final-subscription-attributes.json
│
├── 07-sns-to-lambda-invocation-failure/
└── 08-sns-delivery-status-investigation/
```

### Recommended Public GitHub Structure

```text
06-sns-message-filter-misconfiguration/
├── README.md
├── .gitignore
├── order-attributes.json
├── payment-attributes.json
├── correct-filter-policy.json
└── faulty-filter-policy.json
```

The generated queue policies and private evidence are excluded from Git by default.

The README contains all commands needed to regenerate them.

### Recommended `.gitignore`

```gitignore
# Private evidence
evidence/

# Generated AWS configurations
sqs-queue-policy.json
queue-attributes.json

# Local resource variables
lab06-resources.env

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
- SNS subscription filtering.
- SNS FilterPolicy.
- FilterPolicyScope.
- MessageAttributes.
- MessageBody filtering concepts.
- SNS Publish API.
- SNS SetSubscriptionAttributes.
- SNS GetSubscriptionAttributes.
- SNS-to-SQS integrations.
- SQS resource policies.
- Message attribute routing.
- Exact string matching.
- Filter propagation.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq.
- JSON configuration.
- Controlled fault injection.
- Positive and negative testing.
- CloudWatch filtering metrics.
- Root cause analysis.
- Production remediation.
- Cloud Security Engineering.
- AWS resource cleanup.

### Lessons Learned

This lab demonstrates how SNS subscription filters can silently exclude legitimate notifications without causing SNS publishing to fail.

We created an SNS-to-SQS integration and verified successful delivery of ORD-6001.

Next, we deliberately configured a filter that accepted PAYMENT_COMPLETED events instead of ORDER_CREATED events.

The subscription and SQS permissions remained healthy.

We verified the faulty filter by successfully delivering PAY-6002.

We then published ORD-6003 and observed that the intended order event was excluded.

We investigated the subscription filter, scope, and message attributes.

The root cause was an incorrect `event_type` filter value.

We restored the intended filter and verified successful delivery of ORD-6004.

Finally, we reviewed filtering metrics, security considerations, and resource cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-SNS-006 |
| Scenario | SNS Message Filter Misconfiguration |
| SNS Topic | sns-lab06-order-events |
| SQS Queue | sns-lab06-order-queue |
| AWS Region | us-east-1 |
| Baseline Order | ORD-6001 |
| Baseline Delivery | Successful |
| Fault Injection | Incorrect FilterPolicy |
| Incorrect Value | PAYMENT_COMPLETED |
| Control Event | PAY-6002 delivered |
| Fault Event | ORD-6003 filtered |
| Root Cause | Event type mismatch |
| Remediation | Restore ORDER_CREATED filter |
| Recovery Order | ORD-6004 |
| Recovery Delivery | Successful |
| Monitoring | Investigated |
| Security Review | Covered |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon SNS message filtering is an important component of event-driven architectures.

It enables applications to route different event types to the correct subscribers without unnecessary downstream processing.

However, incorrectly configured filters can silently exclude legitimate messages while the SNS publisher and destination infrastructure remain healthy.

Cloud Engineers and Cloud Security Engineers must understand FilterPolicy, FilterPolicyScope, message attributes, policy propagation, and filtering metrics.

This lab demonstrates how to reproduce a filtering failure, investigate the subscription configuration, identify the root cause, restore correct routing, and verify actual message delivery.

**Key Takeaway:** SNS Publish success and a confirmed subscription do not guarantee notification delivery when a subscription filter does not match the published message.

---

## Official AWS Documentation

- [Amazon SNS Developer Guide](https://docs.aws.amazon.com/sns/latest/dg/welcome.html)
- [SNS Message Filtering](https://docs.aws.amazon.com/sns/latest/dg/sns-message-filtering.html)
- [SNS Subscription Filter Policies](https://docs.aws.amazon.com/sns/latest/dg/sns-subscription-filter-policies.html)
- [SNS Filter Policy Scope](https://docs.aws.amazon.com/sns/latest/dg/sns-message-filtering-scope.html)
- [Apply SNS Filter Policies](https://docs.aws.amazon.com/sns/latest/dg/message-filtering-apply.html)
- [SNS Filter Policy Constraints](https://docs.aws.amazon.com/sns/latest/dg/subscription-filter-policy-constraints.html)
- [SNS Message Attributes](https://docs.aws.amazon.com/sns/latest/dg/sns-message-attributes.html)
- [Monitoring SNS with CloudWatch](https://docs.aws.amazon.com/sns/latest/dg/sns-monitoring-using-cloudwatch.html)
- [AWS CLI — SetSubscriptionAttributes](https://docs.aws.amazon.com/cli/latest/reference/sns/set-subscription-attributes.html)
- [AWS CLI — GetSubscriptionAttributes](https://docs.aws.amazon.com/cli/latest/reference/sns/get-subscription-attributes.html)
- [AWS CLI — Publish](https://docs.aws.amazon.com/cli/latest/reference/sns/publish.html)
- [Amazon SNS Pricing](https://aws.amazon.com/sns/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)