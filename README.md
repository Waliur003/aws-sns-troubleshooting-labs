# Amazon SNS — Production Troubleshooting Labs

**AWS Cloud Engineering | Cloud Security Engineering | Production Incident Response**

## Overview

This repository contains eight hands-on, production-style troubleshooting labs for Amazon Simple Notification Service (Amazon SNS).

Amazon SNS is a fully managed publish/subscribe messaging service used to deliver notifications and events to multiple subscribers.

Organizations use Amazon SNS for event-driven architectures, system alerts, microservices communication, security notifications, and integration with other AWS services.

SNS supports multiple subscription protocols, including:

- Amazon SQS
- AWS Lambda
- Email
- HTTP/HTTPS
- SMS
- Mobile push notifications

Although Amazon SNS is fully managed, production applications can experience publishing failures, missing notifications, authorization problems, subscription configuration errors, and delivery failures.

Troubleshooting these problems requires understanding how Amazon SNS interacts with IAM policies, topic resource policies, subscription endpoints, message filtering, and monitoring services.

This repository focuses on reproducing realistic incidents and investigating them using AWS CLI, Linux Bash, CloudWatch, IAM, and related AWS services.

Each lab follows an engineering incident-response workflow:

**Architecture → Healthy Baseline → Fault Injection → Investigation → Root Cause Analysis → Remediation → Verification → Security Review → Cost Analysis → Cleanup**

The purpose is to develop practical skills for Cloud Engineer, Cloud Operations Engineer, DevOps Engineer, and Cloud Security Engineer roles.

---

## 01. Learning Objectives

By completing these labs, engineers will gain experience with:

- Amazon SNS topics and subscriptions.
- SNS Publish API.
- IAM identity-based authorization.
- SNS topic resource policies.
- Subscription confirmation.
- Message delivery troubleshooting.
- SNS-to-SQS integration.
- SNS-to-Lambda integration.
- Subscription filter policies.
- Message attributes.
- CloudWatch monitoring.
- Delivery status logging.
- CloudWatch Logs.
- AWS CLI troubleshooting.
- Linux Bash scripting.
- Message delivery security.
- Infrastructure incident investigation.
- Root cause analysis.
- Production remediation.
- AWS resource cleanup.

---

## 02. Amazon SNS Architecture

### Basic Publish/Subscribe Architecture

```text
                    Publisher
                        |
                        v
                   Amazon SNS
                      Topic
                        |
            +-----------+-----------+
            |           |           |
            v           v           v
          Email       Amazon SQS   AWS Lambda
            |           |           |
            v           v           v
       Notification   Queue       Application
          User        Consumer     Processing
```

### Event-Driven Application Architecture

```text
                  Application Event
                         |
                         v
                    Amazon SNS
                         |
             +-----------+-----------+
             |                       |
             v                       v
       SQS Subscription       Lambda Subscription
             |                       |
             v                       v
        SQS Queue               AWS Lambda
             |                       |
             v                       v
       Background Worker      Event Processor
```

### Security and Observability

```text
                     IAM Policy
                         |
                         v
                     Publisher
                         |
                         v
                    SNS Topic
                         |
                  Topic Policy
                         |
                         v
                   Subscription
                         |
                 Filter Policy
                         |
                         v
                  Destination
                         |
              +----------+----------+
              |                     |
              v                     v
           Delivery              Failure
              |                     |
              v                     v
          Subscriber          Investigation
                                    |
                                    v
                            CloudWatch Logs
                              and Metrics
```

---

## 03. Troubleshooting Labs

| Lab | Scenario | Primary Skills | Difficulty |
|---|---|---|---|
| 01 | SNS Publish AccessDenied | IAM permissions, Publish API | Beginner |
| 02 | Email Subscription Not Confirmed | Subscription lifecycle, confirmation | Beginner |
| 03 | SNS Notification Not Delivered | Subscription state, delivery investigation | Beginner–Intermediate |
| 04 | SNS Topic Policy Misconfiguration | Resource policies, authorization | Intermediate |
| 05 | SNS-to-SQS Delivery Failure | SQS queue policy, integration | Intermediate |
| 06 | SNS Message Filter Misconfiguration | FilterPolicy, message attributes | Intermediate |
| 07 | SNS-to-Lambda Invocation Failure | Lambda resource policy, invocation | Advanced |
| 08 | SNS Delivery Status Investigation | Delivery logs, CloudWatch, failure analysis | Advanced |

---

## 04. Lab 01 — SNS Publish AccessDenied

**Scenario:** An application attempts to publish a message to an Amazon SNS topic but receives an authorization error.

### Investigation Areas

- AWS caller identity.
- IAM identity-based policies.
- SNS topic ARN.
- Resource-level permissions.
- Explicit denies.
- SNS Publish API.

### Expected Skills

Diagnose authorization failures and restore narrowly scoped publishing permissions.

---

## 05. Lab 02 — Email Subscription Not Confirmed

**Scenario:** An SNS topic has an email subscription, but notifications are not delivered because the subscription is awaiting confirmation.

### Investigation Areas

- Subscribe API.
- Email subscription lifecycle.
- PendingConfirmation state.
- Confirmation emails.
- Subscription ARN.

### Expected Skills

Identify pending subscriptions and verify successful subscription confirmation.

The email recipient must explicitly confirm the subscription.

---

## 06. Lab 03 — SNS Notification Not Delivered

**Scenario:** A producer successfully publishes an SNS message, but the intended subscriber does not receive it.

### Investigation Areas

- Publish response.
- Topic ARN.
- Subscription configuration.
- Endpoint status.
- Subscription filters.
- Delivery permissions.
- CloudWatch metrics.

### Expected Skills

Trace message publication through subscription delivery and identify the failing component.

---

## 07. Lab 04 — SNS Topic Policy Misconfiguration

**Scenario:** An SNS topic resource policy prevents an authorized application or AWS service from publishing messages.

### Investigation Areas

- SNS topic policies.
- IAM identity policies.
- Principal.
- Action.
- Resource.
- Conditions.
- Explicit deny behavior.

### Expected Skills

Investigate and correct topic resource policies without granting unnecessary access.

---

## 08. Lab 05 — SNS-to-SQS Delivery Failure

**Scenario:** An SNS topic publishes notifications successfully, but the subscribed Amazon SQS queue receives no messages.

### Investigation Areas

- SNS subscription configuration.
- SQS queue ARN.
- SQS resource-based policy.
- `sqs:SendMessage`.
- `aws:SourceArn`.
- Subscription confirmation state.
- SQS encryption considerations.

### Expected Skills

Restore secure SNS-to-SQS message delivery and verify messages using AWS CLI.

---

## 09. Lab 06 — SNS Message Filter Misconfiguration

**Scenario:** SNS messages are published successfully, but subscription filtering prevents delivery to the intended subscriber.

### Investigation Areas

- FilterPolicy.
- FilterPolicyScope.
- Message attributes.
- Message body filtering.
- Filter value matching.
- Filtered-out message metrics.

### Expected Skills

Investigate incorrectly filtered messages and correct subscription filtering rules.

---

## 10. Lab 07 — SNS-to-Lambda Invocation Failure

**Scenario:** An SNS topic has a Lambda subscription, but notifications fail to invoke the function.

### Investigation Areas

- Lambda function ARN.
- SNS subscription.
- Lambda resource-based policies.
- `lambda:InvokeFunction`.
- `sns.amazonaws.com` service principal.
- SourceArn conditions.
- CloudWatch Logs.
- Delivery failures.

### Expected Skills

Troubleshoot SNS-to-Lambda integration and correct function invocation permissions.

---

## 11. Lab 08 — SNS Delivery Status Investigation

**Scenario:** Engineers need to identify why notifications fail to reach their subscribers.

### Investigation Areas

- SNS delivery status logging.
- CloudWatch Logs.
- Delivery success and failure records.
- IAM logging roles.
- CloudWatch metrics.
- Endpoint response errors.
- Delivery retry behavior.
- Subscription dead-letter queues.

### Expected Skills

Investigate SNS notification delivery using monitoring, logs, and AWS CLI evidence.

**Note:** SNS delivery status logging is protocol-specific. Email subscription delivery status logging is not supported in the same way as SQS and Lambda delivery status logging.

---

## 12. Technical Requirements

### Operating System

- WSL2 Ubuntu.
- Linux terminal.

### AWS Tools

- AWS CLI v2.
- jq.
- Bash.
- Python 3 for selected integration labs.
- zip when packaging Lambda functions.

### AWS Services

- Amazon SNS.
- Amazon SQS.
- AWS Lambda.
- AWS IAM.
- Amazon CloudWatch.
- CloudWatch Logs.
- AWS STS.

### Default AWS Region

```bash
export AWS_REGION="us-east-1"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""
```

### Verify AWS Identity

```bash
aws sts get-caller-identity
```

### Verify AWS CLI

```bash
aws --version
```

---

## 13. Standard Troubleshooting Methodology

Every lab follows a consistent workflow.

### Phase 1 — Architecture

Understand the intended message flow and identify relevant AWS resources.

### Phase 2 — Healthy Baseline

Create the required resources and verify successful publication and delivery.

### Phase 3 — Fault Injection

Introduce one controlled misconfiguration or application problem.

### Phase 4 — Investigation

Use AWS CLI and CloudWatch to gather evidence.

### Phase 5 — Root Cause Analysis

Identify the specific configuration or application issue responsible for the failure.

### Phase 6 — Remediation

Apply the smallest safe change that restores intended behavior.

### Phase 7 — Verification

Repeat the original operation and confirm the problem is resolved.

### Phase 8 — Security Review

Inspect IAM permissions, resource policies, and relevant encryption controls.

### Phase 9 — Cost Review

Identify resources and request patterns that may create charges.

### Phase 10 — Cleanup

Delete resources created for the exercise.

---

## 14. Evidence Collection

Each lab may generate evidence files covering:

```text
evidence/
├── baseline/
├── fault/
├── investigation/
├── remediation/
├── verification/
└── monitoring/
```

Typical evidence includes:

- AWS CLI JSON responses.
- Topic attributes.
- Subscription attributes.
- IAM policy documents.
- Error messages.
- CloudWatch metrics.
- Delivery status records.
- Lambda logs.
- SQS messages.
- Before-and-after configuration snapshots.

Evidence directories remain excluded from Git by default.

---

## 15. Security Considerations

### Least Privilege

Grant only the permissions required for the producer, subscriber, and troubleshooting role.

### Topic Resource Policies

Restrict access to intended principals and AWS services.

### Subscription Security

Verify endpoint ownership and expected subscription behavior.

### SNS-to-SQS Security

Use appropriate queue resource policies to permit only intended SNS topics.

### SNS-to-Lambda Security

Limit Lambda invocation permissions to authorized SNS topics.

### Encryption

Review SNS and subscriber encryption configurations and KMS permissions where required.

### Logging

Avoid storing credentials, sensitive payloads, or customer information in public logs and repositories.

### Policy Changes

Restore restrictive security controls after controlled fault injections.

---

## 16. Production Troubleshooting Decision Tree

```text
                SNS Delivery Failure
                         |
                         v
                Verify AWS Identity
                         |
                         v
                 Verify Topic ARN
                         |
                         v
                 Test SNS Publish
                         |
                 +-------+-------+
                 |               |
                 v               v
             AccessDenied      Success
                 |               |
                 v               v
             Check IAM       Check Subscription
                 |               |
                 v               v
             Check Topic      Confirmed?
                Policy        /      \
                            No        Yes
                            |          |
                            v          v
                        Confirm      Check Filter
                        Subscription     |
                                         v
                                   Check Endpoint
                                         |
                                         v
                                  Check Permissions
                                         |
                                         v
                                  Check Delivery Logs
                                         |
                                         v
                                       Resolve
```

---

## 17. Cost Management

Amazon SNS pricing depends on the types and volume of requests and message deliveries.

Other services used in the labs may also generate charges.

Potential costs include:

- SNS API requests.
- SNS notification deliveries.
- Amazon SQS requests.
- Lambda invocations and execution.
- CloudWatch Logs ingestion and storage.
- Applicable KMS requests.

To minimize costs:

- Use dedicated lab topics.
- Publish only small quantities of test messages.
- Avoid unnecessary SMS subscriptions.
- Avoid uncontrolled notification loops.
- Use fabricated data.
- Delete temporary resources promptly.

---

## 18. Cleanup Policy

Every lab must include a cleanup procedure appropriate to its resources.

Examples:

```bash
aws sns unsubscribe \
  --subscription-arn "$SUBSCRIPTION_ARN" \
  --region "$AWS_REGION"
```

```bash
aws sns delete-topic \
  --topic-arn "$TOPIC_ARN" \
  --region "$AWS_REGION"
```

Other labs may require cleanup of:

- SQS queues.
- Lambda functions.
- IAM execution roles.
- CloudWatch log groups.
- Subscription policies.
- Resource-based permissions.

**Never delete or modify resources without first verifying that they belong to the disposable lab.**

---

## 19. Repository Structure

```text
aws-sns-troubleshooting-labs/
│
├── README.md
├── .gitignore
│
├── 01-sns-publish-accessdenied/
├── 02-email-subscription-not-confirmed/
├── 03-sns-notification-not-delivered/
├── 04-sns-topic-policy-misconfiguration/
├── 05-sns-to-sqs-delivery-failure/
├── 06-sns-message-filter-misconfiguration/
├── 07-sns-to-lambda-invocation-failure/
└── 08-sns-delivery-status-investigation/
```

Each lab folder is documented after the corresponding hands-on exercise is completed.

---

## 20. Skills Demonstrated

This repository demonstrates practical knowledge of:

- AWS messaging architecture.
- SNS publish/subscribe systems.
- IAM authorization.
- SNS topic policies.
- Subscription confirmation.
- SNS-to-SQS integrations.
- SNS-to-Lambda integrations.
- Message filtering.
- CloudWatch monitoring.
- Delivery failure investigations.
- Linux troubleshooting.
- AWS CLI.
- Bash scripting.
- Python integrations.
- Root cause analysis.
- Production remediation.
- Cloud security controls.
- Cost-aware troubleshooting.

---

## 21. Interview Preparation

The labs help prepare for technical questions such as:

1. How does Amazon SNS differ from Amazon SQS?
2. Why might SNS Publish return AccessDenied?
3. What is an SNS topic resource policy?
4. Why might an email subscription remain unconfirmed?
5. What is the difference between successful publication and successful delivery?
6. How can SNS publish messages to SQS?
7. Why does an SQS queue need a resource policy for SNS delivery?
8. How do SNS subscription filter policies work?
9. Why might SNS fail to invoke Lambda?
10. What permissions does Lambda need for SNS invocation?
11. How do you investigate failed SNS deliveries?
12. What metrics help troubleshoot SNS delivery?
13. What are SNS subscription dead-letter queues?
14. How can KMS encryption affect integrations?
15. How would you troubleshoot SNS notification delivery in production?

---

## 22. Final Learning Outcome

By completing all eight labs, engineers will gain hands-on experience reproducing and troubleshooting common SNS publishing, subscription, authorization, integration, filtering, and delivery failures.

The repository is designed to demonstrate practical AWS operations and cloud security troubleshooting rather than relying only on theoretical AWS service knowledge.

Each incident documents the architecture, failure symptoms, investigation, root cause, remediation, verification, and operational lessons.

These skills are relevant to Cloud Engineering, Cloud Operations, DevOps, Site Reliability Engineering, and Cloud Security Engineering roles.

---

## Official AWS Documentation

- [Amazon SNS Developer Guide](https://docs.aws.amazon.com/sns/latest/dg/welcome.html)
- [Amazon SNS Identity and Access Management](https://docs.aws.amazon.com/sns/latest/dg/sns-authentication-and-access-control.html)
- [Amazon SNS Subscription Filter Policies](https://docs.aws.amazon.com/sns/latest/dg/sns-subscription-filter-policies.html)
- [Sending SNS Messages to Amazon SQS](https://docs.aws.amazon.com/sns/latest/dg/sns-sqs-as-subscriber.html)
- [Sending SNS Messages to AWS Lambda](https://docs.aws.amazon.com/lambda/latest/dg/with-sns.html)
- [SNS Delivery Status Logging](https://docs.aws.amazon.com/sns/latest/dg/topics-attrib.html)
- [SNS Dead-Letter Queues](https://docs.aws.amazon.com/sns/latest/dg/sns-dead-letter-queues.html)
- [AWS CLI SNS Reference](https://docs.aws.amazon.com/cli/latest/reference/sns/)
- [Amazon SNS Pricing](https://aws.amazon.com/sns/pricing/)
