"""
Main briefing entrypoint. Run by Railway cron at 6:30am (UTC-adjusted).

Flow:
  load config → fetch events → score → truncate to 20 → LLM → deliver → write nudge queue
"""
import argparse
import json
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import portalocker
from dotenv import load_dotenv
from googleapiclient.errors import HttpError

from briefing.auth import get_calendar_service, get_credentials
from briefing.config_loader import load_config, validate_env
from briefing.delivery import send_briefing
from briefing.heuristic_scorer import score_events
from briefing.llm_client import generate_briefing

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
NUDGE_QUEUE_PATH = DATA_DIR / "nudge_queue.json"
FIXTURE_PATH = Path("fixtures/sample_events.json")


# ---------------------------------------------------------------------------
# Calendar helpers
# ---------------------------------------------------------------------------

def _parse_event(raw: dict, tz: ZoneInfo, organizer_domain: str) -> dict:
    """Normalize a Google Calendar event dict into our internal format."""
    start = raw.get("start", {})
    end = raw.get("end", {})

    def parse_dt(field: dict) -> datetime | None:
        val = field.get("dateTime") or field.get("date")
        if not val:
            return None
        if "T" in val:
            dt = datetime.fromisoformat(val)
            return dt.astimezone(tz)
        return datetime.fromisoformat(val).replace(tzinfo=tz)

    start_dt = parse_dt(start)
    end_dt = parse_dt(end)
    duration = int((end_dt - start_dt).total_seconds() / 60) if start_dt and end_dt else 0

    attendees = [
        {"email": a.get("email", ""), "name": a.get("displayName", "")}
        for a in raw.get("attendees", [])
        if not a.get("self")
    ]

    return {
        "id": raw.get("id", ""),
        "summary": raw.get("summary", "Untitled"),
        "start_time": start_dt.strftime("%H:%M") if start_dt else "?",
        "start_dt": start_dt,
        "end_time": end_dt.strftime("%H:%M") if end_dt else "?",
        "duration_minutes": duration,
        "attendees": attendees,
        "organizer_domain": organizer_domain,
        "description": raw.get("description", ""),
    }


def fetch_events(service, tz: ZoneInfo) -> list[dict]:
    """Fetch today's calendar events. Retries once on timeout."""
    now = datetime.now(tz)
    time_min = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    time_max = now.replace(hour=23, minute=59, second=59, microsecond=0).isoformat()

    # Determine organizer domain from primary calendar
    try:
        cal_meta = service.calendars().get(calendarId="primary").execute()
        organizer_email = cal_meta.get("id", "")
        organizer_domain = organizer_email.split("@")[-1] if "@" in organizer_email else ""
    except Exception:
        organizer_domain = ""

    for attempt in range(2):
        try:
            result = (
                service.events()
                .list(
                    calendarId="primary",
                    timeMin=time_min,
                    timeMax=time_max,
                    singleEvents=True,
                    orderBy="startTime",
                )
                .execute()
            )
            items = result.get("items", [])
            events = [_parse_event(e, tz, organizer_domain) for e in items]
            logger.info("Calendar: %d events fetched", len(events))
            return events
        except HttpError as e:
            logger.warning("Calendar: API error on attempt %d: %s", attempt + 1, e)
            if attempt == 0:
                time.sleep(60)
            else:
                raise


def _load_fixture(tz: ZoneInfo) -> list[dict]:
    """Load sample events from fixture file for --dry-run mode."""
    data = json.loads(FIXTURE_PATH.read_text())
    now = datetime.now(tz)
    events = []
    for e in data:
        start_str = e.get("start_time", "09:00")
        end_str = e.get("end_time", "10:00")
        sh, sm = map(int, start_str.split(":"))
        eh, em = map(int, end_str.split(":"))
        start_dt = now.replace(hour=sh, minute=sm, second=0, microsecond=0)
        end_dt = now.replace(hour=eh, minute=em, second=0, microsecond=0)
        duration = int((end_dt - start_dt).total_seconds() / 60)
        events.append({**e, "start_dt": start_dt, "duration_minutes": duration})
    logger.info("Calendar: loaded %d events from fixture", len(events))
    return events


# ---------------------------------------------------------------------------
# Nudge queue
# ---------------------------------------------------------------------------

def write_nudge_queue(top_event: dict, stake_sentence: str) -> None:
    """Write TOP MEETING info to nudge queue for nudge_runner.py."""
    if not top_event.get("start_dt"):
        logger.warning("Nudge: no start_dt on top event, skipping queue write")
        return

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    entry = {
        "title": top_event["summary"],
        "start_iso": top_event["start_dt"].isoformat(),
        "stake": stake_sentence,
    }
    with portalocker.Lock(str(NUDGE_QUEUE_PATH), mode="w", timeout=10) as fh:
        json.dump(entry, fh)
    logger.info("Nudge: queue written for '%s' at %s", entry["title"], entry["start_iso"])


# ---------------------------------------------------------------------------
# Email / Slack body builders
# ---------------------------------------------------------------------------

def _build_email_body(briefing: dict) -> str:
    lines = [
        f"TOP MEETING: {briefing['top_meeting']}",
        "",
        f"WATCH OUT: {briefing['watch_out']}",
        "",
        f"TODAY IS: {briefing['today_is']}",
        "",
        "Was TOP MEETING right? Reply Y or N.",
    ]
    return "\n".join(lines)


def _build_slack_text(briefing: dict) -> str:
    return (
        f"*TOP MEETING:* {briefing['top_meeting']}\n\n"
        f"*WATCH OUT:* {briefing['watch_out']}\n\n"
        f"*TODAY IS:* {briefing['today_is']}\n\n"
        "_Was TOP MEETING right? Reply Y or N._"
    )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def run(dry_run: bool = False) -> None:
    validate_env()
    config = load_config()
    tz = ZoneInfo(os.environ["TIMEZONE"])
    now = datetime.now(tz)
    date_str = now.strftime("%A %b %d").replace(" 0", " ")

    # Fetch events
    try:
        if dry_run:
            events = _load_fixture(tz)
        else:
            creds = get_credentials()
            service = get_calendar_service(creds)
            events = fetch_events(service, tz)
    except Exception as e:
        logger.error("Calendar: fetch failed: %s", e)
        from briefing.email_sender import send_email
        try:
            send_email(
                subject=f"Briefing failed — {date_str}",
                body="Calendar briefing failed today — couldn't reach Google Calendar. Will try again tomorrow.",
            )
        except Exception:
            pass
        return

    if not events:
        logger.info("No events today")
        from briefing.email_sender import send_email
        try:
            send_email(
                subject=f"Your day — {date_str}",
                body="No meetings on your calendar today.",
            )
        except Exception as e:
            logger.error("Email: send failed: %s", e)
        return

    # Score and truncate
    scored = score_events(
        events,
        priority_keywords=config.get("priority_keywords"),
        priority_domains=config.get("priority_domains"),
    )
    top_events = scored[:20]
    logger.info(
        "Scorer: top event = '%s' (score: %d)",
        top_events[0]["summary"],
        top_events[0]["priority_score"],
    )

    # Generate briefing
    briefing = generate_briefing(top_events)

    # Deliver
    subject = f"Your day — {date_str}"
    send_briefing(
        config=config,
        subject=subject,
        email_body=_build_email_body(briefing),
        slack_text=_build_slack_text(briefing),
    )

    # Write nudge queue
    if config.get("nudge_enabled", True) and not dry_run:
        write_nudge_queue(top_events[0], briefing["today_is"])

    if dry_run:
        print("\n--- DRY RUN OUTPUT ---")
        print(f"Subject: {subject}")
        print(_build_email_body(briefing, date_str))
        print("----------------------\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Daily calendar briefing")
    parser.add_argument("--dry-run", action="store_true", help="Use fixture data, don't send")
    args = parser.parse_args()
    run(dry_run=args.dry_run)
