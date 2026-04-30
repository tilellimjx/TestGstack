"""
Send the briefing email via Gmail SMTP (app password, no OAuth needed).
"""
import logging
import os
import smtplib
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587


def send_email(subject: str, body: str, to: str | None = None) -> None:
    """Send plain-text email via Gmail. Raises on failure (caller logs and swallows)."""
    gmail_address = os.environ["GMAIL_ADDRESS"]
    app_password = os.environ["GMAIL_APP_PASSWORD"]
    recipient = to or gmail_address

    msg = MIMEText(body, "plain")
    msg["Subject"] = subject
    msg["From"] = gmail_address
    msg["To"] = recipient
    # Reply-to alias so Y/N replies are parseable by feedback_parser.py
    reply_user = gmail_address.split("@")[0]
    msg["Reply-To"] = f"{reply_user}+brief@gmail.com"

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.login(gmail_address, app_password)
        smtp.sendmail(gmail_address, [recipient], msg.as_string())

    logger.info("Email: sent to %s", recipient)
