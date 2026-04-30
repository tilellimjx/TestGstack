"""
Post the briefing to a Slack channel via Incoming Webhook.
"""
import logging
import os

import requests

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 10


def send_slack(text: str) -> None:
    """POST message to Slack webhook. Raises on HTTP error (caller logs and swallows)."""
    webhook_url = os.environ.get("SLACK_WEBHOOK_URL")
    if not webhook_url:
        logger.warning("Slack: SLACK_WEBHOOK_URL not set, skipping")
        return

    payload = {"text": text}
    resp = requests.post(webhook_url, json=payload, timeout=TIMEOUT_SECONDS)
    resp.raise_for_status()
    logger.info("Slack: message sent")
