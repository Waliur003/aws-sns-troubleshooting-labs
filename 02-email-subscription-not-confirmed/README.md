# Lab 02 — Amazon SNS Email Subscription Not Confirmed

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to investigate an Amazon Simple Notification Service (SNS) email subscription that remains in the `PendingConfirmation` state.

Amazon SNS is a fully managed publish/subscribe messaging service that distributes notifications and application events to subscribed endpoints.

SNS supports email subscriptions for operational alerts, application notifications, monitoring, and incident response.

However, creating an email subscription does not automatically activate notification delivery.

The recipient must explicitly confirm that they want to receive messages.

Until the subscription is confirmed, ordinary SNS notifications will not be delivered through that pending subscription.

This can create a production incident where an application successfully publishes an SNS notification but the intended recipient receives nothing.

In this lab, we create a dedicated SNS Standard topic and subscribe an email address owned by the lab operator.

We deliberately leave the subscription unconfirmed, publish a test notification, and investigate why the email does not arrive.

We examine the topic configuration, subscription status, subscription ARN, endpoint, and CloudWatch metrics.

After identifying the root cause, we confirm the subscription using the AWS confirmation email.

We then publish a second test notification and verify successful delivery.

Finally, we review notification reliability, security considerations, cost management, and cleanup.

### Troubleshooting Workflow

```text
Prepare WSL2 Ubuntu
          |
          v
Verify AWS Identity
          |
          v
Create SNS Topic
          |
          v
Create Email Subscription
          |
          v
Confirmation Email Sent
          |
          v
Leave Subscription Unconfirmed
          |
          v
PendingConfirmation
          |
          v
Publish TEST-2001
          |
          v
SNS Publish Successful
          |
          v
Notification Not Delivered
          |
          v
Investigate Subscription
          |
          v
Identify Root Cause
          |
          v
Confirm Email Subscription
          |
          v
Subscription Active
          |
          v
Publish TEST-2002
          |
          v
Verify Email Delivery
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

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-SNS-002 |
| Lab Name | Email Subscription Not Confirmed |
| Difficulty | Beginner–Intermediate |
| Primary AWS Service | Amazon SNS |
| Supporting Services | AWS IAM, AWS STS, Amazon CloudWatch |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| SNS Topic | `sns-lab02-email-alerts` |
| Topic Type | Standard |
| Subscription Protocol | `email` |
| Subscription Endpoint | Operator-controlled email address |
| Fault Injection | Leave email subscription unconfirmed |
| Failure State | `PendingConfirmation` |
| Initial Notification | TEST-2001 |
| Recovery Notification | TEST-2002 |
| Root Cause | Missing recipient confirmation |
| Remediation | Confirm subscription through email |
| Verification | Confirmed subscription and actual email receipt |
| Project Tag | SNS-Troubleshooting-Lab02 |
| Cleanup | Unsubscribe and delete SNS topic |

### Incident Classification

**Category:** SNS Subscription Lifecycle Failure

**Affected Component:** Email Subscription

**Failure Type:** Pending Confirmation

**Business Impact:** Important SNS email notifications may not reach intended recipients.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon SNS topics.
2. Email subscriptions.
3. SNS subscription lifecycle.
4. Subscribe API.
5. Subscription confirmation emails.
6. PendingConfirmation state.
7. Subscription ARN.
8. ListSubscriptionsByTopic.
9. GetSubscriptionAttributes.
10. Publish API.
11. Difference between publication and delivery.
12. SNS topic attributes.
13. AWS CLI troubleshooting.
14. Email endpoint verification.
15. Subscription confirmation workflow.
16. CloudWatch SNS metrics.
17. Notification reliability.
18. Recipient consent.
19. SNS email security considerations.
20. Resource cleanup.
21. Root cause analysis.
22. Production incident documentation.

---

## 03. Production Incident Scenario

### Business Context

A company uses Amazon SNS to distribute infrastructure alerts to its operations team.

The SNS topic receives notifications such as:

- Server health alerts.
- Application failures.
- Infrastructure availability warnings.
- Cloud security notifications.
- Monitoring events.
- Operational incidents.

An engineer adds a new email address as a subscriber.

The subscription appears in the SNS topic, but the engineer never confirms the subscription.

Later, the monitoring application publishes an alert.

SNS successfully accepts the message, but the expected email notification never arrives.

### Production Symptoms

- SNS topic exists.
- Publish returns a MessageId.
- Email subscription appears in the topic.
- Subscription status is PendingConfirmation.
- Ordinary notifications do not reach the email recipient through that subscription.
- No IAM Publish failure is required.

### Potential Business Impact

- Missed infrastructure alerts.
- Delayed incident response.
- Unnoticed application failures.
- Delayed cloud security notifications.
- Reduced monitoring reliability.
- Increased operational risk.

### Incident Objective

Identify why published notifications are not delivered and activate the email subscription through the required confirmation process.

---

## 04. AWS Architecture

### Broken Architecture

```text
                 Monitoring System
                        |
                        v
                    SNS Publish
                        |
                        v
                    SNS Topic
                        |
                        v
                 Email Subscription
                        |
                        v
                 PendingConfirmation
                        |
                        X
                  Email Delivery
                        |
                        v
                 Notification Missing
```

### Confirmation Workflow

```text
                  SNS Subscribe
                        |
                        v
               Confirmation Email
                        |
                        v
                 Email Recipient
                        |
                        v
              Click Confirm Subscription
                        |
                        v
                  SNS Confirmation
                        |
                        v
                Subscription Active
```

### Recovered Architecture

```text
                  Alert Producer
                        |
                        v
                   SNS Publish
                        |
                        v
                    SNS Topic
                        |
                        v
                Confirmed Subscription
                        |
                        v
                    Email Endpoint
                        |
                        v
                Notification Received
```

### AWS Components

| Component | Purpose |
|---|---|
| Amazon SNS | Publishes notifications |
| SNS Topic | Message distribution channel |
| Email Subscription | Connects topic to email address |
| Confirmation Email | Requests recipient authorization |
| AWS STS | Verifies calling identity |
| IAM | Controls SNS operations |
| CloudWatch | Provides SNS metrics |
| AWS CLI | Performs configuration and investigation |
| Bash | Executes troubleshooting commands |
| jq | Parses JSON responses |

---

## 05. Understanding Amazon SNS Email Subscriptions

SNS email subscriptions allow messages from an SNS topic to be delivered to a specified email endpoint.

### Subscription Lifecycle

```text
Subscribe Request
       |
       v
Confirmation Email Generated
       |
       v
PendingConfirmation
       |
       +---------------------+
       |                     |
       v                     v
Recipient Confirms     No Confirmation
       |                     |
       v                     v
Subscription Active    Subscription Pending
       |                     |
       v                     X
Notifications Delivered  No Regular Delivery
```

### Important API Operations

| API | Purpose |
|---|---|
| CreateTopic | Creates SNS topic |
| Subscribe | Requests a subscription |
| ListSubscriptionsByTopic | Lists subscriptions |
| GetSubscriptionAttributes | Gets subscription configuration |
| ConfirmSubscription | Confirms subscription using a token |
| Publish | Publishes notifications |
| Unsubscribe | Removes subscription |
| DeleteTopic | Deletes topic |

### Important Concept

A successful Subscribe API response does not guarantee that an email subscription is confirmed.

A successful Publish API response does not guarantee that the email endpoint received the message.

---

## 06. Understanding PendingConfirmation

PendingConfirmation indicates that the subscription has not completed the required confirmation process.

### Example

```text
Protocol        = email

Endpoint        = operator@example.com

SubscriptionArn = PendingConfirmation
```

The email address is illustrative.

### Why Confirmation Is Required

SNS requires recipients to explicitly authorize email notifications.

This protects users against unwanted subscriptions.

### What Happens While Pending?

- SNS retains the subscription request.
- A confirmation email is sent.
- The recipient must confirm the subscription.
- Ordinary notifications are not delivered through the pending subscription.
- Topic publishing can still succeed.

### Important API Detail

When using the Subscribe API with `ReturnSubscriptionArn=true`, AWS can return a subscription ARN even when confirmation is still pending.

Therefore, an ARN returned by Subscribe alone does not prove the subscription is active.

Use ListSubscriptionsByTopic or GetSubscriptionAttributes to determine the actual state.

---

## 07. Understanding Publish Versus Delivery

### Successful Publication

A producer publishes a message to SNS.

```text
Publish Request
      |
      v
SNS Accepts Message
      |
      v
MessageId Returned
```

### Successful Delivery

SNS delivers a notification through an active subscription.

```text
Publish Request
      |
      v
SNS Topic
      |
      v
Confirmed Subscription
      |
      v
Email Endpoint
      |
      v
Notification Received
```

### Key Difference

| Publish Success | Delivery Success |
|---|---|
| SNS accepted a message | Subscriber received notification |
| Returns MessageId | Requires actual delivery evidence |
| Does not require a subscriber | Requires active subscription |
| Does not prove email receipt | Verified by recipient and supporting evidence |

### Production Lesson

Do not treat a successful Publish response as proof that monitoring alerts reached their recipients.

---

## 08. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Bash.
- jq.
- AWS credentials.
- Access to an email inbox you control.

### Relevant IAM Permissions

```text
sts:GetCallerIdentity

sns:CreateTopic
sns:GetTopicAttributes
sns:Subscribe
sns:ListSubscriptionsByTopic
sns:GetSubscriptionAttributes
sns:Publish
sns:ConfirmSubscription
sns:Unsubscribe
sns:ListTagsForResource
sns:DeleteTopic

cloudwatch:GetMetricStatistics
```

The exact permissions required depend on the operation and caller.

### Safety Requirements

- Use a dedicated SNS topic.
- Use an email address you own or are authorized to subscribe.
- Do not subscribe unrelated people.
- Avoid real customer information in test notifications.
- Keep confirmation links private.
- Do not commit email addresses or confirmation tokens to GitHub.
- Verify AWS account and Region.
- Remove the subscription after testing.
- Delete the disposable SNS topic.

### Project Tag

```text
Project = SNS-Troubleshooting-Lab02
```

---

## 09. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-sns-troubleshooting-labs

mkdir -p 02-email-subscription-not-confirmed

cd 02-email-subscription-not-confirmed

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

export TOPIC_NAME="sns-lab02-email-alerts"

export PROJECT_TAG="SNS-Troubleshooting-Lab02"

export TOPIC_ARN="arn:aws:sns:${AWS_REGION}:${ACCOUNT_ID}:${TOPIC_NAME}"
```

### Step 5 — Configure Email Endpoint

```bash
read -r -p "Enter your test email address: " EMAIL_ENDPOINT

export EMAIL_ENDPOINT
```

### Step 6 — Verify Non-Sensitive Variables

```bash
echo "$AWS_REGION"

echo "$ACCOUNT_ID"

echo "$TOPIC_NAME"

echo "$TOPIC_ARN"
```

### Step 7 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
evidence/
lab02-resources.env

*.log
.env
.env.*
*.pem
*.key

__pycache__/
*.pyc
EOF
```

---

## 10. Verify AWS Identity and Existing Topic

### Step 1 — Verify Identity

```bash
aws sts get-caller-identity \
  --output json
```

### Step 2 — Save Identity Evidence

```bash
aws sts get-caller-identity \
  > evidence/caller-identity.json
```

### Step 3 — Verify Account

```bash
jq '{Account,Arn}' \
  evidence/caller-identity.json
```

### Step 4 — Check Existing Topic

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected for a new lab: topic-not-found response.

If the topic already exists, verify that it belongs to this disposable lab before proceeding.

---

## 11. Create the Amazon SNS Topic

### Step 1 — Create Topic

```bash
aws sns create-topic \
  --name "$TOPIC_NAME" \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/topic-created.json
```

### Step 2 — Inspect Response

```bash
jq . evidence/topic-created.json
```

Expected structure:

```json
{
  "TopicArn": "arn:aws:sns:us-east-1:123456789012:sns-lab02-email-alerts"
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

### Step 4 — Verify Project Tag

```bash
aws sns list-tags-for-resource \
  --resource-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 5 — Capture Baseline

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-baseline.json
```

### Step 6 — Inspect Subscription Counts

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

## 12. Create the Email Subscription

### Step 1 — Subscribe the Email Endpoint

```bash
aws sns subscribe \
  --topic-arn "$TOPIC_ARN" \
  --protocol email \
  --notification-endpoint "$EMAIL_ENDPOINT" \
  --region "$AWS_REGION" \
  > evidence/subscription-created.json
```

This deliberately omits `--return-subscription-arn` to simplify inspection of the pending state.

### Step 2 — Inspect the Subscribe Response

```bash
jq . evidence/subscription-created.json
```

Expected:

```json
{
  "SubscriptionArn": "pending confirmation"
}
```

### Step 3 — List Subscriptions

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-pending.json
```

### Step 4 — Inspect Subscription

```bash
jq '.Subscriptions[] | {
  Protocol,
  Endpoint,
  SubscriptionArn
}' evidence/subscriptions-pending.json
```

Expected:

```text
Protocol = email

Endpoint = operator-controlled address

SubscriptionArn = PendingConfirmation
```

### Step 5 — Verify Pending State

```bash
jq -e \
  --arg email "$EMAIL_ENDPOINT" '
  [
    .Subscriptions[]
    | select(
        .Protocol == "email"
        and .Endpoint == $email
        and (
          (.SubscriptionArn | ascii_downcase)
          == "pendingconfirmation"
          or
          (.SubscriptionArn | ascii_downcase)
          == "pending confirmation"
        )
      )
  ]
  | length == 1
' evidence/subscriptions-pending.json
```

Expected:

```text
true
```

### Fault State Established

The subscription exists but remains unconfirmed.

---

## 13. Fault Injection — Leave Subscription Unconfirmed

### Fault Description

The recipient receives the confirmation request but does not confirm the subscription.

This simulates a common operational mistake during monitoring or notification setup.

### Fault Architecture

```text
SNS Topic
    |
    v
Email Subscription
    |
    v
PendingConfirmation
    |
    X
Notification Delivery
```

### Important Detail

The SNS confirmation email is different from a notification published by the application.

Receiving the confirmation request does not mean the subscription is already active.

### Expected Findings

| Component | Result |
|---|---|
| SNS Topic | Exists |
| Email Endpoint | Configured |
| Subscribe API | Successful |
| Subscription | Pending |
| Confirmation | Not completed |
| Ordinary Delivery | Inactive |

---

## 14. Reproduce the Notification Failure

### Step 1 — Publish TEST-2001

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "SNSLab02PendingSubscription" \
  --message "TEST-2001: Alert published while email subscription is pending." \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json
```

### Step 2 — Inspect Publish Response

```bash
jq . evidence/fault-publish.json
```

### Step 3 — Verify MessageId

```bash
jq -e '.MessageId != null' \
  evidence/fault-publish.json
```

Expected:

```text
true
```

### Step 4 — Inspect Recipient Inbox

Search for:

```text
SNSLab02PendingSubscription
```

The ordinary notification should not arrive through the still-pending subscription.

The recipient may separately see:

```text
AWS Notification - Subscription Confirmation
```

That is the confirmation request, not the test alert.

### Step 5 — Save Fault-State Evidence

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/fault-subscription-state.json
```

### Step 6 — Inspect State

```bash
jq '.Subscriptions[] | {
  Protocol,
  SubscriptionArn
}' evidence/fault-subscription-state.json
```

Expected: PendingConfirmation.

### Fault Findings

| Check | Expected Result |
|---|---|
| SNS Publish | Successful |
| MessageId | Returned |
| Subscription | PendingConfirmation |
| Recipient confirmed | No |
| Test notification | Not delivered |
| Root Cause | Missing confirmation |

---

## 15. Investigate the Failure

### Step 1 — Verify Caller Identity

```bash
aws sts get-caller-identity
```

### Step 2 — Verify Topic Configuration

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 3 — Inspect Subscriptions

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 4 — Inspect Subscription Counts

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --query 'Attributes.{
    Confirmed:SubscriptionsConfirmed,
    Pending:SubscriptionsPending
  }' \
  --region "$AWS_REGION"
```

Expected after counters update:

```text
Confirmed = 0

Pending = 1
```

### Step 5 — Verify Endpoint and Protocol

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --query 'Subscriptions[].{
    Protocol:Protocol,
    Endpoint:Endpoint,
    Status:SubscriptionArn
  }' \
  --region "$AWS_REGION"
```

### Investigation Findings

| Component | Finding |
|---|---|
| AWS Credentials | Valid |
| Topic | Exists |
| Publish | Successful |
| Subscription Protocol | email |
| Endpoint | Configured |
| Subscription Status | Pending |
| IAM Publish Error | Not observed |
| Root Cause | Unconfirmed subscription |

---

## 16. Root Cause Analysis — Five Whys

### Primary Root Cause

The recipient never completed the SNS email subscription confirmation process.

### Five Whys

**Why 1 — Why didn't the notification arrive?**

The email subscription was not active.

**Why 2 — Why wasn't it active?**

The subscription remained in PendingConfirmation.

**Why 3 — Why was confirmation necessary?**

SNS email subscriptions require recipient consent.

**Why 4 — Why did SNS Publish still succeed?**

SNS publication is separate from subscriber confirmation and delivery.

**Why 5 — How can this be prevented?**

Verify subscription state and test notification delivery before treating the alerting system as operational.

### Root Cause Diagram

```text
Email Subscription Created
          |
          v
Confirmation Email Sent
          |
          v
Recipient Does Not Confirm
          |
          v
PendingConfirmation
          |
          v
SNS Publish Succeeds
          |
          v
Email Notification Not Delivered
```

### Root Cause Classification

| Category | Finding |
|---|---|
| AWS Service | Amazon SNS |
| Topic | Healthy |
| Publish API | Successful |
| Subscription | Pending |
| Failure Type | Subscription lifecycle |
| Root Cause | Missing confirmation |
| Remediation | Confirm subscription |
| Verification | Actual notification received |

---

## 17. Remediation — Confirm Subscription

### Step 1 — Find Confirmation Email

Open the recipient inbox.

Search for:

```text
AWS Notification - Subscription Confirmation
```

Check:

- Inbox.
- Spam.
- Junk.
- Email security filters.

### Step 2 — Verify the Request

Confirm that the message refers to:

```text
sns-lab02-email-alerts
```

Inspect the sender and destination before following the confirmation link.

### Step 3 — Confirm Subscription

Choose **Confirm subscription** in the legitimate Amazon SNS confirmation email.

This explicitly authorizes SNS to send notifications to the endpoint.

### Step 4 — Verify Using AWS CLI

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-confirmed.json
```

### Step 5 — Inspect Subscription ARN

```bash
jq '.Subscriptions[] | {
  Protocol,
  Endpoint,
  SubscriptionArn
}' evidence/subscriptions-confirmed.json
```

Expected: a full subscription ARN rather than PendingConfirmation.

### Step 6 — Extract Confirmed ARN

```bash
export SUBSCRIPTION_ARN=$(jq -r \
  --arg email "$EMAIL_ENDPOINT" '
  .Subscriptions[]
  | select(
      .Protocol == "email"
      and .Endpoint == $email
      and (.SubscriptionArn | startswith("arn:aws:sns:"))
    )
  | .SubscriptionArn
' evidence/subscriptions-confirmed.json)
```

### Step 7 — Validate

```bash
test -n "$SUBSCRIPTION_ARN" && \
  echo "Confirmed subscription ARN captured."
```

### Step 8 — Retrieve Subscription Attributes

```bash
aws sns get-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscription-attributes.json
```

### Step 9 — Inspect Confirmation Status

```bash
jq '{
  PendingConfirmation:
    .Attributes.PendingConfirmation,
  Protocol:
    .Attributes.Protocol,
  TopicArn:
    .Attributes.TopicArn
}' evidence/subscription-attributes.json
```

Expected:

```text
PendingConfirmation = false
```

### Remediation Finding

The email recipient has confirmed the subscription.

SNS can now deliver ordinary notifications through that active subscription.

---

## 18. Recovery Verification — Publish TEST-2002

### Step 1 — Publish Recovery Notification

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "SNSLab02RecoverySuccessful" \
  --message "TEST-2002: SNS email subscription confirmed. Delivery verification message." \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 2 — Verify MessageId

```bash
jq -e '.MessageId != null' \
  evidence/recovery-publish.json
```

Expected:

```text
true
```

### Step 3 — Inspect Recipient Inbox

Search for:

```text
SNSLab02RecoverySuccessful
```

Expected body:

```text
TEST-2002: SNS email subscription confirmed.
Delivery verification message.
```

### Step 4 — Verify Subscription Counts

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --query 'Attributes.{
    Confirmed:SubscriptionsConfirmed,
    Pending:SubscriptionsPending
  }' \
  --region "$AWS_REGION" \
  > evidence/recovery-subscription-counts.json
```

Expected after updates propagate:

```text
Confirmed = 1

Pending = 0
```

### Step 5 — Record Inbox Verification

```bash
read -r -p "Did you receive the recovery email? (yes/no): " RECEIVED_EMAIL

printf 'Recovery email received: %s\n' "$RECEIVED_EMAIL" \
  > evidence/recovery-email-verification.txt
```

### Recovery Success Criteria

- Subscription is confirmed.
- Subscription has an active ARN.
- Publish returns MessageId.
- Recipient actually receives TEST-2002.

A MessageId alone is not sufficient proof of recovery.

---

## 19. Before-and-After Comparison

| Test | Fault State | Recovered State |
|---|---|---|
| SNS Topic | Exists | Exists |
| Publish | Successful | Successful |
| Email Endpoint | Configured | Configured |
| Subscription | PendingConfirmation | Confirmed |
| Subscription ARN in list | Pending indicator | Actual ARN |
| Recipient Confirmation | No | Yes |
| TEST-2001 | Not delivered | Not automatically replayed |
| TEST-2002 | Not yet published | Delivered upon successful verification |

### Important Detail

Confirming an SNS email subscription does not retroactively deliver ordinary messages published while the subscription was pending.

Publish a new message after confirmation to verify recovery.

---

## 20. Troubleshooting Missing Confirmation Emails

### Scenario 01 — Wrong Email Address

**Symptom:** Recipient never sees a confirmation email.

**Investigation:** Inspect the subscription Endpoint.

**Remediation:** Correct the intended endpoint using a new subscription request when appropriate.

### Scenario 02 — Spam or Junk Filtering

**Symptom:** Confirmation message is not in the inbox.

**Investigation:** Search Spam, Junk, and mailbox filters.

**Remediation:** Review the legitimate SNS message and complete confirmation.

### Scenario 03 — Subscription Still Pending

**Symptom:** Publish succeeds but the email subscription remains unconfirmed.

**Investigation:** Check ListSubscriptionsByTopic.

**Remediation:** Complete recipient confirmation.

### Scenario 04 — Incorrect Topic or Region

**Symptom:** The intended subscription doesn't appear.

**Investigation:** Verify account, Region, topic ARN, and endpoint.

**Remediation:** Correct the resource reference.

### Scenario 05 — Confirmed but Notifications Still Missing

**Symptom:** Subscription is active but notifications do not reach the inbox.

**Investigation:** Check endpoint filtering, notification content, SNS metrics, and related delivery behavior.

**Remediation:** Continue with a delivery-focused investigation.

This is the focus of Lab 03.

### Troubleshooting Summary

| Symptom | Possible Cause | Investigation |
|---|---|---|
| PendingConfirmation | No recipient approval | Subscription state |
| No confirmation email | Wrong endpoint or filtering | Endpoint and inbox |
| Wrong subscription | Incorrect topic/Region | Topic ARN |
| Publish succeeds, no email | Pending subscription | Subscription status |
| Confirmed but no delivery | Delivery or mailbox issue | Email and monitoring |

---

## 21. Optional — ConfirmSubscription API

SNS also provides a ConfirmSubscription API.

The required token comes from the actual confirmation message.

### Example

```bash
aws sns confirm-subscription \
  --topic-arn "$TOPIC_ARN" \
  --token "$CONFIRMATION_TOKEN" \
  --region "$AWS_REGION"
```

### Important Security Requirements

- Do not guess confirmation tokens.
- Do not publish tokens to GitHub.
- Do not expose confirmation URLs.
- Do not attempt to confirm another person's email without authorization.
- Prefer normal confirmation through the recipient's inbox for this lab.

The Subscribe API does not provide the confirmation token.

---

## 22. CloudWatch Metrics Investigation

### Relevant Metrics

| Metric | Description |
|---|---|
| NumberOfMessagesPublished | Messages published to SNS |
| NumberOfNotificationsDelivered | Notification deliveries reported by SNS |
| NumberOfNotificationsFailed | Failed delivery attempts reported by SNS |

### Step 1 — Configure Time Window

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

### Step 5 — Inspect Evidence

```bash
jq . evidence/messages-published.json

jq . evidence/notifications-delivered.json

jq . evidence/notifications-failed.json
```

### Important Limitations

CloudWatch metrics can be delayed.

A pending subscription should not automatically be interpreted as a failed delivery attempt counted by the failure metric.

For this incident, the most reliable verification is the subscription state and actual recipient inbox receipt.

---

## 23. Cloud Security Engineering Considerations

### Recipient Consent

Email subscription confirmation ensures the recipient explicitly accepts notifications.

### IAM Least Privilege

Publishers and subscription administrators should have only the necessary SNS permissions.

### Email Privacy

Do not publish sensitive customer data, passwords, access keys, or confidential information through ordinary email notifications.

### Endpoint Privacy

Subscription API responses can contain recipient email addresses.

Keep evidence files private.

### Confirmation Token Security

Confirmation tokens and URLs are authorization-sensitive information.

### Notification Reliability

Operational monitoring should not rely on untested email subscriptions.

### Security Alerting

Critical cloud security notifications should have verified destinations and appropriate escalation procedures.

### Configuration Validation

Check subscription confirmation as part of operational readiness.

### Security Principle

**A notification system is not ready for production until its endpoints are authorized, confirmed, and successfully tested.**

---

## 24. Production Prevention and Best Practices

### Validate Subscriptions

Verify subscriptions after creation.

### Test Delivery

Publish a test notification and confirm it is received.

### Use Infrastructure as Code

Manage SNS topics and compatible subscription resources using Terraform or CloudFormation.

Email endpoint confirmation remains a recipient-controlled action.

### Monitor Delivery

Use SNS and CloudWatch metrics for operational visibility.

### Verify During Deployment

Include subscription readiness checks in the deployment checklist.

### Document Ownership

Maintain clear ownership for operational alert recipients.

### Avoid Single Points of Failure

For critical incidents, consider suitable redundant notification and escalation paths.

---

## 25. Cost Management

### Potential Charges

| Resource | Billing Consideration |
|---|---|
| SNS Topic | SNS request usage |
| SNS Email Notifications | Applicable delivery usage |
| CloudWatch Metrics | Applicable monitoring usage |
| IAM | No separate standard IAM charge |

### Lab Cost Controls

- Create one SNS topic.
- Use one email subscription.
- Publish only a small number of test notifications.
- Avoid SMS subscriptions.
- Avoid repeated test publishing.
- Delete resources after testing.

### Important Note

SNS email notification pricing and usage limits may differ from other delivery protocols.

Refer to current AWS pricing before large-scale notification testing.

---

## 26. Save Environment and Cleanup

### Step 1 — Save Environment

```bash
cat > lab02-resources.env <<EOF
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export ACCOUNT_ID="$ACCOUNT_ID"
export TOPIC_NAME="$TOPIC_NAME"
export TOPIC_ARN="$TOPIC_ARN"
export PROJECT_TAG="$PROJECT_TAG"
export SUBSCRIPTION_ARN="${SUBSCRIPTION_ARN:-}"
EOF

chmod 600 lab02-resources.env
```

### Step 2 — Restore Later

```bash
source lab02-resources.env
```

### Step 3 — Verify Ownership

```bash
aws sns list-tags-for-resource \
  --resource-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected:

```text
Project = SNS-Troubleshooting-Lab02
```

### Step 4 — Verify Subscription

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Verify that the subscription belongs to the intended lab endpoint.

### Step 5 — Unsubscribe

```bash
if [[ "${SUBSCRIPTION_ARN:-}" == arn:aws:sns:* ]]; then

  aws sns unsubscribe \
    --subscription-arn "$SUBSCRIPTION_ARN" \
    --region "$AWS_REGION"

  echo "Confirmed subscription removed."

else

  echo "No confirmed subscription ARN available."
  echo "Check pending subscription status."

fi
```

If the subscription is still pending, first determine its state and follow AWS's supported cleanup behavior.

Do not assume an unconfirmed subscription can be handled exactly like a normal confirmed subscription.

### Step 6 — Delete Topic

After confirming the resource is the disposable lab topic:

```bash
aws sns delete-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 7 — Verify Deletion

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected: topic-not-found response.

### Cleanup Summary

| Resource | Expected State |
|---|---|
| SNS Topic | Deleted |
| Confirmed Subscription | Unsubscribed |
| Pending Subscription | Reviewed according to AWS behavior |
| IAM Roles | None created |
| IAM Policies | None modified |
| Local Evidence | Retained privately |
| GitHub Source | Retained |

---

## 27. Incident Report

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-SNS-002 |
| AWS Service | Amazon SNS |
| Topic | sns-lab02-email-alerts |
| Region | us-east-1 |
| Protocol | email |
| Fault | PendingConfirmation |
| Initial Test | TEST-2001 |
| Publish API | Successful |
| Initial Delivery | Not delivered through pending subscription |
| Root Cause | Recipient did not confirm |
| Remediation | Email subscription confirmed |
| Recovery Test | TEST-2002 |
| Verification | Confirmed subscription and inbox receipt |
| Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Created lab folder |
| Authentication | Verified AWS identity |
| Topic Setup | Created SNS topic |
| Subscription Setup | Requested email subscription |
| Fault State | Left confirmation pending |
| Detection | Published TEST-2001 |
| Investigation | Inspected pending status |
| Root Cause | Missing recipient confirmation |
| Remediation | Confirmed subscription |
| Recovery | Published TEST-2002 |
| Verification | Checked actual email delivery |
| Monitoring | Reviewed CloudWatch metrics |
| Cleanup | Unsubscribed and deleted topic |

The timeline describes the simulated exercise, not measured incident timestamps.

---

## 28. Interview Questions and Answers

**Q1. What is an SNS email subscription?**

An SNS subscription that sends topic notifications to an email address.

**Q2. Why does SNS require email confirmation?**

To ensure recipients explicitly agree to receive notifications.

**Q3. What does PendingConfirmation mean?**

The subscription is awaiting recipient confirmation.

**Q4. Can SNS Publish succeed when the email subscription is pending?**

Yes. Publishing and subscription confirmation are separate operations.

**Q5. What does a successful Publish response prove?**

SNS accepted the publication. It does not prove email receipt.

**Q6. How do you list subscriptions using AWS CLI?**

Use `aws sns list-subscriptions-by-topic`.

**Q7. What is a SubscriptionArn?**

The ARN identifying an SNS subscription.

**Q8. Can Subscribe return an ARN before confirmation?**

Yes, when ReturnSubscriptionArn is enabled.

**Q9. How do you verify that an email subscription is confirmed?**

Inspect the subscription state and PendingConfirmation attribute.

**Q10. What is ConfirmSubscription?**

An SNS API that confirms a subscription using the token sent to the endpoint.

**Q11. Can an SNS administrator force another person to accept email notifications?**

No. The normal email confirmation process requires recipient participation.

**Q12. Why might a confirmation email not arrive?**

An incorrect email address, filtering, mailbox controls, or other delivery conditions.

**Q13. What should you verify before relying on SNS for operational alerts?**

Confirm the subscription and test actual notification receipt.

**Q14. What is the difference between Subscribe and Publish?**

Subscribe establishes a recipient relationship. Publish sends a message to the topic.

**Q15. How do you investigate a subscription that remains pending?**

Verify the account, Region, topic ARN, endpoint, confirmation email, and listed subscription state.

**Q16. Why should email subscription evidence remain private?**

It may contain recipient email addresses and subscription identifiers.

**Q17. Why should confirmation tokens remain private?**

They authorize subscription confirmation.

**Q18. Which CloudWatch metrics are relevant?**

NumberOfMessagesPublished, NumberOfNotificationsDelivered, and NumberOfNotificationsFailed.

**Q19. Does confirmation replay an earlier notification sent while pending?**

No. Send a new message after confirmation.

**Q20. How would you explain this lab in an interview?**

I created an Amazon SNS Standard topic and configured an email subscription using AWS CLI.

I intentionally left the subscription in PendingConfirmation and published a test notification.

SNS successfully accepted the message, but the email endpoint did not receive the notification.

I investigated the topic configuration, endpoint, subscription ARN, and subscription counts.

I identified missing recipient confirmation as the root cause.

I then completed the confirmation through the recipient's inbox.

After confirming the subscription, I published a new test message and verified successful delivery.

Finally, I reviewed CloudWatch monitoring, recipient consent, email notification security, and resource cleanup.

This lab demonstrated SNS subscription lifecycle troubleshooting, delivery verification, root cause analysis, and production-style remediation.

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
│   ├── README.md
│   ├── .gitignore
│   ├── lab02-resources.env
│   │
│   └── evidence/
│       ├── caller-identity.json
│       ├── topic-created.json
│       ├── topic-baseline.json
│       ├── subscription-created.json
│       ├── subscriptions-pending.json
│       ├── fault-publish.json
│       ├── fault-subscription-state.json
│       ├── subscriptions-confirmed.json
│       ├── subscription-attributes.json
│       ├── recovery-publish.json
│       ├── recovery-subscription-counts.json
│       ├── recovery-email-verification.txt
│       ├── messages-published.json
│       ├── notifications-delivered.json
│       └── notifications-failed.json
│
├── 03-sns-notification-not-delivered/
├── 04-sns-topic-policy-misconfiguration/
├── 05-sns-to-sqs-delivery-failure/
├── 06-sns-message-filter-misconfiguration/
├── 07-sns-to-lambda-invocation-failure/
└── 08-sns-delivery-status-investigation/
```

### Recommended Public GitHub Structure

```text
02-email-subscription-not-confirmed/
├── README.md
└── .gitignore
```

The evidence directory and local environment file are excluded to protect endpoint information.

### Recommended `.gitignore`

```gitignore
# Lab evidence
evidence/

# Local configuration
lab02-resources.env

# Environment variables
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
```

### Skills Demonstrated

- Amazon SNS.
- SNS Standard Topics.
- Email subscriptions.
- SNS Subscribe API.
- PendingConfirmation.
- Subscription lifecycle.
- Subscription ARN.
- ListSubscriptionsByTopic.
- GetSubscriptionAttributes.
- ConfirmSubscription.
- SNS Publish.
- CloudWatch metrics.
- AWS CLI v2.
- Linux Bash.
- jq.
- AWS STS.
- Recipient consent.
- Notification delivery troubleshooting.
- Root cause analysis.
- Production remediation.
- Cloud security engineering.
- Resource cleanup.

---

## 30. Lessons Learned and Final Outcome

### Lessons Learned

This lab demonstrates how an SNS notification can fail to reach an email endpoint even when the publishing operation is successful.

We created an SNS Standard topic and requested an email subscription.

We intentionally left the subscription unconfirmed.

We then published a test notification and observed that SNS accepted the message even though the email subscription was inactive.

We investigated the topic configuration, subscription state, and subscription ARN.

The root cause was the missing recipient confirmation.

We remediated the issue by confirming the subscription through the recipient's email inbox.

After confirmation, we published another test notification and verified email delivery.

Finally, we reviewed monitoring, security considerations, and cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-SNS-002 |
| Scenario | Email Subscription Not Confirmed |
| SNS Topic | sns-lab02-email-alerts |
| Region | us-east-1 |
| Protocol | email |
| Fault | PendingConfirmation |
| Initial Publish | Successful |
| Initial Notification | Not delivered |
| Root Cause | Missing confirmation |
| Remediation | Recipient confirms |
| Subscription Status | Confirmed |
| Recovery Publish | Successful |
| Recovery Email | Received |
| Security Review | Covered |
| Cleanup | Subscription and topic removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon SNS email subscription confirmation is a required part of reliable email notification delivery.

An SNS topic can successfully accept published messages while an unconfirmed email subscription remains inactive.

Production Cloud Engineers must verify both the publishing path and the recipient subscription state.

The most reliable recovery test combines an active subscription ARN with actual delivery of a new notification.

**Key Takeaway:** SNS Publish success does not guarantee email delivery. Always verify subscription confirmation and actual notification receipt.

---

## Official AWS Documentation

- [Amazon SNS Developer Guide](https://docs.aws.amazon.com/sns/latest/dg/welcome.html)
- [Amazon SNS Email Subscription Setup](https://docs.aws.amazon.com/sns/latest/dg/sns-email-notifications.html)
- [AWS CLI — CreateTopic](https://docs.aws.amazon.com/cli/latest/reference/sns/create-topic.html)
- [AWS CLI — Subscribe](https://docs.aws.amazon.com/cli/latest/reference/sns/subscribe.html)
- [AWS CLI — ListSubscriptionsByTopic](https://docs.aws.amazon.com/cli/latest/reference/sns/list-subscriptions-by-topic.html)
- [AWS CLI — GetSubscriptionAttributes](https://docs.aws.amazon.com/cli/latest/reference/sns/get-subscription-attributes.html)
- [AWS CLI — ConfirmSubscription](https://docs.aws.amazon.com/cli/latest/reference/sns/confirm-subscription.html)
- [AWS CLI — Publish](https://docs.aws.amazon.com/cli/latest/reference/sns/publish.html)
- [AWS CLI — Unsubscribe](https://docs.aws.amazon.com/cli/latest/reference/sns/unsubscribe.html)
- [AWS CLI — DeleteTopic](https://docs.aws.amazon.com/cli/latest/reference/sns/delete-topic.html)
- [Amazon SNS Pricing](https://aws.amazon.com/sns/pricing/)