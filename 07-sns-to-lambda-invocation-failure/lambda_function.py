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