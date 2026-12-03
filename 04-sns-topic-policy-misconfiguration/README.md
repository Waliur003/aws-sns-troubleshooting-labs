# Lab 04 — Amazon SNS Topic Policy Misconfiguration

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how an incorrect Amazon Simple Notification Service (SNS) topic resource policy can prevent legitimate Amazon SQS subscriptions.

Amazon SNS supports resource-based policies that control which AWS principals can publish messages, subscribe endpoints, and manage topics.

These policies can use conditions such as `sns:Protocol` and `sns:Endpoint` to restrict subscription requests.

Although these controls are useful for cloud security, an incorrect condition or explicit deny can interrupt legitimate application integrations.

In this lab, we create a working SNS-to-SQS integration and verify successful notification delivery.

We then simulate a production security policy change that introduces an explicit deny targeting `sns:Subscribe` requests when the subscription protocol is `sqs`.

After removing the original subscription, we attempt to recreate it and reproduce an authorization failure.

We investigate the SNS topic policy, caller identity, condition keys, and SQS queue policy.

Once the root cause is identified, we restore the original SNS topic policy, recreate the SQS subscription, and verify end-to-end delivery using AWS CLI.

The lab concludes with security analysis, production prevention strategies, incident documentation, and resource cleanup.

**Primary learning outcome:** An incorrectly configured SNS resource policy can block legitimate subscriptions even when publishing works and the destination SQS queue is healthy.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-SNS-004 |
| Lab Name | SNS Topic Policy Misconfiguration |
| Difficulty | Intermediate–Advanced |
| Primary AWS Service | Amazon SNS |
| Integrated Service | Amazon SQS |
| Supporting Services | IAM, STS |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| SNS Topic | `sns-lab04-order-events` |
| SQS Queue | `sns-lab04-order-queue` |
| Subscription Protocol | `sqs` |
| Faulty Action | `sns:Subscribe` |
| Faulty Condition | `sns:Protocol = sqs` |
| Fault Statement | `Lab04DenySQSSubscriptions` |
| Healthy Message | ORD-4001 |
| Fault Message | ORD-4002 |
| Recovery Message | ORD-4003 |
| Root Cause | Explicit deny in SNS topic policy |
| Remediation | Restore original resource policy |
| Verification | Successful subscription and SQS receipt |
| Project Tag | SNS-Troubleshooting-Lab04 |
| Cleanup | Delete SNS topic, SQS queue and subscription |

### Incident Classification

**Category:** AWS Messaging Authorization Failure

**Affected Component:** SNS Topic Resource Policy

**Failed Operation:** `sns:Subscribe`

**Business Impact:** New application consumers cannot subscribe to the topic, preventing notification delivery to their SQS queues.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon SNS resource-based policies.
2. Identity-based IAM permissions.
3. SNS subscription authorization.
4. SNS Publish API.
5. SNS Subscribe API.
6. SNS-to-SQS integrations.
7. SNS topic policy conditions.
8. `sns:Protocol` condition key.
9. `sns:Endpoint` condition key.
10. Explicit deny evaluation.
11. IAM principal matching.
12. `aws:PrincipalAccount`.
13. SQS queue resource policies.
14. `sqs:SendMessage`.
15. `aws:SourceArn`.
16. Controlled fault injection.
17. AuthorizationError investigation.
18. Topic policy backups.
19. Configuration rollback.
20. End-to-end message verification.
21. AWS CLI troubleshooting.
22. Linux Bash.
23. JSON policy generation using jq.
24. Production root cause analysis.
25. Cloud Security Engineering.
26. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce application uses Amazon SNS to distribute order events to downstream services.

Different teams subscribe their SQS queues to receive relevant notifications.

Example subscribers include:

- Order-processing service.
- Inventory service.
- Shipping service.
- Customer notification service.
- Security monitoring service.

An operations team introduces a new SNS topic resource policy to restrict unwanted subscription protocols.

However, the policy accidentally blocks the `sqs` subscription protocol.

During a deployment, the order-processing subscription is removed and the application attempts to recreate it.

The Subscribe API fails with an authorization error.

### Example Error

```text
AuthorizationError:

User is not authorized to perform sns:Subscribe
on resource:

arn:aws:sns:us-east-1:ACCOUNT_ID:sns-lab04-order-events
```

### Observed Symptoms

- SNS topic exists.
- AWS caller is authenticated.
- SQS queue exists.
- SQS queue policy permits SNS delivery.
- SNS publishing continues to succeed.
- SNS Subscribe returns an authorization error.
- No active SQS subscription exists after removal.
- New order events are not delivered.

### Potential Business Impact

- Order-processing delays.
- Interrupted event-driven workflows.
- Missing inventory updates.
- Failed microservice integrations.
- Reduced system availability.
- Increased operational incidents.

### Incident Objective

Identify the incorrect policy statement, restore legitimate subscription permissions, and verify delivery without granting unnecessary access.

---

## 04. AWS Architecture

### Healthy Architecture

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
                  Topic Policy
                        |
                        v
                 Subscribe Allowed
                        |
                        v
                 SQS Subscription
                        |
                        v
                   SQS Queue
                        |
                        v
                 Message Received
```

### Faulty Architecture

```text
                 Application Team
                        |
                        v
                  sns:Subscribe
                        |
                        v
                  SNS Topic Policy
                        |
                        v
               Explicit Deny Applied
                        |
                sns:Protocol = sqs
                        |
                        X
                 Subscribe Denied
                        |
                        v
                AuthorizationError
```

### Recovered Architecture

```text
                Original Topic Policy
                        |
                        v
                    Restored
                        |
                        v
                 sns:Subscribe
                        |
                        v
                Subscription Created
                        |
                        v
                   SNS Publish
                        |
                        v
                     SQS Queue
                        |
                        v
                  ORD-4003 Received
```

### AWS Components

| Component | Purpose |
|---|---|
| SNS Topic | Receives application events |
| SNS Topic Policy | Controls SNS resource permissions |
| SNS Subscription | Connects topic to SQS |
| Amazon SQS | Receives notifications |
| SQS Queue Policy | Grants SNS permission to deliver |
| IAM | Evaluates identity permissions |
| STS | Identifies the requesting principal |
| AWS CLI | Creates and investigates resources |
| Bash | Runs commands and captures evidence |
| jq | Creates and validates JSON policies |

---

## 05. Understanding SNS Topic Policies

SNS topic policies are resource-based authorization policies.

They control access to an SNS topic.

### Important Fields

| Field | Description |
|---|---|
| Version | IAM policy language version |
| Statement | Collection of authorization rules |
| Sid | Statement identifier |
| Effect | Allow or Deny |
| Principal | Applicable identity or service |
| Action | SNS operation |
| Resource | SNS topic ARN |
| Condition | Additional matching requirements |

### Example Allow Statement

```json
{
  "Sid": "AllowSubscribe",
  "Effect": "Allow",
  "Principal": {
    "AWS": "arn:aws:iam::123456789012:root"
  },
  "Action": "sns:Subscribe",
  "Resource": "arn:aws:sns:us-east-1:123456789012:example-topic"
}
```

The ARNs are illustrative.

### Example Deny Statement

```json
{
  "Sid": "DenySubscription",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "sns:Subscribe",
  "Resource": "arn:aws:sns:us-east-1:123456789012:example-topic"
}
```

### Important Concept

An SNS topic policy can allow publishing while denying subscription creation.

Authorization is evaluated for the specific requested action.

---

## 06. Understanding `sns:Protocol`

The `sns:Protocol` condition key can be used to evaluate the protocol requested by SNS Subscribe.

Examples of SNS subscription protocols include:

```text
sqs
lambda
email
email-json
http
https
sms
application
firehose
```

Actual protocol availability and restrictions depend on the SNS API and subscription type.

### Example Condition

```json
{
  "StringEquals": {
    "sns:Protocol": "sqs"
  }
}
```

This condition matches an SNS subscription request using the SQS protocol.

### Faulty Policy Concept

```text
Subscribe Request
        |
        v
Protocol = sqs
        |
        v
Policy Condition Matches
        |
        v
Effect = Deny
        |
        v
AuthorizationError
```

### Security Consideration

A policy may intentionally restrict protocols to prevent subscriptions to unauthorized destinations.

However, accidentally denying a required protocol can break application integrations.

---

## 07. Understanding IAM Explicit Deny

AWS authorization evaluates applicable permission policies.

### Allow Example

```json
{
  "Effect": "Allow",
  "Action": "sns:Subscribe",
  "Resource": "arn:aws:sns:us-east-1:123456789012:example-topic"
}
```

### Deny Example

```json
{
  "Effect": "Deny",
  "Action": "sns:Subscribe",
  "Resource": "arn:aws:sns:us-east-1:123456789012:example-topic"
}
```

### Authorization Principle

```text
Allow + Applicable Explicit Deny = DENY
```

An applicable explicit deny takes precedence over an allow.

Therefore, adding another Allow statement is not an appropriate remediation for this lab.

The incorrect Deny must be removed or safely corrected.

---

## 08. Understanding SNS-to-SQS Permissions

SNS-to-SQS delivery involves separate authorization requirements.

### SNS Subscription Permission

The caller must be authorized to perform:

```text
sns:Subscribe
```

### SQS Delivery Permission

The SQS queue must permit the SNS service to perform:

```text
sqs:SendMessage
```

### Two Different Authorization Paths

```text
Path A — Subscription Management

IAM Principal
      |
      v
sns:Subscribe
      |
      v
SNS Topic Policy


Path B — Notification Delivery

SNS Service
      |
      v
sqs:SendMessage
      |
      v
SQS Queue Policy
```

### Lab Focus

The SQS queue policy remains healthy.

The fault occurs in the SNS topic policy during subscription creation.

---

## 09. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Bash.
- jq.
- Valid AWS credentials.

### Required IAM Actions

Relevant operations include:

```text
sts:GetCallerIdentity

sns:CreateTopic
sns:GetTopicAttributes
sns:SetTopicAttributes
sns:ListTagsForResource
sns:Subscribe
sns:Unsubscribe
sns:ListSubscriptionsByTopic
sns:Publish
sns:DeleteTopic

sqs:CreateQueue
sqs:GetQueueUrl
sqs:GetQueueAttributes
sqs:SetQueueAttributes
sqs:ReceiveMessage
sqs:DeleteMessage
sqs:ListQueueTags
sqs:DeleteQueue
```

These are relevant AWS actions, not a complete IAM policy.

### Safety Rules

- Work only with dedicated lab resources.
- Verify AWS account and Region.
- Never modify production SNS topic policies.
- Back up the original topic policy before fault injection.
- Do not modify unrelated IAM users or roles.
- Preserve the original SQS queue policy.
- Restore the SNS topic policy after troubleshooting.
- Verify project tags before deleting resources.

### Lab Tag

```text
Project = SNS-Troubleshooting-Lab04
```

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Directory

```bash
cd ~/aws-sns-troubleshooting-labs

mkdir -p 04-sns-topic-policy-misconfiguration

cd 04-sns-topic-policy-misconfiguration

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

### Step 4 — Configure Variables

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

export ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

export TOPIC_NAME="sns-lab04-order-events"
export QUEUE_NAME="sns-lab04-order-queue"

export PROJECT_TAG="SNS-Troubleshooting-Lab04"

export TOPIC_ARN="arn:aws:sns:${AWS_REGION}:${ACCOUNT_ID}:${TOPIC_NAME}"

export QUEUE_ARN="arn:aws:sqs:${AWS_REGION}:${ACCOUNT_ID}:${QUEUE_NAME}"
```

### Step 5 — Verify

```bash
echo "$AWS_REGION"
echo "$ACCOUNT_ID"
echo "$TOPIC_ARN"
echo "$QUEUE_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# Troubleshooting evidence
evidence/

# Generated AWS resource policies
faulty-topic-policy.json
sqs-queue-policy.json
queue-attributes.json

# Local resource variables
lab04-resources.env

# Environment and credentials
.env
.env.*
*.pem
*.key

# Logs
*.log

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

Expected for a clean lab: topic-not-found response.

### Check SQS Queue

```bash
aws sqs get-queue-url \
  --queue-name "$QUEUE_NAME" \
  --region "$AWS_REGION"
```

Expected: queue-not-found response.

If either resource exists, verify ownership before proceeding.

---

## 12. Create SNS Topic and Back Up Its Policy

### Step 1 — Create Topic

```bash
aws sns create-topic \
  --name "$TOPIC_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/topic-created.json
```

### Step 2 — Verify Topic

```bash
jq . evidence/topic-created.json
```

### Step 3 — Save Topic Attributes

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-baseline.json
```

### Step 4 — Back Up Original Policy

```bash
jq -r '.Attributes.Policy' \
  evidence/topic-baseline.json \
  > evidence/original-topic-policy.json
```

### Step 5 — Validate Backup

```bash
jq -e '.Statement | type == "array"' \
  evidence/original-topic-policy.json
```

Expected:

```text
true
```

**Do not proceed with fault injection unless the policy backup is valid.**

---

## 13. Create SQS Subscriber Queue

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

### Expected Configuration

```text
Queue Type = Standard

VisibilityTimeout = 30 seconds

ReceiveMessageWaitTimeSeconds = 10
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
        Sid: "AllowSNSLab04Delivery",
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

### Step 2 — Prepare Attributes

```bash
jq -n \
  --arg policy "$(jq -c . sqs-queue-policy.json)" \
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

### Step 4 — Save Policy Evidence

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/sqs-policy-baseline.json
```

### Step 5 — Inspect

```bash
jq -r '.Attributes.Policy' \
  evidence/sqs-policy-baseline.json | jq .
```

### Expected Security Configuration

| Field | Value |
|---|---|
| Principal | `sns.amazonaws.com` |
| Action | `sqs:SendMessage` |
| Resource | Lab 04 queue |
| Condition | `aws:SourceArn` matches Lab 04 topic |

This queue policy will remain unchanged during fault injection.

---

## 15. Create Healthy SNS Subscription

### Step 1 — Subscribe SQS Queue

```bash
aws sns subscribe \
  --topic-arn "$TOPIC_ARN" \
  --protocol sqs \
  --notification-endpoint "$QUEUE_ARN" \
  --return-subscription-arn \
  --region "$AWS_REGION" \
  > evidence/baseline-subscribe.json
```

### Step 2 — Extract Subscription ARN

```bash
export SUBSCRIPTION_ARN=$(jq -r \
  '.SubscriptionArn' \
  evidence/baseline-subscribe.json)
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

A same-account SNS-to-SQS subscription should normally confirm automatically when the required permissions are available.

---

## 16. Establish Healthy Delivery Baseline

### Step 1 — Publish ORD-4001

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-4001","status":"CREATED"}' \
  --region "$AWS_REGION" \
  > evidence/baseline-publish.json
```

### Step 2 — Verify Publication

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

Repeat the receive operation if the message is not immediately visible.

### Step 4 — Inspect SNS Envelope

```bash
jq '.Messages[]?.Body | fromjson' \
  evidence/baseline-receive.json
```

### Step 5 — Verify Order ID

```bash
jq -e '
  [.Messages[]?
   | .Body | fromjson
   | .Message | fromjson
   | select(.order_id == "ORD-4001")]
  | length > 0
' evidence/baseline-receive.json
```

Expected:

```text
true
```

### Step 6 — Extract Receipt Handle

```bash
export BASELINE_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .Message | fromjson | .order_id)
      == "ORD-4001"
    )
  | .ReceiptHandle
' evidence/baseline-receive.json)
```

### Step 7 — Delete Verified Message

```bash
test -n "$BASELINE_RECEIPT" || {
  echo "Baseline order not received."
  exit 1
}

aws sqs delete-message \
  --queue-url "$QUEUE_URL" \
  --receipt-handle "$BASELINE_RECEIPT" \
  --region "$AWS_REGION"
```

### Healthy Baseline Findings

| Component | Expected Result |
|---|---|
| SNS Topic | Healthy |
| SNS Topic Policy | Original |
| SQS Queue | Healthy |
| SQS Queue Policy | Correct |
| Subscribe API | Successful |
| Publish API | Successful |
| ORD-4001 | Received |

---

## 17. Fault Injection — Incorrect Topic Policy

### Objective

Introduce an explicit deny that blocks SQS protocol subscriptions from principals in the lab account.

### Step 1 — Generate Faulty Policy

```bash
jq \
  --arg topic "$TOPIC_ARN" \
  --arg account "$ACCOUNT_ID" \
  '.Statement += [
    {
      "Sid": "Lab04DenySQSSubscriptions",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "sns:Subscribe",
      "Resource": $topic,
      "Condition": {
        "StringEquals": {
          "sns:Protocol": "sqs",
          "aws:PrincipalAccount": $account
        }
      }
    }
  ]' \
  evidence/original-topic-policy.json \
  > faulty-topic-policy.json
```

### Step 2 — Inspect Faulty Statement

```bash
jq '.Statement[]
  | select(.Sid == "Lab04DenySQSSubscriptions")' \
  faulty-topic-policy.json
```

### Expected Deny

```json
{
  "Sid": "Lab04DenySQSSubscriptions",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "sns:Subscribe",
  "Resource": "arn:aws:sns:us-east-1:123456789012:sns-lab04-order-events",
  "Condition": {
    "StringEquals": {
      "sns:Protocol": "sqs",
      "aws:PrincipalAccount": "123456789012"
    }
  }
}
```

The account number is illustrative.

### Step 3 — Validate Policy

```bash
jq -e \
  --arg topic "$TOPIC_ARN" \
  --arg account "$ACCOUNT_ID" '
  [.Statement[]
   | select(
       .Sid == "Lab04DenySQSSubscriptions"
       and .Effect == "Deny"
       and .Action == "sns:Subscribe"
       and .Resource == $topic
       and .Condition.StringEquals["sns:Protocol"] == "sqs"
       and .Condition.StringEquals["aws:PrincipalAccount"] == $account
     )]
  | length == 1
' faulty-topic-policy.json
```

Expected:

```text
true
```

### Step 4 — Apply Faulty Topic Policy

```bash
aws sns set-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --attribute-name Policy \
  --attribute-value file://faulty-topic-policy.json \
  --region "$AWS_REGION"
```

### Step 5 — Save Fault Configuration

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-after-fault.json
```

### Step 6 — Verify Deny Is Active

```bash
jq -r '.Attributes.Policy' \
  evidence/topic-after-fault.json |
jq '.Statement[]
    | select(.Sid == "Lab04DenySQSSubscriptions")'
```

### Important Detail

This policy denies new matching subscription requests.

It does not automatically remove an existing subscription.

The next step deliberately removes the baseline subscription so we can reproduce the authorization failure during recreation.

---

## 18. Remove the Existing Subscription

### Step 1 — Save Original Subscription ARN

```bash
printf '%s\n' "$SUBSCRIPTION_ARN" \
  > evidence/original-subscription-arn.txt
```

### Step 2 — Unsubscribe SQS

```bash
aws sns unsubscribe \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION"
```

### Step 3 — Save Subscription State

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-after-removal.json
```

### Step 4 — Verify Removal

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [.Subscriptions[]
   | select(.Protocol == "sqs" and .Endpoint == $queue)]
  | length == 0
' evidence/subscriptions-after-removal.json
```

Expected:

```text
true
```

### Incident State

```text
Original Subscription Removed
               |
               v
Application Tries to Recreate It
               |
               v
SNS Topic Policy Denies SQS Protocol
               |
               v
AuthorizationError
```

---

## 19. Reproduce AuthorizationError

### Step 1 — Attempt to Recreate Subscription

```bash
aws sns subscribe \
  --topic-arn "$TOPIC_ARN" \
  --protocol sqs \
  --notification-endpoint "$QUEUE_ARN" \
  --return-subscription-arn \
  --region "$AWS_REGION" \
  > evidence/fault-subscribe.json \
  2> evidence/fault-subscribe-error.log

STATUS=$?

echo "Subscribe exit status: $STATUS"
```

### Step 2 — Inspect Error

```bash
cat evidence/fault-subscribe-error.log
```

Expected error classification:

```text
AuthorizationError
```

### Step 3 — Verify Nonzero Exit Status

```bash
test "$STATUS" -ne 0 && \
  echo "SNS Subscribe authorization failure reproduced."
```

### Step 4 — Search Authorization Details

```bash
grep -Ei \
  'AuthorizationError|AccessDenied|not authorized|explicit deny' \
  evidence/fault-subscribe-error.log
```

### Step 5 — Verify Subscription Was Not Created

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-during-fault.json
```

```bash
jq -e \
  --arg queue "$QUEUE_ARN" '
  [.Subscriptions[]
   | select(.Endpoint == $queue)]
  | length == 0
' evidence/subscriptions-during-fault.json
```

Expected:

```text
true
```

### Fault Findings

| Component | Expected Result |
|---|---|
| AWS Credentials | Valid |
| SNS Topic | Exists |
| SQS Queue | Exists |
| SQS Queue Policy | Correct |
| sns:Publish | Still permitted |
| sns:Subscribe | Explicitly denied |
| Subscription | Missing |
| Root Cause | Topic policy misconfiguration |

---

## 20. Verify Publishing Still Works

### Step 1 — Publish ORD-4002

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-4002","status":"CREATED"}' \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json
```

### Step 2 — Verify MessageId

```bash
jq -e '.MessageId != null' \
  evidence/fault-publish.json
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
  > evidence/fault-receive.json
```

### Step 4 — Check for ORD-4002

```bash
jq -e '
  [.Messages[]?
   | .Body | fromjson?
   | .Message | fromjson?
   | select(.order_id == "ORD-4002")]
  | length == 0
' evidence/fault-receive.json
```

Expected:

```text
true
```

A single empty SQS receive is supporting evidence, not conclusive proof of message loss.

The decisive finding is that the denied Subscribe request left the queue without an active subscription.

### Important Conclusion

SNS publishing and subscription authorization are separate.

The topic can accept messages while preventing the expected SQS endpoint from subscribing.

---

## 21. Investigate the Faulty SNS Policy

### Step 1 — Verify Caller Identity

```bash
aws sts get-caller-identity \
  > evidence/caller-during-fault.json
```

```bash
jq '{Account,Arn}' \
  evidence/caller-during-fault.json
```

### Step 2 — Retrieve Topic Configuration

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-investigation.json
```

### Step 3 — Extract Active Policy

```bash
jq -r '.Attributes.Policy' \
  evidence/topic-investigation.json \
  > evidence/active-topic-policy.json
```

### Step 4 — Find Explicit Denies

```bash
jq '.Statement[]
  | select(.Effect == "Deny")' \
  evidence/active-topic-policy.json
```

### Step 5 — Inspect the Faulty Statement

```bash
jq '.Statement[]
  | select(.Sid == "Lab04DenySQSSubscriptions")
  | {
      Sid,
      Effect,
      Principal,
      Action,
      Resource,
      Condition
    }' evidence/active-topic-policy.json
```

### Step 6 — Verify the Protocol Condition

```bash
jq -r '.Statement[]
  | select(.Sid == "Lab04DenySQSSubscriptions")
  | .Condition.StringEquals["sns:Protocol"]' \
  evidence/active-topic-policy.json
```

Expected:

```text
sqs
```

### Step 7 — Verify SQS Permissions Remain Correct

```bash
aws sqs get-queue-attributes \
  --queue-url "$QUEUE_URL" \
  --attribute-names Policy \
  --region "$AWS_REGION" \
  > evidence/sqs-policy-during-fault.json
```

```bash
jq -r '.Attributes.Policy' \
  evidence/sqs-policy-during-fault.json |
jq .
```

### Investigation Findings

| Investigation | Finding |
|---|---|
| AWS Identity | Authenticated |
| Topic ARN | Correct |
| SQS Queue ARN | Correct |
| Topic Policy | Contains explicit deny |
| Denied Action | sns:Subscribe |
| Matching Protocol | sqs |
| SQS Queue Policy | Unchanged |
| Root Cause | Incorrect SNS policy condition |

---

## 22. Root Cause Analysis — Five Whys

### Primary Root Cause

An SNS topic resource policy explicitly denied SQS subscription requests from the lab AWS account.

### Five Whys

**Why 1 — Why did Subscribe fail?**

AWS denied the sns:Subscribe operation.

**Why 2 — Why did AWS deny the request?**

The topic policy included an applicable explicit deny.

**Why 3 — Why did that statement match?**

The request used the SQS protocol, which matched `sns:Protocol = sqs`.

**Why 4 — Why didn't existing permissions allow the action?**

An applicable explicit deny takes precedence over allows.

**Why 5 — How can the incident be prevented?**

Review resource policy changes, test authorized subscription protocols, use infrastructure as code, and validate integrations after deployment.

### Root Cause Diagram

```text
SNS Topic Policy Updated
           |
           v
Explicit Deny Added
           |
           v
sns:Protocol = sqs
           |
           v
sns:Subscribe Denied
           |
           v
SQS Subscription Missing
           |
           v
Order Events Not Delivered
```

### Root Cause Classification

| Category | Finding |
|---|---|
| AWS Service | Amazon SNS |
| Failure Type | Authorization |
| Failed Operation | sns:Subscribe |
| Faulty Component | SNS topic policy |
| Faulty Condition | sns:Protocol |
| Authentication | Successful |
| SNS Publishing | Operational |
| SQS Queue Policy | Correct |
| Remediation | Restore original topic policy |

---

## 23. Remediation — Restore Original Topic Policy

### Step 1 — Validate Original Backup

```bash
jq -e '.Statement | type == "array"' \
  evidence/original-topic-policy.json
```

Expected:

```text
true
```

### Step 2 — Restore Policy

```bash
aws sns set-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --attribute-name Policy \
  --attribute-value file://evidence/original-topic-policy.json \
  --region "$AWS_REGION"
```

### Step 3 — Save Restored Attributes

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-after-remediation.json
```

### Step 4 — Verify Faulty Deny Removed

```bash
jq -r '.Attributes.Policy' \
  evidence/topic-after-remediation.json |
jq -e '
  [.Statement[]
   | select(.Sid == "Lab04DenySQSSubscriptions")]
  | length == 0
'
```

Expected:

```text
true
```

### Step 5 — Compare Original and Restored Policies

```bash
jq -r '.Attributes.Policy' \
  evidence/topic-after-remediation.json \
  > evidence/restored-topic-policy.json

diff \
  <(jq -S . evidence/original-topic-policy.json) \
  <(jq -S . evidence/restored-topic-policy.json)
```

Expected: no differences.

### Remediation Finding

The incorrect explicit deny has been removed by restoring the original topic policy.

No broad IAM permissions were added.

---

## 24. Recreate Subscription and Verify Recovery

### Step 1 — Subscribe SQS Again

```bash
aws sns subscribe \
  --topic-arn "$TOPIC_ARN" \
  --protocol sqs \
  --notification-endpoint "$QUEUE_ARN" \
  --return-subscription-arn \
  --region "$AWS_REGION" \
  > evidence/recovery-subscribe.json
```

### Step 2 — Capture New Subscription ARN

```bash
export SUBSCRIPTION_ARN=$(jq -r \
  '.SubscriptionArn' \
  evidence/recovery-subscribe.json)
```

### Step 3 — Verify Subscription

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-recovered.json
```

### Step 4 — Validate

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
' evidence/subscriptions-recovered.json
```

Expected:

```text
true
```

### Step 5 — Publish ORD-4003

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "OrderCreated" \
  --message '{"order_id":"ORD-4003","status":"CREATED"}' \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 6 — Verify Publish

```bash
jq -e '.MessageId != null' \
  evidence/recovery-publish.json
```

Expected:

```text
true
```

### Step 7 — Receive from SQS

```bash
aws sqs receive-message \
  --queue-url "$QUEUE_URL" \
  --max-number-of-messages 10 \
  --wait-time-seconds 10 \
  --region "$AWS_REGION" \
  > evidence/recovery-receive.json
```

Repeat the receive operation if the message is not immediately visible.

### Step 8 — Verify ORD-4003

```bash
jq -e '
  [.Messages[]?
   | .Body | fromjson
   | .Message | fromjson
   | select(.order_id == "ORD-4003")]
  | length > 0
' evidence/recovery-receive.json
```

Expected:

```text
true
```

### Step 9 — Extract Matching Receipt Handle

```bash
export RECOVERY_RECEIPT=$(jq -r '
  .Messages[]?
  | select(
      (.Body | fromjson | .Message | fromjson | .order_id)
      == "ORD-4003"
    )
  | .ReceiptHandle
' evidence/recovery-receive.json)
```

### Step 10 — Delete Verified Message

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

### Recovery Results

| Check | Healthy | Fault | Recovery |
|---|---|---|---|
| SNS Topic | Healthy | Healthy | Healthy |
| SQS Queue | Healthy | Healthy | Healthy |
| Topic Policy | Original | Explicit Deny | Restored |
| Subscribe API | Successful | Denied | Successful |
| Publish API | Successful | Successful | Successful |
| SQS Subscription | Active | Missing | Active |
| Test Message | ORD-4001 | ORD-4002 | ORD-4003 |
| Delivery | Verified | Not routed | Verified |

**Important:** Recreating the subscription does not automatically replay ORD-4002.

A production recovery process must use an authoritative event source if missed events must be republished.

---

## 25. Production Troubleshooting Decision Tree

```text
SNS Subscription Authorization Failure
                  |
                  v
          Verify AWS Identity
                  |
                  v
           Verify Topic ARN
                  |
                  v
          Inspect Failed Action
                  |
                  v
          Check SNS Topic Policy
                  |
                  v
          Applicable Explicit Deny?
               /           \
             Yes            No
              |              |
              v              v
        Inspect Action    Inspect IAM
        and Conditions    and Other Controls
              |              |
              v              v
        Check Protocol    Check Permissions
              |              |
              +------+-------+
                     |
                     v
               Correct Policy
                     |
                     v
               Retry Subscribe
                     |
                     v
                Publish Test
                     |
                     v
              Verify SQS Receipt
```

### Common SNS Policy Issues

| Problem | Possible Cause |
|---|---|
| Subscribe AccessDenied | Missing allow or explicit deny |
| Publish AccessDenied | Identity or topic policy |
| Only SQS subscriptions fail | Protocol restriction |
| Only one endpoint fails | Endpoint condition |
| Cross-account subscription fails | Resource policy or identity permissions |
| SNS publishes but queue empty | Missing subscription or destination failure |
| Encrypted queue cannot receive | KMS permissions or configuration |

### Production Recommendation

Do not automatically grant administrator permissions when an SNS authorization error occurs.

Inspect the exact action, principal, resource, and condition keys.

---

## 26. Cloud Security Engineering Considerations

### Least Privilege

Permit only authorized principals to create subscriptions.

### Protocol Restrictions

Use `sns:Protocol` to restrict subscription protocols when the security requirements justify it.

### Endpoint Restrictions

Use `sns:Endpoint` conditions when appropriate to limit subscription destinations.

### Explicit Deny

An explicit deny can be an important security boundary.

Never remove one from production without identifying its purpose.

### Resource-Based Policy Reviews

Review topic policy changes before deployment.

### Infrastructure as Code

Manage policies through Terraform or CloudFormation to support reviews and repeatable deployment.

### CloudTrail

Investigate topic policy modifications using relevant CloudTrail management events.

### SQS Security

Restrict the destination queue to the intended SNS source using `aws:SourceArn`.

### Encryption

For customer-managed KMS keys, verify applicable key-policy permissions for SNS-to-SQS delivery.

### Event Reliability

Ensure critical business events can be recovered if a subscription is temporarily unavailable.

### Security Principle

**Secure SNS policies must restrict unauthorized access without preventing legitimate event-driven applications from functioning.**

---

## 27. Cost Management

### AWS Resources

| Resource | Cost Consideration |
|---|---|
| SNS Standard Topic | Publication and delivery usage |
| SQS Standard Queue | SQS request usage |
| IAM | No separate standard IAM charge |
| STS | No separate standard charge for this workflow |

### Cost Controls

- Create one SNS topic.
- Create one SQS queue.
- Publish three test orders.
- Use bounded SQS polling.
- Avoid email and SMS subscriptions.
- Delete all temporary resources after completion.

Actual charges depend on current AWS pricing and account usage.

---

## 28. Save Environment and Cleanup

### Step 1 — Save Variables

```bash
cat > lab04-resources.env <<EOF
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

chmod 600 lab04-resources.env
```

### Step 2 — Restore Later

```bash
source lab04-resources.env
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

Confirm:

```text
Project = SNS-Troubleshooting-Lab04
```

### Step 5 — Verify Faulty Deny Removed

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --query Attributes.Policy \
  --output text \
  --region "$AWS_REGION" |
jq -e '
  [.Statement[]
   | select(.Sid == "Lab04DenySQSSubscriptions")]
  | length == 0
'
```

Expected:

```text
true
```

### Step 6 — Verify Restored Subscription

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

### Step 10 — Verify Deletion

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected: topic-not-found response.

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
| SQS Queue | Deleted |
| SNS Subscription | Removed |
| Faulty Policy | Restored before deletion |
| Queue Policy | Removed with queue |
| IAM Users | Unchanged |
| IAM Roles | Unchanged |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-SNS-004 |
| AWS Services | SNS, SQS |
| Region | us-east-1 |
| SNS Topic | sns-lab04-order-events |
| SQS Queue | sns-lab04-order-queue |
| Fault Type | Topic policy misconfiguration |
| Failed Action | sns:Subscribe |
| Condition | sns:Protocol = sqs |
| Healthy Message | ORD-4001 |
| Fault Message | ORD-4002 |
| Recovery Message | ORD-4003 |
| Root Cause | Explicit deny |
| Remediation | Restore original topic policy |
| Verification | SQS receipt |
| Incident Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured WSL2 and AWS CLI |
| SNS Setup | Created topic |
| SQS Setup | Created queue |
| Permissions | Applied SQS resource policy |
| Baseline | Created subscription |
| Healthy Test | Delivered ORD-4001 |
| Fault Injection | Added SNS protocol deny |
| Deployment Simulation | Removed original subscription |
| Detection | Subscribe returned AuthorizationError |
| Investigation | Inspected topic policy conditions |
| Root Cause | Explicit deny for sqs |
| Remediation | Restored original topic policy |
| Recovery | Recreated subscription |
| Verification | Delivered ORD-4003 |
| Cleanup | Deleted temporary resources |

This is the simulated exercise sequence, not a record of measured production timestamps.

### Interview Questions and Answers

**Q1. What is an SNS topic resource policy?**

A resource-based policy that controls access to an SNS topic.

**Q2. What permission is required to subscribe to SNS?**

`sns:Subscribe`.

**Q3. What is `sns:Protocol`?**

A condition key used to evaluate the protocol requested by an SNS subscription.

**Q4. What is `sns:Endpoint`?**

A condition key that can be used to restrict subscription endpoints.

**Q5. What is an explicit deny?**

A policy statement that denies an operation when its conditions apply.

**Q6. Can an Allow override an explicit Deny?**

No.

**Q7. Why did the SQS subscription fail in this lab?**

The SNS topic policy explicitly denied Subscribe requests using the SQS protocol.

**Q8. Why did SNS publishing continue working?**

The injected policy targeted Subscribe, not Publish.

**Q9. Does changing a topic policy automatically remove existing subscriptions?**

Not simply because a new Subscribe permission is denied. Existing subscriptions are managed separately.

**Q10. Why did we unsubscribe the queue before the fault test?**

To reproduce a new Subscribe request that the faulty policy would reject.

**Q11. Why does SQS need a queue policy for SNS delivery?**

The queue must authorize the SNS service to send messages.

**Q12. What does `aws:SourceArn` do?**

It limits SQS delivery permissions to a specified SNS topic.

**Q13. How do you inspect an SNS topic policy?**

Use GetTopicAttributes and inspect the Policy attribute.

**Q14. How do you modify an SNS topic policy?**

Use SetTopicAttributes with the Policy attribute.

**Q15. Why back up the original topic policy?**

To support accurate rollback.

**Q16. Why shouldn't you grant `sns:*` to fix the problem?**

It adds unnecessary permissions and does not override an applicable explicit deny.

**Q17. How can CloudTrail help?**

It can provide evidence of relevant topic-policy changes.

**Q18. How do you verify recovery?**

Confirm the SQS subscription and receive a new test message.

**Q19. Why use infrastructure as code?**

To support controlled, repeatable, reviewable configuration changes.

**Q20. How would you describe this lab in an interview?**

I created a working Amazon SNS-to-SQS integration using AWS CLI and Bash.

I configured a secure SQS resource policy allowing notifications from the designated SNS topic and verified delivery of a baseline order event.

Next, I simulated a security policy mistake by adding an explicit deny to the SNS topic policy for Subscribe requests using the SQS protocol.

After removing the existing subscription, I attempted to recreate it and reproduced an authorization error.

I investigated the caller identity, topic policy, condition keys, and SQS permissions.

I identified the incorrect SNS topic policy as the root cause.

I restored the original policy, recreated the SQS subscription, and verified successful delivery of a new order event.

Finally, I reviewed security controls, rollback, incident prevention, and resource cleanup.

This demonstrated SNS resource-policy troubleshooting, IAM evaluation, secure messaging integration, and production-style remediation.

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
│   ├── README.md
│   ├── .gitignore
│   ├── faulty-topic-policy.json
│   ├── sqs-queue-policy.json
│   ├── queue-attributes.json
│   ├── lab04-resources.env
│   │
│   └── evidence/
│       ├── topic-created.json
│       ├── topic-baseline.json
│       ├── original-topic-policy.json
│       ├── queue-created.json
│       ├── sqs-policy-baseline.json
│       ├── baseline-subscribe.json
│       ├── subscriptions-baseline.json
│       ├── baseline-publish.json
│       ├── baseline-receive.json
│       ├── topic-after-fault.json
│       ├── original-subscription-arn.txt
│       ├── subscriptions-after-removal.json
│       ├── fault-subscribe.json
│       ├── fault-subscribe-error.log
│       ├── subscriptions-during-fault.json
│       ├── fault-publish.json
│       ├── fault-receive.json
│       ├── caller-during-fault.json
│       ├── topic-investigation.json
│       ├── active-topic-policy.json
│       ├── sqs-policy-during-fault.json
│       ├── topic-after-remediation.json
│       ├── restored-topic-policy.json
│       ├── recovery-subscribe.json
│       ├── subscriptions-recovered.json
│       ├── recovery-publish.json
│       └── recovery-receive.json
│
├── 05-sns-to-sqs-delivery-failure/
├── 06-sns-message-filter-misconfiguration/
├── 07-sns-to-lambda-invocation-failure/
└── 08-sns-delivery-status-investigation/
```

### Recommended Public GitHub Structure

```text
04-sns-topic-policy-misconfiguration/
├── README.md
└── .gitignore
```

The generated policies and evidence contain account-specific resource identifiers and remain excluded from Git by default.

The README documents how to reproduce them.

### Recommended `.gitignore`

```gitignore
evidence/

faulty-topic-policy.json
sqs-queue-policy.json
queue-attributes.json

lab04-resources.env

.env
.env.*

*.log
*.pem
*.key

__pycache__/
*.pyc
.venv/
```

### Skills Demonstrated

- Amazon SNS.
- Amazon SQS.
- SNS topic policies.
- SNS subscription permissions.
- IAM identity-based policies.
- Resource-based policies.
- Explicit deny evaluation.
- `sns:Protocol`.
- `sns:Endpoint`.
- `aws:PrincipalAccount`.
- `aws:SourceArn`.
- SQS queue policies.
- `sqs:SendMessage`.
- SNS Publish.
- SNS Subscribe.
- SNS Unsubscribe.
- AWS STS.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq.
- JSON policy generation.
- Fault injection.
- Authorization troubleshooting.
- Root cause analysis.
- Policy rollback.
- End-to-end delivery verification.
- Cloud Security Engineering.
- Resource cleanup.

### Lessons Learned

This lab demonstrates that incorrectly configured SNS topic policies can interrupt legitimate application subscriptions.

We created a working SNS-to-SQS architecture and verified successful notification delivery.

We then introduced a restrictive topic policy that denied Subscribe requests using the SQS protocol.

After removing the original subscription, the application was unable to recreate it.

AWS returned an authorization error, even though the topic, queue, and delivery permissions remained healthy.

We investigated the SNS topic policy and found the explicit deny.

We restored the original policy and recreated the subscription.

Finally, we published a new order event and verified successful SQS delivery.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-SNS-004 |
| Scenario | SNS Topic Policy Misconfiguration |
| SNS Topic | sns-lab04-order-events |
| SQS Queue | sns-lab04-order-queue |
| AWS Region | us-east-1 |
| Initial Delivery | ORD-4001 successful |
| Fault Injection | Explicit sns:Subscribe deny |
| Fault Condition | sns:Protocol = sqs |
| Subscribe Failure | AuthorizationError |
| Fault Publication | ORD-4002 accepted |
| Root Cause | Incorrect SNS topic policy |
| Remediation | Original policy restored |
| Recovery Subscription | Successfully recreated |
| Recovery Delivery | ORD-4003 received |
| Security Review | Covered |
| Cleanup | Temporary resources deleted |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

SNS topic resource policies are essential security controls for AWS event-driven architectures.

However, incorrect policy conditions can block legitimate subscriptions even when publishing and destination queue permissions remain operational.

Production Cloud Engineers and Cloud Security Engineers must understand identity policies, resource-based policies, explicit deny evaluation, and service-specific condition keys.

This lab demonstrates how to reproduce, investigate, and remediate an SNS topic policy misconfiguration without granting unnecessary permissions.

**Key takeaway:** An applicable explicit deny on `sns:Subscribe` can prevent legitimate SQS subscriptions. Restore or narrowly correct the resource policy, then verify the actual message-delivery path.

---

## Official AWS Documentation

- [Amazon SNS Developer Guide](https://docs.aws.amazon.com/sns/latest/dg/welcome.html)
- [Amazon SNS Access Policy Examples](https://docs.aws.amazon.com/sns/latest/dg/sns-access-policy-use-cases.html)
- [SNS Identity-Based Policies](https://docs.aws.amazon.com/sns/latest/dg/sns-using-identity-based-policies.html)
- [SNS IAM Actions and Condition Keys](https://docs.aws.amazon.com/service-authorization/latest/reference/list_sns.html)
- [IAM Policy Evaluation Logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html)
- [AWS CLI — GetTopicAttributes](https://docs.aws.amazon.com/cli/latest/reference/sns/get-topic-attributes.html)
- [AWS CLI — SetTopicAttributes](https://docs.aws.amazon.com/cli/latest/reference/sns/set-topic-attributes.html)
- [AWS CLI — Subscribe](https://docs.aws.amazon.com/cli/latest/reference/sns/subscribe.html)
- [AWS CLI — Publish](https://docs.aws.amazon.com/cli/latest/reference/sns/publish.html)
- [Subscribe SQS to SNS](https://docs.aws.amazon.com/sns/latest/dg/subscribe-sqs-queue-to-sns-topic.html)
- [Amazon SNS Pricing](https://aws.amazon.com/sns/pricing/)
- [Amazon SQS Pricing](https://aws.amazon.com/sqs/pricing/)