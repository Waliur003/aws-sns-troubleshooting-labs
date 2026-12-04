# Lab 07 — Amazon SNS-to-Lambda Invocation Failure

**Production-Style AWS Cloud Engineering & Cloud Security Engineering Troubleshooting**

## Overview

This lab demonstrates how to troubleshoot an Amazon Simple Notification Service (SNS) notification that fails to invoke an AWS Lambda function because of a missing Lambda resource-based permission.

Amazon SNS is widely used to distribute events to AWS Lambda functions, Amazon SQS queues, email endpoints, and other subscribers.

In production environments, SNS-to-Lambda integrations support security alert processing, application event handling, automation, and serverless microservices.

A successful SNS Publish API response does not guarantee that a subscribed Lambda function was invoked.

Even when the SNS topic, subscription, and Lambda function are healthy, SNS cannot invoke the function unless the Lambda resource-based policy grants the required permission.

In this lab, we build a working SNS-to-Lambda integration and verify event processing in Amazon CloudWatch Logs.

We then deliberately remove the Lambda resource-based permission that authorizes Amazon SNS to invoke the function.

SNS continues accepting events, and the subscription remains active, but Lambda no longer processes the new notification.

We investigate the SNS subscription, Lambda function configuration, resource-based permissions, execution role, and CloudWatch evidence.

After identifying the root cause, we restore the correct permission, publish another notification, and verify successful processing.

The lab concludes with production monitoring, security considerations, incident analysis, and resource cleanup.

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
Create Lambda Execution Role
         |
         v
Develop Python Lambda Function
         |
         v
Deploy Lambda Function
         |
         v
Add SNS Invocation Permission
         |
         v
Create SNS-to-Lambda Subscription
         |
         v
Publish EVT-7001
         |
         v
Verify Lambda Processing
         |
         v
Remove SNS Invocation Permission
         |
         v
Publish EVT-7002
         |
         v
Invocation Not Authorized
         |
         v
Investigate Lambda Resource Policy
         |
         v
Identify Root Cause
         |
         v
Restore Invocation Permission
         |
         v
Publish EVT-7003
         |
         v
Verify Recovery in CloudWatch Logs
         |
         v
Security Review and Cleanup
```

**Primary Learning Outcome:** A confirmed SNS subscription does not guarantee Lambda invocation. The Lambda resource-based policy must authorize `sns.amazonaws.com` to perform `lambda:InvokeFunction`.

---

## 01. Incident Metadata

| Item | Configuration |
|---|---|
| Incident ID | INC-SNS-007 |
| Lab Name | SNS-to-Lambda Invocation Failure |
| Difficulty | Intermediate–Advanced |
| Primary Service | Amazon SNS |
| Destination Service | AWS Lambda |
| Supporting Services | IAM, STS, CloudWatch Logs, CloudWatch |
| AWS Region | `us-east-1` |
| Operating System | WSL2 Ubuntu |
| Tools | AWS CLI v2, Bash, jq, Python, ZIP |
| SNS Topic | `sns-lab07-security-events` |
| Lambda Function | `sns-lab07-event-processor` |
| Lambda Runtime | Python 3.12 |
| IAM Execution Role | `sns-lab07-lambda-execution-role` |
| Subscription Protocol | `lambda` |
| Required Permission | `lambda:InvokeFunction` |
| Service Principal | `sns.amazonaws.com` |
| Permission Statement | `AllowSNSLab07Invoke` |
| Baseline Event | EVT-7001 |
| Fault Event | EVT-7002 |
| Recovery Event | EVT-7003 |
| Fault Injection | Remove SNS invocation permission |
| Root Cause | Missing Lambda resource-based permission |
| Remediation | Restore SNS invoke permission |
| Verification | CloudWatch Logs show processed event |
| Project Tag | SNS-Troubleshooting-Lab07 |
| Cleanup | Delete SNS, Lambda, logs, and IAM role resources |

### Incident Classification

**Category:** Serverless Event-Driven Integration Failure

**Affected Component:** Lambda Resource-Based Policy

**Failure Type:** Service-to-Service Authorization Failure

**Business Impact:** Security events published to SNS are not processed by the subscribed Lambda function.

---

## 02. Learning Objectives

By completing this lab, engineers should understand:

1. Amazon SNS event delivery.
2. SNS-to-Lambda architecture.
3. AWS Lambda execution roles.
4. Lambda resource-based policies.
5. IAM trust policies.
6. AWS service principals.
7. `lambda:InvokeFunction`.
8. `sns.amazonaws.com`.
9. Source ARN restrictions.
10. Source account restrictions.
11. SNS subscription confirmation.
12. Lambda Python handlers.
13. SNS event payloads.
14. Lambda deployment packages.
15. AWS CLI deployment.
16. Lambda AddPermission API.
17. Lambda RemovePermission API.
18. Lambda GetPolicy API.
19. Lambda GetFunctionConfiguration API.
20. CloudWatch Logs investigation.
21. SNS delivery monitoring.
22. Lambda invocation metrics.
23. Lambda execution errors.
24. Controlled fault injection.
25. Root cause analysis.
26. Production remediation.
27. Event retry behavior.
28. Dead-letter queues.
29. Cloud security engineering.
30. AWS resource cleanup.

---

## 03. Production Incident Scenario

### Business Context

A company's cloud security monitoring platform uses Amazon SNS to distribute security events.

A Lambda function subscribes to the SNS topic and processes incoming notifications.

Example events include:

- Suspicious API activity.
- Unexpected infrastructure changes.
- Failed authentication patterns.
- Application security warnings.
- Cloud monitoring alerts.

### Expected Architecture

```text
Security Monitoring System
           |
           v
       SNS Topic
           |
           v
    SNS Subscription
           |
           v
 Lambda Resource Policy
           |
           v
   Invocation Authorized
           |
           v
      Lambda Function
           |
           v
    Security Event Logged
```

### Production Incident

A deployment modifies the Lambda function's resource-based policy.

The statement allowing SNS to invoke the function is removed.

The SNS topic and subscription remain available.

The Lambda execution role still permits writing logs.

However, SNS can no longer invoke the function.

### Symptoms

- SNS Publish returns a MessageId.
- SNS subscription remains confirmed.
- Lambda function remains Active.
- Lambda execution role remains valid.
- SNS invocation permission is absent.
- No new processing log appears for the fault event.
- Security-event processing is interrupted.

### Potential Business Impact

- Missing security-event processing.
- Delayed incident detection.
- Interrupted automated responses.
- Reduced monitoring visibility.
- Unprocessed application events.
- Operational disruptions.

### Incident Objective

Identify the missing invocation permission, restore least-privilege authorization, and verify that SNS can invoke the function again.

---

## 04. AWS Architecture

### Healthy Architecture

```text
                  Security Event Producer
                            |
                            v
                       SNS Publish
                            |
                            v
                        SNS Topic
                            |
                            v
                   Lambda Subscription
                            |
                            v
                   Lambda Resource Policy
                            |
                            v
                 sns.amazonaws.com Allowed
                            |
                            v
                      Lambda Function
                            |
                            v
                   CloudWatch Logs
                            |
                            v
                    EVT-7001 Processed
```

### Faulty Architecture

```text
                  Security Event Producer
                            |
                            v
                        SNS Topic
                            |
                            v
                   Active Subscription
                            |
                            v
                   Lambda Resource Policy
                            |
                            X
                  SNS Permission Removed
                            |
                            X
                     Lambda Invocation
                            |
                            v
                    Event Not Processed
```

### Recovered Architecture

```text
                       SNS Topic
                           |
                           v
                    SNS Subscription
                           |
                           v
                Invocation Permission Restored
                           |
                           v
                      Lambda Function
                           |
                           v
                     CloudWatch Logs
                           |
                           v
                    EVT-7003 Processed
```

### AWS Components

| Component | Purpose |
|---|---|
| SNS Topic | Receives published security events |
| SNS Subscription | Connects SNS to Lambda |
| Lambda Function | Processes notifications |
| Lambda Resource Policy | Authorizes SNS invocation |
| Lambda Execution Role | Grants permissions during function execution |
| IAM Trust Policy | Allows Lambda service to assume the role |
| CloudWatch Logs | Stores function execution evidence |
| CloudWatch Metrics | Measures SNS delivery and Lambda activity |
| AWS CLI | Configures and investigates resources |
| Python | Processes SNS events |
| Bash | Runs troubleshooting commands |
| jq | Inspects JSON and policies |

---

## 05. Understanding SNS-to-Lambda Integration

Amazon SNS can invoke Lambda functions when notifications are published to a subscribed topic.

### Message Flow

```text
Application
     |
     v
SNS Publish
     |
     v
SNS Topic
     |
     v
Lambda Subscription
     |
     v
Lambda Invocation Authorization
     |
     v
Lambda Execution
     |
     v
CloudWatch Logs
```

### Requirements

For successful SNS-to-Lambda processing:

1. The SNS topic must exist.
2. The Lambda function must exist.
3. The function must be active.
4. The SNS subscription must exist.
5. Lambda must authorize SNS invocation.
6. The function must be able to execute.
7. The execution role must have permissions for required downstream actions.
8. Application code must process the event successfully.

### Important Concept

SNS publication and Lambda invocation are separate operations.

A successful SNS Publish API response proves that SNS accepted the message.

It does not prove that Lambda processed the event.

---

## 06. Understanding Lambda Execution Roles

A Lambda execution role is an IAM role assumed by the Lambda service.

It determines what the function can access while executing.

### Example

```text
Lambda Function
      |
      v
Execution Role
      |
      v
CloudWatch Logs Permissions
      |
      v
Write Log Events
```

### Trust Policy

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

### Logging Permission

For this lab, the function uses the AWS-managed policy:

```text
AWSLambdaBasicExecutionRole
```

This policy supplies basic CloudWatch Logs permissions.

### Important Distinction

The execution role does not automatically authorize SNS to invoke the function.

That requires a separate Lambda resource-based permission.

---

## 07. Understanding Lambda Resource-Based Policies

Lambda resource-based policies control who or what can invoke a function.

For SNS integration, the permission must authorize the SNS service.

### Required Elements

| Field | Value |
|---|---|
| Principal | `sns.amazonaws.com` |
| Action | `lambda:InvokeFunction` |
| Resource | Lab 07 Lambda function |
| SourceArn | Lab 07 SNS topic ARN |
| SourceAccount | Lab AWS account |
| Effect | Allow |

### Example Permission

```json
{
  "Sid": "AllowSNSLab07Invoke",
  "Effect": "Allow",
  "Principal": {
    "Service": "sns.amazonaws.com"
  },
  "Action": "lambda:InvokeFunction",
  "Resource": "arn:aws:lambda:us-east-1:123456789012:function:sns-lab07-event-processor",
  "Condition": {
    "ArnLike": {
      "AWS:SourceArn": "arn:aws:sns:us-east-1:123456789012:sns-lab07-security-events"
    }
  }
}
```

The account number is illustrative. Actual Lambda policy conditions can also include the source account restriction.

### Security Purpose

The source restriction prevents the Lambda function from granting unrestricted SNS invocation.

---

## 08. Execution Role Versus Resource Policy

| Feature | Execution Role | Resource-Based Policy |
|---|---|---|
| Attached to | IAM role used by Lambda | Lambda function |
| Main purpose | Permissions during execution | Inbound invocation authorization |
| Service principal | `lambda.amazonaws.com` in trust policy | `sns.amazonaws.com` |
| Example action | CloudWatch Logs writes | `lambda:InvokeFunction` |
| Required for this lab | Yes | Yes |
| Fault injection target | No | Yes |

### Authorization Architecture

```text
SNS Service
    |
    v
Lambda Resource Policy
    |
    v
Invoke Function
    |
    v
Lambda Execution
    |
    v
Execution Role Permissions
    |
    v
CloudWatch Logs
```

### Key Lesson

A valid Lambda execution role cannot compensate for a missing SNS invocation permission.

---

## 09. Prerequisites and Safety

### Required Tools

- WSL2 Ubuntu.
- AWS CLI v2.
- Python 3.
- Bash.
- jq.
- ZIP utility.
- Valid AWS credentials.

### Relevant IAM Actions

```text
sts:GetCallerIdentity

iam:CreateRole
iam:GetRole
iam:PassRole
iam:AttachRolePolicy
iam:DetachRolePolicy
iam:DeleteRole
iam:ListRoleTags

sns:CreateTopic
sns:GetTopicAttributes
sns:Subscribe
sns:Unsubscribe
sns:ListSubscriptionsByTopic
sns:GetSubscriptionAttributes
sns:Publish
sns:ListTagsForResource
sns:DeleteTopic

lambda:CreateFunction
lambda:GetFunction
lambda:GetFunctionConfiguration
lambda:GetPolicy
lambda:AddPermission
lambda:RemovePermission
lambda:ListTags
lambda:DeleteFunction

logs:FilterLogEvents
logs:DescribeLogGroups
logs:DeleteLogGroup

cloudwatch:GetMetricStatistics
```

These are relevant actions, not a complete IAM policy.

### Safety Rules

- Use only dedicated Lab 07 resources.
- Verify AWS account and Region.
- Never remove permissions from production Lambda functions.
- Do not create IAM users or access keys.
- Use a dedicated IAM execution role.
- Tag all supported lab resources.
- Capture original resource policies.
- Use fabricated event payloads.
- Do not log sensitive information.
- Remove temporary resources after completion.

### Project Tag

```text
Project = SNS-Troubleshooting-Lab07
```

---

## 10. Prepare WSL2 Ubuntu

### Step 1 — Create Lab Directory

```bash
cd ~/aws-sns-troubleshooting-labs

mkdir -p 07-sns-to-lambda-invocation-failure

cd 07-sns-to-lambda-invocation-failure

mkdir -p evidence
```

### Step 2 — Verify Tools

```bash
aws --version
python3 --version
jq --version
zip -v | head -n 2
aws sts get-caller-identity
```

### Step 3 — Install Missing Packages

```bash
sudo apt update

sudo apt install -y jq zip
```

### Step 4 — Configure Variables

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

export ACCOUNT_ID=$(aws sts get-caller-identity \
  --query Account \
  --output text)

export TOPIC_NAME="sns-lab07-security-events"
export FUNCTION_NAME="sns-lab07-event-processor"
export ROLE_NAME="sns-lab07-lambda-execution-role"

export PROJECT_TAG="SNS-Troubleshooting-Lab07"

export TOPIC_ARN="arn:aws:sns:${AWS_REGION}:${ACCOUNT_ID}:${TOPIC_NAME}"

export FUNCTION_ARN="arn:aws:lambda:${AWS_REGION}:${ACCOUNT_ID}:function:${FUNCTION_NAME}"

export ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/${ROLE_NAME}"

export LOG_GROUP="/aws/lambda/${FUNCTION_NAME}"

export STATEMENT_ID="AllowSNSLab07Invoke"
```

### Step 5 — Verify Environment

```bash
echo "$AWS_REGION"
echo "$ACCOUNT_ID"
echo "$TOPIC_ARN"
echo "$FUNCTION_ARN"
echo "$ROLE_ARN"
```

### Step 6 — Create `.gitignore`

```bash
cat > .gitignore <<'EOF'
# AWS investigation evidence
evidence/

# Generated artifacts
lambda-function.zip
lab07-resources.env

# Environment variables
.env
.env.*

# Logs and sensitive files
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

### Check Lambda Function

```bash
aws lambda get-function \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION"
```

### Check IAM Role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME"
```

Expected for a new lab: resource-not-found responses.

If any resource already exists, verify ownership before proceeding.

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

### Step 4 — Save Baseline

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
  Confirmed: .Attributes.SubscriptionsConfirmed
}' evidence/topic-baseline.json
```

---

## 13. Create the Lambda Execution Role

### Step 1 — Create Trust Policy

Create `trust-policy.json`:

```bash
cat > trust-policy.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF
```

### Step 2 — Validate JSON

```bash
jq . trust-policy.json
```

### Step 3 — Create IAM Role

```bash
aws iam create-role \
  --role-name "$ROLE_NAME" \
  --assume-role-policy-document file://trust-policy.json \
  --tags "Key=Project,Value=$PROJECT_TAG" \
  > evidence/role-created.json
```

### Step 4 — Attach Basic Logging Policy

```bash
aws iam attach-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
```

### Step 5 — Verify Role

```bash
aws iam get-role \
  --role-name "$ROLE_NAME" \
  > evidence/role-details.json
```

### Step 6 — Inspect

```bash
jq '{
  RoleName: .Role.RoleName,
  Arn: .Role.Arn
}' evidence/role-details.json
```

### Role Propagation

IAM changes may take time to propagate.

If Lambda cannot assume the newly created execution role immediately, verify its trust policy and try the Lambda creation again after propagation.

---

## 14. Develop the Python Lambda Function

### Step 1 — Create `lambda_function.py`

```python
import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    processed = []

    for record in event.get("Records", []):
        sns = record.get("Sns", {})

        message_id = sns.get("MessageId")
        raw_message = sns.get("Message", "")

        try:
            payload = json.loads(raw_message)
        except (json.JSONDecodeError, TypeError):
            payload = {"raw_message": raw_message}

        event_id = payload.get("event_id", "UNKNOWN")

        logger.info(json.dumps({
            "status": "PROCESSED",
            "event_id": event_id,
            "sns_message_id": message_id,
            "request_id": context.aws_request_id
        }))

        processed.append(event_id)

    return {
        "statusCode": 200,
        "processed_events": processed
    }
```

### Code Explanation

**SNS Records:** The event object contains notifications delivered by SNS.

**Message Extraction:** `record["Sns"]["Message"]` contains the published message string.

**JSON Parsing:** The function converts the message to a Python dictionary.

**Event Identification:** The `event_id` identifies each test notification.

**Logging:** The function writes structured evidence to CloudWatch Logs.

**Return Value:** The handler returns the IDs it processed.

### Step 2 — Validate Python Syntax

```bash
python3 -m py_compile lambda_function.py
```

### Step 3 — Create Deployment ZIP

```bash
zip lambda-function.zip lambda_function.py
```

### Step 4 — Inspect ZIP

```bash
unzip -l lambda-function.zip
```

Expected file:

```text
lambda_function.py
```

No third-party libraries are required.

---

## 15. Deploy the Lambda Function

### Step 1 — Create Lambda

```bash
aws lambda create-function \
  --function-name "$FUNCTION_NAME" \
  --runtime python3.12 \
  --role "$ROLE_ARN" \
  --handler lambda_function.lambda_handler \
  --zip-file fileb://lambda-function.zip \
  --timeout 10 \
  --memory-size 128 \
  --tags "Project=$PROJECT_TAG" \
  --region "$AWS_REGION" \
  > evidence/function-created.json
```

### Step 2 — Verify Configuration

```bash
aws lambda get-function-configuration \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/function-baseline.json
```

### Step 3 — Inspect

```bash
jq '{
  FunctionName,
  FunctionArn,
  Runtime,
  Role,
  Handler,
  State,
  LastUpdateStatus
}' evidence/function-baseline.json
```

### Step 4 — Wait for Activation

```bash
aws lambda wait function-active-v2 \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION"
```

### Step 5 — Verify Active State

```bash
aws lambda get-function-configuration \
  --function-name "$FUNCTION_NAME" \
  --query '{State:State,LastUpdateStatus:LastUpdateStatus}' \
  --region "$AWS_REGION"
```

Expected:

```text
State = Active
```

---

## 16. Configure SNS Invocation Permission

### Step 1 — Add Permission

```bash
aws lambda add-permission \
  --function-name "$FUNCTION_NAME" \
  --statement-id "$STATEMENT_ID" \
  --action lambda:InvokeFunction \
  --principal sns.amazonaws.com \
  --source-arn "$TOPIC_ARN" \
  --source-account "$ACCOUNT_ID" \
  --region "$AWS_REGION" \
  > evidence/invoke-permission-created.json
```

### Step 2 — Retrieve Lambda Resource Policy

```bash
aws lambda get-policy \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/lambda-policy-baseline.json
```

### Step 3 — Inspect

```bash
jq -r '.Policy' \
  evidence/lambda-policy-baseline.json |
jq .
```

### Step 4 — Verify Required Statement

```bash
jq -r '.Policy' \
  evidence/lambda-policy-baseline.json |
jq -e \
  --arg sid "$STATEMENT_ID" \
  --arg topic "$TOPIC_ARN" '
  [
    .Statement[]
    | select(
        .Sid == $sid
        and .Effect == "Allow"
        and .Action == "lambda:InvokeFunction"
        and .Principal.Service == "sns.amazonaws.com"
        and .Condition.ArnLike["AWS:SourceArn"] == $topic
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

SNS can invoke the function only when the request meets the configured source restrictions.

The statement limits invocation to the designated topic.

---

## 17. Create the SNS-to-Lambda Subscription

### Step 1 — Subscribe Lambda

```bash
aws sns subscribe \
  --topic-arn "$TOPIC_ARN" \
  --protocol lambda \
  --notification-endpoint "$FUNCTION_ARN" \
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

### Step 4 — Validate

```bash
jq -e \
  --arg function "$FUNCTION_ARN" '
  [
    .Subscriptions[]
    | select(
        .Protocol == "lambda"
        and .Endpoint == $function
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

### Step 5 — Inspect Subscription Attributes

```bash
aws sns get-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscription-attributes.json
```

### Step 6 — Review

```bash
jq '{
  Protocol: .Attributes.Protocol,
  Endpoint: .Attributes.Endpoint,
  PendingConfirmation: .Attributes.PendingConfirmation
}' evidence/subscription-attributes.json
```

Expected:

```text
Protocol = lambda
PendingConfirmation = false
```

---

## 18. Establish Healthy Invocation Baseline

### Step 1 — Publish EVT-7001

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "SecurityEvent" \
  --message '{"event_id":"EVT-7001","severity":"LOW","status":"BASELINE"}' \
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

### Step 3 — Retrieve CloudWatch Logs

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --filter-pattern '"EVT-7001"' \
  --region "$AWS_REGION" \
  > evidence/baseline-logs.json
```

If the log group has not appeared yet, check the Lambda execution role's logging permissions and repeat the query after the function has executed.

### Step 4 — Inspect Processing Evidence

```bash
jq '.events[]?.message' \
  evidence/baseline-logs.json
```

Expected event content:

```json
{
  "status": "PROCESSED",
  "event_id": "EVT-7001",
  "sns_message_id": "EXAMPLE-MESSAGE-ID",
  "request_id": "EXAMPLE-REQUEST-ID"
}
```

### Step 5 — Verify Event Processing

```bash
jq -e '
  [
    .events[]?
    | .message
    | fromjson?
    | select(
        .status == "PROCESSED"
        and .event_id == "EVT-7001"
      )
  ]
  | length > 0
' evidence/baseline-logs.json
```

Expected:

```text
true
```

The query may initially return false if the log event has not arrived. Retrieve fresh logs before deciding the baseline failed.

### Healthy Baseline Findings

| Check | Expected Result |
|---|---|
| SNS Topic | Healthy |
| SNS Subscription | Confirmed |
| Lambda Function | Active |
| Execution Role | Valid |
| Lambda Resource Policy | SNS invocation allowed |
| SNS Publish | Successful |
| EVT-7001 | Processed |
| CloudWatch Logs | Processing evidence found |

**Do not inject the fault until the baseline event has been successfully processed.**

---

## 19. Fault Injection — Remove Lambda Invocation Permission

### Objective

Remove only the resource-based permission authorizing SNS invocation.

Keep the Lambda execution role and SNS subscription unchanged.

### Step 1 — Save Original Resource Policy

```bash
aws lambda get-policy \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/lambda-policy-before-fault.json
```

### Step 2 — Remove Permission

```bash
aws lambda remove-permission \
  --function-name "$FUNCTION_NAME" \
  --statement-id "$STATEMENT_ID" \
  --region "$AWS_REGION"
```

### Step 3 — Retrieve Policy State

```bash
aws lambda get-policy \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/lambda-policy-after-fault.json \
  2> evidence/lambda-policy-after-fault-error.log

POLICY_STATUS=$?

echo "Policy lookup exit status: $POLICY_STATUS"
```

### Step 4 — Inspect Result

```bash
cat evidence/lambda-policy-after-fault-error.log
```

If the removed statement was the function's only resource-based permission, GetPolicy may report that no policy exists.

That does not mean the Lambda function was deleted.

### Step 5 — Check Remaining Statements

```bash
if [[ "$POLICY_STATUS" -eq 0 ]]; then
  jq -r '.Policy' \
    evidence/lambda-policy-after-fault.json | jq .
fi
```

Verify that `AllowSNSLab07Invoke` no longer appears.

### Step 6 — Verify Lambda Still Exists

```bash
aws lambda get-function-configuration \
  --function-name "$FUNCTION_NAME" \
  --query '{FunctionName:FunctionName,State:State,Role:Role}' \
  --region "$AWS_REGION"
```

Expected:

```text
State = Active
```

### Step 7 — Verify SNS Subscription Still Exists

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-during-fault.json
```

```bash
jq -e \
  --arg function "$FUNCTION_ARN" '
  [
    .Subscriptions[]
    | select(
        .Protocol == "lambda"
        and .Endpoint == $function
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

### Fault Architecture

```text
Amazon SNS
     |
     v
Confirmed Lambda Subscription
     |
     v
Lambda Resource Policy
     |
     X
SNS Invocation Permission Missing
     |
     X
lambda:InvokeFunction
     |
     v
Event Not Processed
```

### Fault Finding

The SNS subscription and Lambda function remain available, but SNS no longer has the required invocation permission.

---

## 20. Reproduce SNS-to-Lambda Invocation Failure

### Step 1 — Record Fault Time

```bash
export FAULT_START=$(date -u '+%Y-%m-%dT%H:%M:%SZ')

printf '%s\n' "$FAULT_START" \
  > evidence/fault-start.txt
```

### Step 2 — Publish EVT-7002

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "SecurityEvent" \
  --message '{"event_id":"EVT-7002","severity":"HIGH","status":"FAULT"}' \
  --region "$AWS_REGION" \
  > evidence/fault-publish.json
```

### Step 3 — Verify SNS Accepted Message

```bash
jq -e '.MessageId != null' \
  evidence/fault-publish.json
```

Expected:

```text
true
```

### Step 4 — Query CloudWatch Logs

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --filter-pattern '"EVT-7002"' \
  --region "$AWS_REGION" \
  > evidence/fault-logs.json
```

### Step 5 — Inspect Logs

```bash
jq . evidence/fault-logs.json
```

### Step 6 — Verify No Processing Entry Was Observed

```bash
jq -e '
  [
    .events[]?
    | .message
    | fromjson?
    | select(.event_id == "EVT-7002")
  ]
  | length == 0
' evidence/fault-logs.json
```

Expected during the fault:

```text
true
```

### Evidence Limitation

An empty CloudWatch Logs query alone does not prove an authorization failure.

CloudWatch Logs can be delayed, and a function may have logging problems.

For this incident, the strongest evidence is:

1. A confirmed SNS subscription.
2. An active Lambda function.
3. A successful SNS Publish response.
4. The removed Lambda invocation permission.
5. No observed processing entry for the fault event.

### Fault Findings

| Component | Expected Result |
|---|---|
| SNS Topic | Healthy |
| SNS Publish | Successful |
| Subscription | Confirmed |
| Lambda Function | Active |
| Execution Role | Unchanged |
| Lambda Resource Permission | Missing |
| EVT-7002 | No processing entry observed |
| Root Cause | Lambda resource policy |

---

## 21. Investigate the Root Cause

### Step 1 — Verify SNS Topic

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/topic-during-fault.json
```

### Step 2 — Verify Subscription

```bash
aws sns get-subscription-attributes \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscription-during-fault.json
```

### Step 3 — Inspect Subscription

```bash
jq '{
  TopicArn: .Attributes.TopicArn,
  Protocol: .Attributes.Protocol,
  Endpoint: .Attributes.Endpoint,
  PendingConfirmation: .Attributes.PendingConfirmation
}' evidence/subscription-during-fault.json
```

### Step 4 — Verify Lambda Configuration

```bash
aws lambda get-function-configuration \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/function-during-fault.json
```

### Step 5 — Inspect Function

```bash
jq '{
  FunctionName,
  FunctionArn,
  Runtime,
  Handler,
  Role,
  State
}' evidence/function-during-fault.json
```

### Step 6 — Inspect Original Invocation Permission

```bash
jq -r '.Policy' \
  evidence/lambda-policy-before-fault.json |
jq '.Statement[]'
```

### Step 7 — Compare Authorization States

| Component | Before Fault | During Fault |
|---|---|---|
| SNS Topic | Healthy | Healthy |
| SNS Subscription | Confirmed | Confirmed |
| Lambda Function | Active | Active |
| Execution Role | Valid | Valid |
| Resource Policy | SNS allowed | SNS statement removed |
| SNS Publish | Successful | Successful |
| Lambda Processing | Observed | Not observed |

### Investigation Conclusion

The SNS topic is not broken.

The Lambda function is not deleted.

The subscription is still configured.

The execution role continues providing logging permissions.

**The missing Lambda resource-based invocation statement is the root cause.**

---

## 22. Root Cause Analysis — Five Whys

### Primary Root Cause

The Lambda function's resource-based permission allowing Amazon SNS to invoke the function was removed.

### Five Whys

**Why 1 — Why wasn't EVT-7002 processed?**

The SNS notification did not result in an authorized Lambda invocation.

**Why 2 — Why wasn't the invocation authorized?**

The Lambda resource-based policy no longer contained the SNS invocation permission.

**Why 3 — Why does SNS require the permission?**

Lambda requires authorization before an AWS service can invoke the function.

**Why 4 — Why didn't the execution role fix the problem?**

The execution role controls permissions used while Lambda runs, not the inbound SNS invocation permission.

**Why 5 — How could this be prevented?**

Manage invocation permissions through infrastructure as code, require change reviews, and test event processing after deployment.

### Root Cause Diagram

```text
Lambda Resource Policy Modified
             |
             v
SNS Permission Removed
             |
             v
SNS Publishes Notification
             |
             v
Lambda Invocation Authorization Fails
             |
             v
Function Does Not Process Event
             |
             v
Security Event Processing Interrupted
```

### Root Cause Classification

| Category | Finding |
|---|---|
| Integration | SNS-to-Lambda |
| Failure Type | Service invocation authorization |
| Faulty Resource | Lambda function policy |
| Missing Permission | lambda:InvokeFunction |
| Missing Principal | sns.amazonaws.com |
| SNS Publishing | Healthy |
| Lambda Execution Role | Healthy |
| Remediation | Restore invoke permission |

---

## 23. Remediation — Restore SNS Invoke Permission

### Step 1 — Restore Permission

```bash
aws lambda add-permission \
  --function-name "$FUNCTION_NAME" \
  --statement-id "$STATEMENT_ID" \
  --action lambda:InvokeFunction \
  --principal sns.amazonaws.com \
  --source-arn "$TOPIC_ARN" \
  --source-account "$ACCOUNT_ID" \
  --region "$AWS_REGION" \
  > evidence/invoke-permission-restored.json
```

### Step 2 — Retrieve Resource Policy

```bash
aws lambda get-policy \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION" \
  > evidence/lambda-policy-restored.json
```

### Step 3 — Inspect Policy

```bash
jq -r '.Policy' \
  evidence/lambda-policy-restored.json |
jq .
```

### Step 4 — Validate Required Permission

```bash
jq -r '.Policy' \
  evidence/lambda-policy-restored.json |
jq -e \
  --arg sid "$STATEMENT_ID" \
  --arg topic "$TOPIC_ARN" '
  [
    .Statement[]
    | select(
        .Sid == $sid
        and .Effect == "Allow"
        and .Action == "lambda:InvokeFunction"
        and .Principal.Service == "sns.amazonaws.com"
        and .Condition.ArnLike["AWS:SourceArn"] == $topic
      )
  ]
  | length == 1
'
```

Expected:

```text
true
```

### Step 5 — Verify Source Account Restriction

```bash
jq -r '.Policy' \
  evidence/lambda-policy-restored.json |
jq --arg sid "$STATEMENT_ID" '
  .Statement[]
  | select(.Sid == $sid)
  | .Condition
'
```

Review the generated source-account condition and confirm it references the intended AWS account.

### Remediation Finding

SNS again has permission to invoke the function from the specific topic.

No broad Lambda invocation permissions were introduced.

---

## 24. Recovery Verification — Publish EVT-7003

### Step 1 — Verify Subscription

```bash
aws sns list-subscriptions-by-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION" \
  > evidence/subscriptions-recovered.json
```

### Step 2 — Publish Recovery Event

```bash
aws sns publish \
  --topic-arn "$TOPIC_ARN" \
  --subject "SecurityEvent" \
  --message '{"event_id":"EVT-7003","severity":"LOW","status":"RECOVERY"}' \
  --region "$AWS_REGION" \
  > evidence/recovery-publish.json
```

### Step 3 — Verify Publish

```bash
jq -e '.MessageId != null' \
  evidence/recovery-publish.json
```

Expected:

```text
true
```

### Step 4 — Search CloudWatch Logs

```bash
aws logs filter-log-events \
  --log-group-name "$LOG_GROUP" \
  --filter-pattern '"EVT-7003"' \
  --region "$AWS_REGION" \
  > evidence/recovery-logs.json
```

### Step 5 — Inspect Event

```bash
jq '.events[]?.message' \
  evidence/recovery-logs.json
```

Expected structured log content:

```json
{
  "status": "PROCESSED",
  "event_id": "EVT-7003",
  "sns_message_id": "EXAMPLE-MESSAGE-ID",
  "request_id": "EXAMPLE-REQUEST-ID"
}
```

### Step 6 — Validate Processing

```bash
jq -e '
  [
    .events[]?
    | .message
    | fromjson?
    | select(
        .status == "PROCESSED"
        and .event_id == "EVT-7003"
      )
  ]
  | length > 0
' evidence/recovery-logs.json
```

Expected:

```text
true
```

If the event is not yet in the logs, retrieve fresh log events and verify the Lambda function's execution and logging state before concluding recovery failed.

### Before-and-After Comparison

| Check | Baseline | Fault | Recovery |
|---|---|---|---|
| SNS Topic | Healthy | Healthy | Healthy |
| Subscription | Confirmed | Confirmed | Confirmed |
| Lambda Function | Active | Active | Active |
| Execution Role | Valid | Valid | Valid |
| Invoke Permission | Present | Missing | Restored |
| SNS Publish | Successful | Successful | Successful |
| Event | EVT-7001 | EVT-7002 | EVT-7003 |
| Processing Evidence | Found | Not observed | Found |

### Retry Consideration

Restoring the permission does not guarantee that EVT-7002 is replayed.

Amazon SNS differentiates between client-side and server-side delivery failures. Client-side authorization failures can cause a notification to be discarded unless an appropriate subscription dead-letter queue is configured.

Use a fresh recovery event to verify restored authorization.

For important events, retain a durable recovery source and design consumers to handle duplicates safely.

---

## 25. CloudWatch Metrics Investigation

### Relevant Metrics

| Namespace | Metric | Purpose |
|---|---|---|
| AWS/SNS | NumberOfMessagesPublished | SNS accepted publications |
| AWS/SNS | NumberOfNotificationsDelivered | SNS delivered notifications |
| AWS/SNS | NumberOfNotificationsFailed | SNS delivery failures |
| AWS/Lambda | Invocations | Lambda executions initiated |
| AWS/Lambda | Errors | Lambda execution errors |

### Step 1 — Configure Time Window

```bash
export START_TIME=$(date -u -d '60 minutes ago' \
  '+%Y-%m-%dT%H:%M:%SZ')

export END_TIME=$(date -u \
  '+%Y-%m-%dT%H:%M:%SZ')
```

### Step 2 — Query SNS Deliveries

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
  > evidence/sns-deliveries.json
```

### Step 3 — Query SNS Failures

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
  > evidence/sns-delivery-failures.json
```

### Step 4 — Query Lambda Invocations

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Invocations \
  --dimensions Name=FunctionName,Value="$FUNCTION_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/lambda-invocations.json
```

### Step 5 — Query Lambda Errors

```bash
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Errors \
  --dimensions Name=FunctionName,Value="$FUNCTION_NAME" \
  --start-time "$START_TIME" \
  --end-time "$END_TIME" \
  --period 60 \
  --statistics Sum \
  --region "$AWS_REGION" \
  > evidence/lambda-errors.json
```

### Step 6 — Inspect Metrics

```bash
jq . evidence/sns-deliveries.json

jq . evidence/sns-delivery-failures.json

jq . evidence/lambda-invocations.json

jq . evidence/lambda-errors.json
```

### Interpretation

A successful SNS Publish can occur without a corresponding Lambda invocation.

If an invocation is denied before Lambda execution, the function does not necessarily produce an execution error or application log.

SNS delivery metrics and the Lambda resource policy are therefore important investigation evidence.

CloudWatch metrics can arrive with a delay.

For detailed SNS endpoint-delivery evidence, use delivery status logging where supported.

---

## 26. Cloud Security Engineering Considerations

### Least Privilege

Grant SNS only the invocation permission required for the designated Lambda function.

### Source Restrictions

Restrict the permission to the intended SNS topic ARN.

### Source Account

When appropriate, restrict invocation to the expected AWS account.

### Execution Role Separation

Keep Lambda's execution permissions separate from resource-based invocation authorization.

### Change Management

Protect Lambda permission changes through reviewed infrastructure deployments.

### Monitoring

Use SNS delivery metrics, Lambda metrics, CloudWatch Logs, and relevant CloudTrail management events together.

### Security Alert Reliability

Critical security-event processing should not depend on an untested SNS-to-Lambda integration.

### Event Recovery

Consider SNS subscription dead-letter queues for undeliverable notifications.

### Sensitive Data

Avoid writing secrets or confidential payloads into CloudWatch Logs.

### Idempotency

Use stable event IDs to handle duplicate or replayed messages safely.

### Security Principle

**The Lambda execution role authorizes actions during function execution. The Lambda resource-based policy authorizes SNS to invoke the function. Both serve different security purposes.**

---

## 27. Production Prevention, Cost Management, and Troubleshooting

### Prevention Strategies

**Infrastructure as Code:** Manage SNS topics, Lambda permissions, execution roles, and subscriptions using Terraform or CloudFormation.

**Deployment Testing:** Publish an event and verify the processing result after permission changes.

**Permission Monitoring:** Review unexpected Lambda AddPermission and RemovePermission activity.

**Source Restrictions:** Avoid allowing unrestricted SNS invocation.

**Incident Detection:** Monitor SNS failures and unexpected decreases in Lambda invocations.

**DLQ Configuration:** Use subscription dead-letter queues where undelivered events must be preserved.

**Recovery Testing:** Verify new events after remediation.

### Production Troubleshooting Decision Tree

```text
SNS-to-Lambda Event Missing
             |
             v
       Check SNS Publish
             |
             v
       Check Subscription
             |
             v
       Lambda Function Active?
          /          \
        No            Yes
        |              |
        v              v
   Fix Function    Check Lambda Policy
                       |
                       v
                SNS Invoke Permission?
                    /       \
                  No         Yes
                  |           |
                  v           v
             Add Permission  Check Filters
                  |           |
                  |           v
                  |      Check Function Logs
                  |           |
                  +-----+-----+
                        |
                        v
                  Publish Test
                        |
                        v
                 Verify Processing
```

### Cost Considerations

| Resource | Billing Consideration |
|---|---|
| SNS Topic | Publish and delivery requests |
| Lambda Function | Requests and compute duration |
| CloudWatch Logs | Log ingestion and storage |
| IAM Role | No separate standard IAM charge |

This lab uses small test events and a low-memory Lambda function.

Avoid unnecessary repeated publishing and remove resources after testing.

---

## 28. Save Environment and Cleanup

### Step 1 — Save Variables

```bash
cat > lab07-resources.env <<EOF
export AWS_REGION="$AWS_REGION"
export AWS_DEFAULT_REGION="$AWS_REGION"
export ACCOUNT_ID="$ACCOUNT_ID"
export TOPIC_NAME="$TOPIC_NAME"
export TOPIC_ARN="$TOPIC_ARN"
export FUNCTION_NAME="$FUNCTION_NAME"
export FUNCTION_ARN="$FUNCTION_ARN"
export ROLE_NAME="$ROLE_NAME"
export ROLE_ARN="$ROLE_ARN"
export LOG_GROUP="$LOG_GROUP"
export SUBSCRIPTION_ARN="$SUBSCRIPTION_ARN"
export STATEMENT_ID="$STATEMENT_ID"
export PROJECT_TAG="$PROJECT_TAG"
EOF

chmod 600 lab07-resources.env
```

### Step 2 — Restore Later

```bash
source lab07-resources.env
```

### Step 3 — Verify SNS Topic Tag

```bash
aws sns list-tags-for-resource \
  --resource-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 4 — Verify Lambda Tag

```bash
aws lambda list-tags \
  --resource "$FUNCTION_ARN" \
  --region "$AWS_REGION"
```

### Step 5 — Verify IAM Role Tag

```bash
aws iam list-role-tags \
  --role-name "$ROLE_NAME"
```

Confirm that the resources belong to:

```text
SNS-Troubleshooting-Lab07
```

### Step 6 — Remove SNS Subscription

```bash
aws sns unsubscribe \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION"
```

### Step 7 — Remove Lambda Invocation Permission

```bash
aws lambda remove-permission \
  --function-name "$FUNCTION_NAME" \
  --statement-id "$STATEMENT_ID" \
  --region "$AWS_REGION"
```

### Step 8 — Delete SNS Topic

```bash
aws sns delete-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

### Step 9 — Delete Lambda Function

```bash
aws lambda delete-function \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION"
```

### Step 10 — Delete Dedicated CloudWatch Logs Group

```bash
aws logs delete-log-group \
  --log-group-name "$LOG_GROUP" \
  --region "$AWS_REGION"
```

If the log group doesn't exist, no deletion is necessary.

### Step 11 — Detach AWS-Managed IAM Policy

```bash
aws iam detach-role-policy \
  --role-name "$ROLE_NAME" \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
```

### Step 12 — Delete IAM Role

```bash
aws iam delete-role \
  --role-name "$ROLE_NAME"
```

### Step 13 — Verify Cleanup

```bash
aws sns get-topic-attributes \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

```bash
aws lambda get-function \
  --function-name "$FUNCTION_NAME" \
  --region "$AWS_REGION"
```

```bash
aws iam get-role \
  --role-name "$ROLE_NAME"
```

Expected: resource-not-found responses after deletion completes.

### Cleanup Summary

| Resource | Expected Final State |
|---|---|
| SNS Topic | Deleted |
| SNS Subscription | Removed |
| Lambda Function | Deleted |
| Lambda Invocation Permission | Removed |
| CloudWatch Logs Group | Deleted |
| IAM Execution Role | Deleted |
| IAM Managed Policy Attachment | Detached |
| Local Evidence | Retained privately |

---

## 29. Incident Report and Interview Preparation

### Incident Summary

| Field | Value |
|---|---|
| Incident ID | INC-SNS-007 |
| AWS Services | SNS, Lambda |
| Region | us-east-1 |
| SNS Topic | sns-lab07-security-events |
| Lambda Function | sns-lab07-event-processor |
| Fault Type | Invocation authorization |
| Missing Action | lambda:InvokeFunction |
| Missing Principal | sns.amazonaws.com |
| Baseline Event | EVT-7001 |
| Fault Event | EVT-7002 |
| Recovery Event | EVT-7003 |
| Root Cause | Missing resource-based permission |
| Remediation | Restore Lambda permission |
| Verification | CloudWatch processing logs |
| Incident Status | Resolved upon successful verification |

### Simulated Incident Timeline

| Stage | Activity |
|---|---|
| Preparation | Configured WSL2 and AWS CLI |
| SNS Setup | Created topic |
| IAM Setup | Created execution role |
| Lambda Setup | Deployed Python function |
| Authorization | Added SNS invoke permission |
| Integration | Created Lambda subscription |
| Baseline | Processed EVT-7001 |
| Fault Injection | Removed permission |
| Detection | EVT-7002 not processed |
| Investigation | Inspected Lambda resource policy |
| Root Cause | Missing invoke permission |
| Remediation | Restored permission |
| Recovery | Processed EVT-7003 |
| Monitoring | Reviewed SNS and Lambda metrics |
| Cleanup | Removed temporary resources |

This is a simulated incident workflow, not measured production timestamps.

### Interview Questions and Answers

**Q1. How does SNS invoke Lambda?**

SNS sends notifications to a subscribed Lambda function through the Lambda invocation service.

**Q2. What permission is required?**

`lambda:InvokeFunction`.

**Q3. What is the SNS service principal?**

`sns.amazonaws.com`.

**Q4. Where is the SNS invocation permission configured?**

In the Lambda function's resource-based policy.

**Q5. What is the Lambda execution role?**

An IAM role that provides the function with permissions while it executes.

**Q6. Can the execution role alone authorize SNS invocation?**

No.

**Q7. What does SourceArn accomplish?**

It restricts service invocation permission to the intended SNS topic.

**Q8. How do you add SNS invoke permission?**

Use the Lambda AddPermission API or AWS CLI.

**Q9. How do you remove a permission?**

Use Lambda RemovePermission.

**Q10. How do you inspect Lambda's resource policy?**

Use Lambda GetPolicy.

**Q11. Why can SNS Publish succeed while Lambda does not execute?**

SNS publication and Lambda invocation are separate operations with different authorization checks.

**Q12. What happens when the invocation permission is removed?**

SNS can no longer successfully invoke the function through that permission.

**Q13. Does this necessarily produce a Lambda runtime error?**

No. The invocation can be denied before the function starts.

**Q14. How do you verify successful Lambda processing?**

Inspect CloudWatch Logs for a uniquely identified test event, together with relevant metrics.

**Q15. Why is a confirmed SNS subscription insufficient?**

The destination Lambda function must independently authorize SNS invocation.

**Q16. What happens if the Lambda function is deleted?**

The subscription may remain configured, but the destination no longer exists.

**Q17. How can SNS delivery failures be monitored?**

Use SNS CloudWatch metrics and delivery status logging where supported.

**Q18. Why use an SNS subscription DLQ?**

To retain notifications that SNS cannot deliver after applicable delivery attempts.

**Q19. How can infrastructure as code prevent the incident?**

By defining invocation permissions and subscriptions in reviewed, repeatable deployments.

**Q20. How would you explain this lab in an interview?**

I created a working Amazon SNS-to-Lambda integration using AWS CLI and Python.

I created a dedicated Lambda execution role and added a resource-based permission allowing SNS to invoke the function.

I verified healthy processing by publishing EVT-7001 and checking CloudWatch Logs.

Next, I deliberately removed the SNS invocation permission while keeping the topic, subscription, execution role, and function operational.

SNS continued accepting messages, but the function did not process EVT-7002 during the fault.

I investigated the Lambda resource policy and identified the missing `lambda:InvokeFunction` permission as the root cause.

I restored the permission using the SNS service principal and the designated topic ARN.

Finally, I published EVT-7003 and verified successful processing through CloudWatch Logs.

This lab demonstrated service-to-service authorization troubleshooting, Lambda permissions, root cause analysis, and production-style remediation.

---

## 30. Repository Structure, Lessons Learned, and Final Outcome

### Repository Structure

```text
aws-sns-troubleshooting-labs/
│
├── README.md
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
│   ├── README.md
│   ├── .gitignore
│   ├── lambda_function.py
│   ├── trust-policy.json
│   ├── lambda-function.zip
│   ├── lab07-resources.env
│   │
│   └── evidence/
│       ├── topic-created.json
│       ├── topic-baseline.json
│       ├── role-created.json
│       ├── role-details.json
│       ├── function-created.json
│       ├── function-baseline.json
│       ├── invoke-permission-created.json
│       ├── lambda-policy-baseline.json
│       ├── subscription-created.json
│       ├── subscriptions-baseline.json
│       ├── subscription-attributes.json
│       ├── baseline-publish.json
│       ├── baseline-logs.json
│       ├── lambda-policy-before-fault.json
│       ├── lambda-policy-after-fault.json
│       ├── lambda-policy-after-fault-error.log
│       ├── subscriptions-during-fault.json
│       ├── fault-start.txt
│       ├── fault-publish.json
│       ├── fault-logs.json
│       ├── topic-during-fault.json
│       ├── subscription-during-fault.json
│       ├── function-during-fault.json
│       ├── invoke-permission-restored.json
│       ├── lambda-policy-restored.json
│       ├── subscriptions-recovered.json
│       ├── recovery-publish.json
│       ├── recovery-logs.json
│       ├── sns-delivery-failures.json
│       ├── sns-deliveries.json
│       ├── lambda-invocations.json
│       └── lambda-errors.json
│
└── 08-sns-delivery-status-investigation/
```

### Recommended Public GitHub Structure

```text
07-sns-to-lambda-invocation-failure/
├── README.md
├── .gitignore
├── lambda_function.py
└── trust-policy.json
```

The ZIP file, local environment variables, and private AWS evidence are excluded from Git.

### Recommended `.gitignore`

```gitignore
# AWS evidence
evidence/

# Generated deployment artifacts
lambda-function.zip
lab07-resources.env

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
```

### Skills Demonstrated

- Amazon SNS.
- AWS Lambda.
- SNS-to-Lambda subscriptions.
- Lambda execution roles.
- Lambda resource-based policies.
- IAM trust policies.
- `lambda:InvokeFunction`.
- SNS service principals.
- SourceArn restrictions.
- SourceAccount restrictions.
- Lambda AddPermission.
- Lambda RemovePermission.
- Lambda GetPolicy.
- SNS Publish.
- SNS Subscribe.
- Python Lambda handlers.
- SNS event processing.
- CloudWatch Logs.
- CloudWatch metrics.
- AWS CLI v2.
- WSL2 Ubuntu.
- Linux Bash.
- jq.
- Controlled fault injection.
- Authorization troubleshooting.
- Root cause analysis.
- Least-privilege remediation.
- Cloud security engineering.
- AWS cleanup.

### Lessons Learned

This lab demonstrates how SNS publishing and Lambda invocation authorization operate independently.

We built a working SNS-to-Lambda integration and verified successful processing of EVT-7001.

We then deliberately removed the Lambda resource-based permission allowing SNS invocation.

The SNS topic, subscription, Lambda function, and execution role remained healthy.

However, the function did not process the new fault-test event.

We investigated the Lambda resource policy and identified the missing permission as the root cause.

We restored the permission and verified successful processing of EVT-7003.

Finally, we reviewed monitoring, retry behavior, security controls, and resource cleanup.

### Final Outcome

| Item | Expected Result |
|---|---|
| Incident ID | INC-SNS-007 |
| Scenario | SNS-to-Lambda Invocation Failure |
| SNS Topic | sns-lab07-security-events |
| Lambda Function | sns-lab07-event-processor |
| Region | us-east-1 |
| Baseline Event | EVT-7001 |
| Baseline Processing | Successful |
| Fault Injection | Remove invoke permission |
| Fault Event | EVT-7002 |
| Fault Observation | No processing log observed |
| Root Cause | Lambda resource policy |
| Missing Action | lambda:InvokeFunction |
| Remediation | Restore SNS permission |
| Recovery Event | EVT-7003 |
| Recovery Processing | Verified |
| Security Review | Covered |
| Monitoring | Investigated |
| Cleanup | Temporary resources removed |
| Incident Status | Resolved upon successful verification |

### Final Conclusion

Amazon SNS-to-Lambda integration requires a healthy SNS subscription and correct Lambda invocation authorization.

A valid Lambda execution role does not automatically allow external AWS services to invoke the function.

Cloud Engineers and Cloud Security Engineers must understand the difference between execution permissions and resource-based invocation permissions.

This lab demonstrates how to reproduce an SNS-to-Lambda invocation failure, investigate the missing resource-based policy statement, restore least-privilege authorization, and verify successful event processing.

**Key Takeaway:** A confirmed SNS subscription and successful SNS Publish response do not guarantee Lambda execution. The Lambda function must explicitly authorize SNS invocation through its resource-based policy.

---

## Official AWS Documentation

- [AWS Lambda — Invoking Lambda with Amazon SNS](https://docs.aws.amazon.com/lambda/latest/dg/with-sns.html)
- [AWS Lambda SNS Tutorial](https://docs.aws.amazon.com/lambda/latest/dg/with-sns-example.html)
- [Lambda Resource-Based Policies](https://docs.aws.amazon.com/lambda/latest/dg/access-control-resource-based.html)
- [AWS CLI — Lambda AddPermission](https://docs.aws.amazon.com/cli/latest/reference/lambda/add-permission.html)
- [AWS CLI — Lambda RemovePermission](https://docs.aws.amazon.com/cli/latest/reference/lambda/remove-permission.html)
- [AWS CLI — Lambda GetPolicy](https://docs.aws.amazon.com/cli/latest/reference/lambda/get-policy.html)
- [AWS CLI — SNS Subscribe](https://docs.aws.amazon.com/cli/latest/reference/sns/subscribe.html)
- [AWS CLI — SNS Publish](https://docs.aws.amazon.com/cli/latest/reference/sns/publish.html)
- [AWS CLI — CloudWatch Logs FilterLogEvents](https://docs.aws.amazon.com/cli/latest/reference/logs/filter-log-events.html)
- [Amazon SNS Delivery Retries](https://docs.aws.amazon.com/sns/latest/dg/sns-message-delivery-retries.html)
- [Amazon SNS Dead-Letter Queues](https://docs.aws.amazon.com/sns/latest/dg/sns-dead-letter-queues.html)
- [Amazon SNS Pricing](https://aws.amazon.com/sns/pricing/)
- [AWS Lambda Pricing](https://aws.amazon.com/lambda/pricing/)