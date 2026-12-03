# Lab 01 — Amazon SNS Publish AccessDenied

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to troubleshoot an Amazon Simple Notification Service (SNS) publishing failure caused by an incorrect topic resource policy.

Amazon SNS is a fully managed publish/subscribe messaging service that enables applications to publish messages to topics and deliver notifications to subscribed endpoints.

Organizations use Amazon SNS for event-driven applications, security alerts, order notifications, infrastructure monitoring, and asynchronous communication between services.

However, publishing operations can fail when AWS Identity and Access Management (IAM) or SNS resource policies prevent the requesting identity from performing the `sns:Publish` action.

A common production incident occurs when a developer or application attempts to publish a message but receives an authorization error.

Possible causes include:

- Missing IAM identity-based permissions.
- Incorrect SNS topic ARN.
- Explicit deny statements.
- SNS topic policy misconfiguration.
- Permission boundaries.
- AWS Organizations service control policies.
- Session policies.
- VPC endpoint policies.
- Encryption-related permission problems.

In this lab, we create a dedicated Amazon SNS Standard topic and establish a healthy publishing baseline.

We then deliberately introduce an explicit deny statement into the SNS topic resource policy.

This causes subsequent SNS Publish requests to fail.

We investigate the authorization failure using AWS CLI, examine the topic resource policy, identify the explicit deny, and restore the original policy.

Finally, we verify successful publishing and delete the temporary AWS resources.

### Primary Learning Outcome

An applicable explicit deny in an SNS topic resource policy overrides an otherwise valid allow permission.

Successful troubleshooting requires identifying the actual authorization failure rather than granting unnecessarily broad IAM permissions.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-SNS-001 |
| Lab Name | SNS Publish AccessDenied |
| Difficulty | Beginner–Intermediate |
| Primary AWS Service | Amazon SNS |
| Supporting Services | IAM, AWS STS |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq |
| SNS Topic | `sns-lab01-orders` |
| Topic Type | Standard |
| Fault Type | Authorization failure |
| Fault Injection | Explicit Deny in SNS topic policy |
| Denied Action | `sns:Publish` |
| Healthy Test | ORD-1001 |
| Fault Test | ORD-1002 |
| Recovery Test | ORD-1003 |
| Investigation | Caller identity, topic attributes, policies |
| Root Cause | Incorrect SNS topic policy |
| Remediation | Restore original topic resource policy |
| Verification | Successful Publish and MessageId |
| Project Tag | SNS-Troubleshooting-Lab01 |
| Cleanup | Delete temporary SNS topic |

### Incident Classification

**Category:** AWS Authorization and Resource Policy Misconfiguration

**Affected Component:** Amazon SNS Topic

**Failure Type:** Explicit Deny

**Business Impact:** Applications cannot publish order notification events to the affected topic.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon SNS topics.
2. SNS Publish API.
3. IAM authentication and authorization.
4. Identity-based IAM policies.
5. SNS resource-based topic policies.
6. Explicit deny versus implicit deny.
7. AWS policy evaluation logic.
8. SNS topic ARN structure.
9. AWS STS caller identity.
10. SNS topic attributes.
11. SNS topic policy investigation.
12. Controlled fault injection.
13. AWS CLI error investigation.
14. Least-privilege remediation.
15. Configuration backup and restoration.
16. Successful Publish verification.
17. Security implications of topic policies.
18. Production incident root cause analysis.
19. AWS resource cleanup.
20. GitHub troubleshooting documentation.

---

## 03. Production Incident Scenario

### Business Context

An e-commerce application uses Amazon SNS to distribute order-related events.

Whenever a customer places an order, the application publishes an event to an SNS topic.

Subscribers can use these events to perform additional work such as:

- Sending customer notifications.
- Updating order-tracking systems.
- Processing inventory events.
- Triggering AWS Lambda.
- Sending messages to Amazon SQS.

### Expected Behavior

The order producer should successfully publish messages to the SNS topic.

```text
Application
    |
    v
AWS Identity
    |
    v
IAM Authorization
    |
    v
Amazon SNS Topic
    |
    v
Publish Accepted
    |
    v
MessageId Returned
```

### Production Failure

After a policy modification, the application begins receiving an authorization error.

Example:

```text
An error occurred (AuthorizationError)
when calling the Publish operation:

User is not authorized to perform SNS:Publish
on resource:

arn:aws:sns:us-east-1:ACCOUNT_ID:sns-lab01-orders
```

The topic still exists.

The application still has valid AWS credentials.

However, publishing is blocked by an explicit deny statement.

### Production Symptoms

- SNS topic exists.
- AWS authentication succeeds.
- SNS Publish fails.
- AuthorizationError appears.
- No MessageId is returned for the denied request.
- The application cannot publish notification events.

### Potential Business Impact

- Missing order events.
- Delayed customer notifications.
- Interrupted event-driven workflows.
- Failed application integrations.
- Delayed downstream processing.
- Increased operational incidents.

### Incident Objective

Determine why SNS Publish is denied and restore narrowly scoped authorization without introducing excessive permissions.

---

## 04. AWS Architecture

### Healthy Architecture

```text
               Order Application
                       |
                       v
                   AWS Identity
                       |
                       v
                 IAM Evaluation
                       |
                       v
                 Publish Allowed
                       |
                       v
                Amazon SNS Topic
                       |
                       v
                  MessageId
```

### Faulty Architecture

```text
               Order Application
                       |
                       v
                   AWS Identity
                       |
                       v
                IAM Evaluation
                       |
                       v
                SNS Topic Policy
                       |
                       v
               Explicit Deny Found
                       |
                       X
                  SNS Publish
                       |
                       v
                AuthorizationError
```

### Recovered Architecture

```text
               Order Application
                       |
                       v
                   AWS Identity
                       |
                       v
                IAM Evaluation
                       |
                       v
             Original Policy Restored
                       |
                       v
                  SNS Publish
                       |
                       v
               Publish Successful
                       |
                       v
                  MessageId
```

### AWS Components

| Component | Purpose |
|---|---|
| Amazon SNS | Hosts the topic and accepts publishing requests |
| SNS Topic | Destination for published messages |
| AWS IAM | Evaluates identity and resource permissions |
| SNS Topic Policy | Controls resource-based access |
| AWS STS | Identifies the calling AWS principal |
| AWS CLI | Executes administrative and publishing commands |
| Bash | Automates commands and evidence collection |
| jq | Parses and validates JSON |
| GitHub | Stores reproducible troubleshooting documentation |

---

## 05. Understanding Amazon SNS

Amazon SNS is a managed publish/subscribe messaging service.

### Main Components

**Topic:** A communication channel that receives messages from publishers.

**Publisher:** An application or service that sends messages to a topic.

**Subscription:** A configured connection between a topic and a destination.

**Subscriber:** The receiving endpoint, such as SQS, Lambda, or email.

### Basic Architecture

```text
                   Publisher
                       |
                       v
                   SNS Topic
                       |
          +------------+------------+
          |            |            |
          v            v            v
         SQS         Lambda        Email
```

### Important API Operations

| API | Purpose |
|---|---|
| CreateTopic | Creates an SNS topic |
| GetTopicAttributes | Retrieves topic configuration |
| SetTopicAttributes | Updates topic configuration |
| Publish | Publishes a message |
| Subscribe | Creates a subscription |
| ListSubscriptionsByTopic | Lists topic subscriptions |
| DeleteTopic | Deletes an SNS topic |

### Important Distinction

A successful Publish response means SNS accepted the message for publication.

It does not independently guarantee that every subscriber received or processed the message.

This lab tests publishing authorization only.

No subscriber is required.

---

## 06. Understanding IAM Authentication and Authorization

### Authentication

Authentication answers:

**Who is making the request?**

AWS authenticates the caller using the configured credentials.

Example:

```bash
aws sts get-caller-identity
```

### Authorization

Authorization answers:

**Is this identity permitted to perform the requested action?**

For this lab:

```text
Action   = sns:Publish

Resource = SNS Topic ARN
```

### IAM Authorization Components

AWS may evaluate multiple permission layers:

- Identity-based IAM policies.
- Resource-based policies.
- Permission boundaries.
- Session policies.
- Service control policies.
- VPC endpoint policies.

The applicable policies depend on the caller and access path.

### Explicit Deny

An applicable explicit deny takes precedence over allows.

Example:

```json
{
  "Effect": "Deny",
  "Action": "sns:Publish",
  "Resource": "*"
}
```

This denies SNS publishing wherever the statement applies.

### Implicit Deny

If no applicable permission allows the action, the action is denied by default.

### Critical Concept

```text
Allow + Applicable Explicit Deny = DENY
```

Adding another Allow statement will not override an applicable explicit deny.

---

## 07. Understanding SNS Topic Resource Policies

An SNS topic policy is a resource-based policy attached to the topic.

It can control which principals may perform supported SNS operations.

### Important Fields

| Field | Meaning |
|---|---|
| Version | IAM policy language version |
| Statement | Policy statements |
| Sid | Statement identifier |
| Effect | Allow or Deny |
| Principal | Identity or service to which the statement applies |
| Action | SNS operation |
| Resource | SNS topic ARN |
| Condition | Additional matching requirements |

### Example Allow

```json
{
  "Sid": "AllowPublish",
  "Effect": "Allow",
  "Principal": {
    "AWS": "arn:aws:iam::123456789012:root"
  },
  "Action": "sns:Publish",
  "Resource": "arn:aws:sns:us-east-1:123456789012:example-topic"
}
```

The ARNs are illustrative.

### Example Explicit Deny

```json
{
  "Sid": "DenyPublish",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "sns:Publish",
  "Resource": "arn:aws:sns:us-east-1:123456789012:example-topic"
}
```

### Production Consideration

Resource policies can affect multiple applications.

Never replace a production topic policy without understanding and preserving its existing access rules.

---

## 08. Prerequisites and Safety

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
sns:Publish
sns:ListTagsForResource
sns:DeleteTopic
```

These are relevant actions, not a complete IAM policy.

### Safety Requirements

- Use a dedicated SNS topic.
- Verify the AWS account.
- Use the intended AWS Region.
- Do not modify production topics.
- Save the original topic policy.
- Apply the explicit deny only to the lab topic.
- Do not modify existing IAM users or roles.
- Do not create real SMS or email notifications.
- Restore the original policy during remediation.
- Verify ownership before deletion.

### Project Tag

```text
Project = SNS-Troubleshooting-Lab01
```

### Important Safety Note

This lab modifies an SNS resource policy.

Only perform the fault injection when you have sufficient administrative access to restore the policy if needed.

---

## 09. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-sns-troubleshooting-labs

mkdir -p 01-sns-publish-accessdenied

cd 01-sns-publish-accessdenied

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

### Step 4 — Configure Environment Variables

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

export ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

export TOPIC_NAME="sns-lab01-orders"

export PROJECT_TAG="SNS-Troubleshooting-Lab01"

export TOPIC_ARN="arn:aws:sns:${AWS_REGION}:${ACCOUNT_ID}:${TOPIC_NAME}"
```

### Step 5 — Verify Environment

```bash
echo "$AWS_REGION"

echo "$ACCOUNT_ID"

echo "$TOPIC_NAME"

echo "$TOPIC_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# AWS troubleshooting evidence
evidence/

# Generated account-specific policies
faulty-topic-policy.json
publisher-iam-policy.json

# Local environment
lab01-resources.env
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

## 10. Verify AWS Identity and Existing Resources

### Step 1 — Verify Caller Identity

```bash
aws sts get-caller-identity \
  --output json
```

### Step 2 — Save Identity Evidence

```bash
aws sts get-caller-identity \
  > evidence/caller-identity.json
```

### Step 3 — Inspect Identity

```bash
jq '{
  Account,
  Arn
}' evidence/caller-identity.json
```

### Step 4 — Verify Topic Does Not Already Exist

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected for a new lab: a topic-not-found response.

### Production Finding

Before troubleshooting authorization, confirm that the application is using the correct account, Region, and resource ARN.

---

## 11. Create Amazon SNS Topic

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
  "TopicArn": "arn:aws:sns:us-east-1:123456789012:sns-lab01-orders"
}
```

The account number is illustrative.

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

### Step 4 — Verify Resource Tag

```bash
aws sns list-tags-for-resource \
  --resource-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 5 — Retrieve Topic Attributes

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-baseline.json
```

### Step 6 — Inspect Topic Configuration

```bash
jq '{
  TopicArn: .Attributes.TopicArn,
  Owner: .Attributes.Owner,
  SubscriptionsConfirmed: .Attributes.SubscriptionsConfirmed
}' evidence/topic-baseline.json
```

### Expected Result

The SNS topic exists, is owned by the expected account, and has the lab project tag.

---

## 12. Back Up the Original SNS Topic Policy

This is a mandatory safety step.

### Step 1 — Extract Original Policy

```bash
jq -r '.Attributes.Policy' \
  evidence/topic-baseline.json \
  > evidence/original-topic-policy.json
```

### Step 2 — Inspect Original Policy

```bash
jq . evidence/original-topic-policy.json
```

### Step 3 — Validate Policy Structure

```bash
jq -e '
  .Statement | type == "array"
' evidence/original-topic-policy.json
```

Expected:

```text
true
```

### Why This Matters

Fault injection should be reversible.

By preserving the original policy, the Cloud Engineer can restore the exact baseline rather than attempting to reconstruct permissions manually.

### Production Principle

**Always capture the current configuration before deliberately modifying authorization controls.**

---

## 13. Establish Healthy Publishing Baseline

### Step 1 — Publish ORD-1001

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "Lab01HealthyBaseline" \
  --message "ORD-1001 created successfully." \
  --region "$AWS_REGION" \
  > evidence/baseline-publish.json
```

### Step 2 — Inspect Publish Response

```bash
jq . evidence/baseline-publish.json
```

Expected structure:

```json
{
  "MessageId": "EXAMPLE-MESSAGE-ID"
}
```

### Step 3 — Verify MessageId

```bash
jq -e '.MessageId != null' \
  evidence/baseline-publish.json
```

Expected:

```text
true
```

### Baseline Findings

| Check | Result |
|---|---|
| SNS Topic | Exists |
| AWS Credentials | Valid |
| Publishing Permission | Allowed |
| Publish API | Successful |
| MessageId | Returned |
| Subscriptions | Not required |

### Important Limitation

The baseline verifies successful SNS publication.

It does not verify delivery to an external subscriber.

---

## 14. Fault Injection — Explicit Deny Policy

### Fault Description

We deliberately modify the SNS topic policy to deny publishing from principals belonging to the lab AWS account.

### Step 1 — Generate Faulty Policy

```bash
jq \
  --arg topic "$TOPIC_ARN" \
  --arg account "$ACCOUNT_ID" \
  '.Statement += [
    {
      "Sid": "Lab01ExplicitDenyPublish",
      "Effect": "Deny",
      "Principal": "*",
      "Action": "sns:Publish",
      "Resource": $topic,
      "Condition": {
        "StringEquals": {
          "aws:PrincipalAccount": $account
        }
      }
    }
  ]' \
  evidence/original-topic-policy.json \
  > faulty-topic-policy.json
```

### Step 2 — Inspect the Injected Statement

```bash
jq '
  .Statement[]
  | select(.Sid == "Lab01ExplicitDenyPublish")
' faulty-topic-policy.json
```

Expected structure:

```json
{
  "Sid": "Lab01ExplicitDenyPublish",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "sns:Publish",
  "Resource": "arn:aws:sns:us-east-1:123456789012:sns-lab01-orders",
  "Condition": {
    "StringEquals": {
      "aws:PrincipalAccount": "123456789012"
    }
  }
}
```

The ARNs and account number above are illustrative.

### Step 3 — Validate Fault Configuration

```bash
jq -e \
  --arg topic "$TOPIC_ARN" \
  --arg account "$ACCOUNT_ID" \
  '
  [.Statement[]
    | select(
        .Sid == "Lab01ExplicitDenyPublish"
        and .Effect == "Deny"
        and .Action == "sns:Publish"
        and .Resource == $topic
        and .Condition.StringEquals["aws:PrincipalAccount"] == $account
      )
  ]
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

### Step 5 — Retrieve Faulty Configuration

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-after-fault.json
```

### Step 6 — Verify Injected Deny

```bash
jq -r '.Attributes.Policy' \
  evidence/topic-after-fault.json |
jq '.Statement[]
    | select(.Sid == "Lab01ExplicitDenyPublish")'
```

### Fault Architecture

```text
AWS Identity
     |
     v
SNS Publish Request
     |
     v
SNS Topic Resource Policy
     |
     v
Lab01ExplicitDenyPublish
     |
     v
Explicit Deny
     |
     v
Authorization Failure
```

---

## 15. Reproduce SNS Publish AccessDenied

### Step 1 — Publish ORD-1002

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "Lab01FaultInjection" \
  --message "ORD-1002 created successfully." \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json \
  2> evidence/fault-error.log

STATUS=$?

echo "Publish exit status: $STATUS"
```

### Step 2 — Inspect the Error

```bash
cat evidence/fault-error.log
```

Expected error category:

```text
AuthorizationError
```

The exact message depends on the identity and applicable policy evaluation.

### Step 3 — Verify API Failure

```bash
test "$STATUS" -ne 0 && \
  echo "SUCCESS: SNS Publish failure reproduced."
```

### Step 4 — Inspect Authorization Details

```bash
grep -Ei \
  'AuthorizationError|AccessDenied|not authorized|explicit deny' \
  evidence/fault-error.log
```

### Expected Findings

| Component | Result |
|---|---|
| SNS Topic | Exists |
| AWS Identity | Authenticated |
| Correct Topic ARN | Yes |
| Previous Publish | Successful |
| Current Publish | Denied |
| Topic Policy | Explicit Deny |
| MessageId | Not returned for denied request |

### Fault Injection Result

The topic still exists and the caller's credentials remain valid.

However, the SNS publishing request is denied by the injected topic resource policy.

---

## 16. Investigate Authorization Failure

### Step 1 — Verify Caller Identity

```bash
aws sts get-caller-identity \
  --output json
```

### Step 2 — Verify SNS Topic

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --query 'Attributes.{TopicArn:TopicArn,Owner:Owner}' \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Active Topic Policy

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --query Attributes.Policy \
  --output text \
  --region "$AWS_REGION" |
jq .
```

### Step 4 — Search for Explicit Denies

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --query Attributes.Policy \
  --output text \
  --region "$AWS_REGION" |
jq '.Statement[]
    | select(.Effect == "Deny")'
```

### Step 5 — Inspect the Faulty Statement

```bash
jq '
  .Statement[]
  | select(.Sid == "Lab01ExplicitDenyPublish")
  | {
      Effect,
      Principal,
      Action,
      Resource,
      Condition
    }
' faulty-topic-policy.json
```

### Investigation Findings

| Investigation | Finding |
|---|---|
| Authentication | Successful |
| Topic ARN | Correct |
| Topic Exists | Yes |
| Baseline Publishing | Successful |
| Explicit Deny | Present |
| Denied Action | sns:Publish |
| Root Cause | Topic policy |

### Important Production Lesson

Do not immediately attach administrator permissions or grant `sns:*`.

Identify which policy is responsible for the denial.

---

## 17. Understand the Correct IAM Publishing Policy

A correctly scoped identity-based IAM policy may look like this:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowPublishToOrdersTopic",
      "Effect": "Allow",
      "Action": "sns:Publish",
      "Resource": "arn:aws:sns:us-east-1:123456789012:sns-lab01-orders"
    }
  ]
}
```

### Generate Account-Specific Example

```bash
jq -n --arg topic "$TOPIC_ARN" '{
  Version: "2012-10-17",
  Statement: [
    {
      Sid: "AllowPublishToOrdersTopic",
      Effect: "Allow",
      Action: "sns:Publish",
      Resource: $topic
    }
  ]
}' > publisher-iam-policy.json
```

### Why We Do Not Attach It

The healthy baseline already demonstrated that publishing was allowed.

Our simulated incident is caused by an explicit deny in the topic policy.

Attaching another Allow statement would not override that deny.

### Production Principle

Grant only the permissions necessary for the application.

Avoid wildcard permissions unless specifically required and justified.

---

## 18. Root Cause Analysis — Five Whys

### Primary Root Cause

An applicable explicit deny statement in the SNS topic policy prevented the AWS identity from publishing.

### Five Whys

**Why 1 — Why did Publish fail?**

AWS denied the sns:Publish action.

**Why 2 — Why was the action denied?**

The SNS topic resource policy contained an explicit deny.

**Why 3 — Why did the deny apply to the caller?**

The condition matched principals belonging to the lab AWS account.

**Why 4 — Why didn't existing permissions override the deny?**

AWS policy evaluation gives applicable explicit denies precedence over allows.

**Why 5 — How can this be prevented?**

Use least-privilege policies, infrastructure as code, policy reviews, and authorization validation after configuration changes.

### Root Cause Diagram

```text
SNS Topic Policy Modified
           |
           v
Explicit Deny Introduced
           |
           v
sns:Publish Blocked
           |
           v
Publish API Returns AuthorizationError
           |
           v
Application Cannot Publish Events
```

### Root Cause Classification

| Category | Finding |
|---|---|
| AWS Service | Amazon SNS |
| Failure Type | Authorization |
| Faulty Component | Topic resource policy |
| Authentication | Successful |
| Denied Operation | sns:Publish |
| Root Cause | Explicit deny |
| Remediation | Restore original topic policy |

---

## 19. Remediation — Restore Original Policy

### Objective

Remove the injected authorization restriction by restoring the original SNS topic policy.

### Step 1 — Verify Backup

```bash
jq -e '
  .Statement | type == "array"
' evidence/original-topic-policy.json
```

Expected:

```text
true
```

### Step 2 — Restore Original Policy

```bash
aws sns set-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --attribute-name Policy \
  --attribute-value file://evidence/original-topic-policy.json \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Restored Attributes

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-after-remediation.json
```

### Step 4 — Verify Deny Removed

```bash
jq -r '.Attributes.Policy' \
  evidence/topic-after-remediation.json |
jq -e '
  [.Statement[]
   | select(.Sid == "Lab01ExplicitDenyPublish")]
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

The original topic policy was restored, and the injected explicit deny is no longer present.

---

## 20. Verify Successful Publishing

### Step 1 — Publish ORD-1003

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "Lab01Recovery" \
  --message "ORD-1003 created successfully." \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 2 — Inspect Response

```bash
jq . evidence/recovery-publish.json
```

### Step 3 — Verify MessageId

```bash
jq -e '.MessageId != null' \
  evidence/recovery-publish.json
```

Expected:

```text
true
```

### Before-and-After Comparison

| Check | Baseline | Fault | Recovery |
|---|---|---|---|
| SNS Topic | Exists | Exists | Exists |
| AWS Credentials | Valid | Valid | Valid |
| Topic Policy | Original | Explicit Deny | Restored |
| Publish Operation | Successful | Denied | Successful |
| MessageId | Returned | Missing | Returned |
| Application Publishing | Working | Failed | Working |

### Recovery Result

SNS publishing works again after restoring the original topic resource policy.

---

## 21. Production Troubleshooting Decision Tree

```text
SNS Publish AccessDenied
          |
          v
Verify AWS Identity
          |
          v
Verify AWS Region
          |
          v
Verify Topic ARN
          |
          v
Inspect Error Message
          |
          v
Check IAM Identity Policy
          |
          v
Check SNS Topic Policy
          |
     +----+----+
     |         |
     v         v
Explicit    Missing Allow
  Deny          |
     |          v
     |      Review Identity
     |      Permissions
     v          |
Identify Deny   |
     |          |
     v          v
Correct Policy Safely
          |
          v
Repeat Publish
          |
          v
Verify MessageId
          |
          v
        Resolved
```

### Additional Checks

If the topic policy is not responsible, investigate:

- IAM permission boundaries.
- Session policies.
- AWS Organizations SCPs.
- VPC endpoint policies.
- Cross-account resource policies.
- Customer-managed KMS key permissions.
- Incorrect credentials.
- Incorrect AWS Region.

---

## 22. Cloud Security Engineering Considerations

### Least-Privilege IAM

Publishers should receive only the permissions needed for their intended SNS topics.

### Topic Policy Security

SNS topic policies must authorize intended applications without introducing unnecessary public or cross-account access.

### Explicit Deny Protection

An explicit deny may represent an intentional security boundary.

Never remove one from production without understanding its purpose.

### Policy Change Management

Topic policy modifications should be reviewed, version-controlled, and validated.

### KMS Encryption

SNS topics using customer-managed KMS keys may require additional authorization for encryption-related operations.

### AWS Credentials

Do not store AWS access keys in source code, README files, or public repositories.

### CloudTrail

Review relevant management events to investigate unexpected topic policy changes.

### Incident Evidence

Preserve authorization errors and policy configuration snapshots for root cause analysis.

### Security Principle

**The correct remediation for an authorization failure is to identify the specific permission problem and apply the smallest safe change, not to grant unrestricted permissions.**

---

## 23. Cost Management

### Potential Charges

| Resource | Cost Consideration |
|---|---|
| SNS Standard Topic | SNS request and delivery usage |
| Publish API | Applicable request charges |
| IAM | No separate standard IAM charge |
| AWS STS | No separate standard charge for this workflow |
| CloudWatch | Not required for this lab |

### Cost Controls

- Create only one SNS topic.
- Publish only a few test messages.
- Do not create SMS subscriptions.
- Do not create unnecessary email subscriptions.
- Do not repeatedly execute denied requests.
- Delete the topic after the lab.

### Important Note

This lab verifies SNS publishing rather than subscriber delivery.

No actual email, SMS, SQS, or Lambda subscription is created.

---

## 24. Save Lab Environment

### Step 1 — Save Resource Variables

```bash
cat > lab01-resources.env <<EOF
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export ACCOUNT_ID="$ACCOUNT_ID"
export TOPIC_NAME="$TOPIC_NAME"
export TOPIC_ARN="$TOPIC_ARN"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab01-resources.env
```

### Step 2 — Restore in Another Terminal

```bash
source lab01-resources.env
```

### Step 3 — Verify

```bash
echo "$TOPIC_ARN"
```

---

## 25. Cleanup AWS Resources

### Step 1 — Verify Topic Ownership

```bash
aws sns list-tags-for-resource \
  --resource-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Expected:

```text
Project = SNS-Troubleshooting-Lab01
```

### Step 2 — Verify Faulty Deny Was Removed

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --query Attributes.Policy \
  --output text \
  --region "$AWS_REGION" |
jq -e '
  [.Statement[]
   | select(.Sid == "Lab01ExplicitDenyPublish")]
  | length == 0
'
```

Expected:

```text
true
```

### Step 3 — Delete Topic

```bash
aws sns delete-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 4 — Verify Topic Deletion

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
| Injected Deny | Removed |
| Original Policy | Restored before deletion |
| Subscriptions | None created |
| IAM Users | Unchanged |
| IAM Roles | Unchanged |
| IAM Policies | No attachments created |
| Local Source Files | Retained |
| Local Evidence | Retained privately |

---

## 26. Incident Report

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-SNS-001 |
| AWS Service | Amazon SNS |
| Region | us-east-1 |
| Topic | sns-lab01-orders |
| Fault Type | Authorization failure |
| Failed Action | sns:Publish |
| Primary Symptom | AuthorizationError |
| Baseline Message | ORD-1001 |
| Fault Message | ORD-1002 |
| Recovery Message | ORD-1003 |
| Root Cause | Explicit deny in topic policy |
| Remediation | Restore original topic policy |
| Verification | Successful Publish response |
| Incident Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Created lab directory |
| Authentication | Verified AWS identity |
| Resource Creation | Created SNS topic |
| Backup | Saved original policy |
| Baseline | Published ORD-1001 |
| Fault Injection | Added explicit deny |
| Detection | ORD-1002 publishing failed |
| Investigation | Examined topic policy |
| Root Cause | Identified explicit deny |
| Remediation | Restored original policy |
| Verification | Published ORD-1003 |
| Cleanup | Deleted topic |

This timeline describes the simulated lab sequence rather than actual incident timestamps.

---

## 27. Interview Questions and Answers

**Q1. What is Amazon SNS?**

Amazon SNS is a managed publish/subscribe messaging service used to distribute messages and notifications.

**Q2. What IAM permission is required to publish to SNS?**

`sns:Publish` on the intended topic.

**Q3. Why might SNS Publish return AccessDenied?**

Possible reasons include missing identity permissions, resource policy restrictions, explicit denies, SCPs, or other applicable authorization controls.

**Q4. What is an SNS topic policy?**

A resource-based policy controlling access to an SNS topic.

**Q5. What is the difference between an identity-based policy and a resource-based policy?**

An identity-based policy attaches to an IAM identity. A resource-based policy attaches to an AWS resource and defines access to that resource.

**Q6. What is an explicit deny?**

A policy statement that explicitly prevents an operation when the statement applies.

**Q7. Does an Allow override an explicit deny?**

No. An applicable explicit deny takes precedence.

**Q8. What is an implicit deny?**

A denial resulting from the absence of an applicable Allow.

**Q9. How do you identify the AWS caller?**

Use `aws sts get-caller-identity`.

**Q10. How do you inspect an SNS topic policy?**

Use `aws sns get-topic-attributes` and inspect its Policy attribute.

**Q11. How do you modify an SNS topic policy?**

Use `aws sns set-topic-attributes` with the Policy attribute.

**Q12. Why should the original policy be backed up?**

To support safe restoration and avoid losing existing authorization statements.

**Q13. What does a successful Publish response prove?**

SNS accepted the publication. It does not guarantee successful subscriber delivery.

**Q14. Why shouldn't an engineer grant `sns:*` to fix an authorization error?**

It may introduce unnecessary access and still won't override an applicable explicit deny.

**Q15. Can AWS Organizations SCPs affect SNS publishing?**

Yes. Applicable SCP restrictions can prevent the operation.

**Q16. Can an SNS VPC endpoint policy restrict publishing?**

Yes, when requests use a VPC endpoint with an applicable endpoint policy.

**Q17. Can KMS encryption cause SNS publishing failures?**

Yes. Customer-managed KMS keys introduce additional authorization requirements.

**Q18. How would you distinguish an incorrect ARN from a permission error?**

Verify account, Region, resource existence, caller identity, and the actual AWS error.

**Q19. What is the safest remediation for an incorrectly configured topic policy?**

Identify the responsible statement, validate the intended access, and restore or narrowly correct the policy.

**Q20. How would you explain this lab in an interview?**

I created an Amazon SNS Standard topic and verified successful message publishing using AWS CLI.

I then intentionally introduced an explicit deny statement into the topic resource policy.

After the change, the SNS Publish API returned an authorization error.

I investigated the AWS caller identity, topic ARN, resource policy, and authorization behavior.

I identified the explicit deny as the root cause.

Next, I restored the original topic policy and verified successful publishing.

Finally, I reviewed IAM least privilege, resource policy security, and AWS resource cleanup.

This lab demonstrated SNS authorization troubleshooting, IAM policy evaluation, root cause analysis, and production-style remediation.

---

## 28. Repository Structure

```text
aws-sns-troubleshooting-labs/
│
├── README.md
├── .gitignore
│
├── 01-sns-publish-accessdenied/
│   ├── README.md
│   ├── .gitignore
│   ├── faulty-topic-policy.json
│   ├── publisher-iam-policy.json
│   ├── lab01-resources.env
│   │
│   └── evidence/
│       ├── caller-identity.json
│       ├── topic-created.json
│       ├── topic-baseline.json
│       ├── original-topic-policy.json
│       ├── baseline-publish.json
│       ├── topic-after-fault.json
│       ├── fault-publish.json
│       ├── fault-error.log
│       ├── topic-after-remediation.json
│       ├── restored-topic-policy.json
│       └── recovery-publish.json
│
├── 02-email-subscription-not-confirmed/
├── 03-sns-notification-not-delivered/
├── 04-sns-topic-policy-misconfiguration/
├── 05-sns-to-sqs-delivery-failure/
├── 06-sns-message-filter-misconfiguration/
├── 07-sns-to-lambda-invocation-failure/
└── 08-sns-delivery-status-investigation/
```

### Recommended Public GitHub Structure

```text
01-sns-publish-accessdenied/
├── README.md
└── .gitignore
```

The generated policies contain account-specific ARNs, so the local `.gitignore` excludes them by default.

The README contains the commands necessary to reproduce them.

### Recommended `.gitignore`

```gitignore
# Evidence
evidence/

# Generated AWS policies
faulty-topic-policy.json
publisher-iam-policy.json

# Local configuration
lab01-resources.env

# Environment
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

---

## 29. Lessons Learned and Skills Demonstrated

### Lessons Learned

This lab demonstrates how an incorrect SNS resource policy can prevent otherwise valid application publishing.

We created an SNS Standard topic and verified a healthy publishing baseline.

We then modified the topic policy to introduce an explicit deny.

The Publish API returned an authorization error even though AWS authentication succeeded and the topic remained available.

We investigated the caller identity, topic attributes, and policy statements to identify the root cause.

We restored the original topic policy and verified successful publishing.

Finally, we reviewed least-privilege IAM design, authorization policy evaluation, and resource cleanup.

### Skills Demonstrated

- Amazon SNS.
- SNS Publish API.
- SNS topic creation.
- SNS topic attributes.
- SNS topic resource policies.
- IAM authorization.
- Identity-based policies.
- Resource-based policies.
- Explicit deny.
- Implicit deny.
- AWS policy evaluation.
- AWS STS.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq.
- Controlled fault injection.
- Authorization troubleshooting.
- Configuration backup.
- Policy restoration.
- Root cause analysis.
- Cloud security engineering.
- AWS resource cleanup.

---

## 30. Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-SNS-001 |
| Scenario | SNS Publish AccessDenied |
| SNS Topic | sns-lab01-orders |
| AWS Region | us-east-1 |
| Baseline Publish | Successful |
| Fault Injection | Explicit Deny |
| Fault Publish | AuthorizationError |
| Root Cause | Topic resource policy |
| Remediation | Original policy restored |
| Recovery Publish | Successful |
| MessageId Verification | Passed |
| IAM Security Review | Covered |
| Cleanup | Topic deleted |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon SNS publishing failures often originate from authorization configuration rather than problems with the messaging service itself.

This lab demonstrates how to isolate an authorization failure, inspect the relevant resource policy, identify an explicit deny, and restore access without granting unnecessary permissions.

The same troubleshooting methodology applies to production AWS security incidents involving IAM identity policies, resource-based permissions, and authorization controls.

**Key Takeaway:** An applicable explicit deny overrides an Allow. Correct the specific authorization issue instead of granting broader permissions.

---

## Official AWS Documentation

- [Amazon SNS Developer Guide](https://docs.aws.amazon.com/sns/latest/dg/welcome.html)
- [SNS Identity-Based Policies](https://docs.aws.amazon.com/sns/latest/dg/sns-using-identity-based-policies.html)
- [SNS Policy Evaluation Logic](https://docs.aws.amazon.com/sns/latest/dg/sns-access-policy-language-evaluation-logic.html)
- [IAM Policy Evaluation Logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html)
- [AWS CLI — SNS Publish](https://docs.aws.amazon.com/cli/latest/reference/sns/publish.html)
- [AWS CLI — CreateTopic](https://docs.aws.amazon.com/cli/latest/reference/sns/create-topic.html)
- [AWS CLI — GetTopicAttributes](https://docs.aws.amazon.com/cli/latest/reference/sns/get-topic-attributes.html)
- [AWS CLI — SetTopicAttributes](https://docs.aws.amazon.com/cli/latest/reference/sns/set-topic-attributes.html)
- [AWS CLI — DeleteTopic](https://docs.aws.amazon.com/cli/latest/reference/sns/delete-topic.html)
- [Amazon SNS Pricing](https://aws.amazon.com/sns/pricing/)