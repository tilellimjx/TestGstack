"""
Parse Y/N feedback replies from Gmail IMAP.
Run by Railway cron at 8:00pm local time.

Looks for replies to "Your day" emails.
Logs results to /data/feedback.log (one JSON line per entry).
"""
import imaplib
import email
import json
import logging
import os
import sys
from datetime import datetime, date
from email.header import decode_header
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
FEEDBACK_LOG_PATH = DATA_DIR / "feedback.log"
HEURISTIC_VERSION = "v1"

IMAP_HOST = "imap.gmail.com"
IMAP_PORT = 993


def extract_yn(text: str) -> str | None:
    """
    Extract Y or N from the first non-empty line of an email reply.
    Case-insensitive. Accepts: Y, y, yes, Yes, YES, N, n, no, No, NO.
    Returns 'Y', 'N', or None if not recognizable.
    """
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        normalized = stripped.lower()
        if normalized in ("y", "yes"):
            return "Y"
        if normalized in ("n", "no"):
            return "N"
        return None  # First non-empty line is something else
    return None


def _decode_subject(msg) -> str:
    raw = msg.get("Subject", "")
    parts = decode_header(raw)
    decoded = []
    for part, enc in parts:
        if isinstance(part, bytes):
            decoded.append(part.decode(enc or "utf-8", errors="replace"))
        else:
            decoded.append(part)
    return " ".join(decoded)


def _get_text_body(msg) -> str:
    """Extract plain-text body from email message."""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                charset = part.get_content_charset() or "utf-8"
                return part.get_payload(decode=True).decode(charset, errors="replace")
    else:
        if msg.get_content_type() == "text/plain":
            charset = msg.get_content_charset() or "utf-8"
            return msg.get_payload(decode=True).decode(charset, errors="replace")
    return ""


def _get_top_meeting_from_subject(subject: str) -> str:
    """Best-effort: extract date from subject like 'Re: Your day — Tuesday Apr 29'."""
    if "Your day" in subject:
        return subject.replace("Re:", "").replace("RE:", "").strip()
    return subject.strip()


def parse_feedback() -> None:
    tz = ZoneInfo(os.environ["TIMEZONE"])
    gmail_address = os.environ["GMAIL_ADDRESS"]
    app_password = os.environ["GMAIL_APP_PASSWORD"]
    today = date.today()

    logger.info("Feedback: connecting to Gmail IMAP")
    try:
        imap = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
        imap.login(gmail_address, app_password)
        imap.select("INBOX")
    except Exception as e:
        logger.error("Feedback: IMAP connect failed: %s", e)
        return

    # Search for replies to "Your day" emails received today
    search_query = f'(SUBJECT "Your day" SINCE "{today.strftime("%d-%b-%Y")}")'
    try:
        _, message_ids = imap.search(None, search_query)
    except Exception as e:
        logger.error("Feedback: IMAP search failed: %s", e)
        imap.logout()
        return

    ids = message_ids[0].split()
    if not ids:
        logger.info("Feedback: no replies found today")
        imap.logout()
        return

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    count_y = count_n = count_unknown = 0

    for msg_id in ids:
        try:
            _, data = imap.fetch(msg_id, "(RFC822)")
            raw = data[0][1]
            msg = email.message_from_bytes(raw)
            subject = _decode_subject(msg)
            body = _get_text_body(msg)
            yn = extract_yn(body)

            entry = {
                "date": today.isoformat(),
                "subject": subject,
                "reply": yn or "UNKNOWN",
                "heuristic_version": HEURISTIC_VERSION,
            }
            with open(FEEDBACK_LOG_PATH, "a") as fh:
                fh.write(json.dumps(entry) + "\n")

            if yn == "Y":
                count_y += 1
            elif yn == "N":
                count_n += 1
            else:
                count_unknown += 1
        except Exception as e:
            logger.warning("Feedback: error processing message %s: %s", msg_id, e)

    imap.logout()
    logger.info(
        "Feedback: parsed %d replies (Y=%d, N=%d, UNKNOWN=%d)",
        len(ids), count_y, count_n, count_unknown,
    )


if __name__ == "__main__":
    parse_feedback()
