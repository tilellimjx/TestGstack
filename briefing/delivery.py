"""
Route the briefing to email, Slack, or both based on config.
Only briefing.py should call this module — prevents duplicate sends.
"""
import logging
from typing import Any

from briefing.email_sender import send_email
from briefing.slack_sender import send_slack

logger = logging.getLogger(__name__)


def send_briefing(
    config: dict[str, Any],
    subject: str,
    email_body: str,
    slack_text: str,
) -> None:
    """Deliver briefing per config['delivery']. Logs failures, never raises."""
    delivery = config.get("delivery", "email")

    if delivery in ("email", "both"):
        try:
            send_email(subject, email_body)
        except Exception as e:
            logger.error("Email: send failed: %s", e)

    if delivery in ("slack", "both"):
        try:
            send_slack(slack_text)
        except Exception as e:
            logger.error("Slack: send failed: %s", e)


def send_nudge(
    config: dict[str, Any],
    top_meeting_title: str,
    stake_sentence: str,
) -> None:
    """Send the pre-meeting nudge via same delivery channel."""
    msg = f"Your {top_meeting_title} starts in 15 minutes. Today's stake: {stake_sentence}"
    send_briefing(
        config=config,
        subject="15-minute nudge",
        email_body=msg,
        slack_text=msg,
    )
