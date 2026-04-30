"""
Always-on process: reads nudge_queue.json and fires a pre-meeting nudge
via APScheduler (v3) 15 minutes before TOP MEETING.

Started as the Railway main process. Railway cron runs briefing.py separately.
Both share /data/ via Railway persistent volume.
"""
import json
import logging
import os
import signal
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import portalocker
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
NUDGE_QUEUE_PATH = DATA_DIR / "nudge_queue.json"
SCHEDULER_DB_PATH = DATA_DIR / "scheduler.db"
CHECK_INTERVAL_SECONDS = 30


def _load_queue() -> dict | None:
    """Read nudge_queue.json with file lock. Returns None if missing or empty."""
    if not NUDGE_QUEUE_PATH.exists():
        return None
    try:
        with portalocker.Lock(str(NUDGE_QUEUE_PATH), mode="r", timeout=5) as fh:
            content = fh.read().strip()
            if not content:
                return None
            return json.loads(content)
    except (portalocker.LockException, json.JSONDecodeError, OSError) as e:
        logger.warning("Nudge: could not read queue: %s", e)
        return None


def _clear_queue() -> None:
    """Overwrite nudge_queue.json with empty content after nudge fires."""
    try:
        with portalocker.Lock(str(NUDGE_QUEUE_PATH), mode="w", timeout=5) as fh:
            fh.write("")
    except Exception as e:
        logger.warning("Nudge: could not clear queue: %s", e)


def _send_nudge(title: str, stake: str) -> None:
    """Fire the nudge via delivery module."""
    from briefing.config_loader import load_config
    from briefing.delivery import send_nudge
    try:
        config = load_config()
        send_nudge(config, title, stake)
        logger.info("Nudge: sent for '%s'", title)
    except Exception as e:
        logger.error("Nudge: send failed: %s", e)
    finally:
        _clear_queue()


def _schedule_nudge(scheduler: BackgroundScheduler, queue: dict, tz: ZoneInfo) -> None:
    """Parse the queue entry and add a one-time APScheduler job."""
    title = queue.get("title", "your meeting")
    stake = queue.get("stake", "")
    start_iso = queue.get("start_iso")

    if not start_iso:
        logger.warning("Nudge: no start_iso in queue, skipping")
        return

    start_dt = datetime.fromisoformat(start_iso)
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=tz)
    nudge_time = start_dt - timedelta(minutes=15)
    now = datetime.now(tz)

    if nudge_time <= now:
        logger.info(
            "Nudge: window already passed (nudge_time=%s, now=%s), skipping",
            nudge_time.isoformat(),
            now.isoformat(),
        )
        return

    # Remove any stale job from yesterday before adding today's
    try:
        scheduler.remove_job("daily_nudge")
    except Exception:
        pass

    scheduler.add_job(
        _send_nudge,
        trigger="date",
        run_date=nudge_time,
        args=[title, stake],
        id="daily_nudge",
        misfire_grace_time=60,
        replace_existing=True,
    )
    logger.info(
        "Nudge: scheduled '%s' at %s (15 min before %s)",
        title,
        nudge_time.strftime("%H:%M"),
        start_dt.strftime("%H:%M"),
    )


def run() -> None:
    from briefing.config_loader import validate_env
    validate_env()
    tz = ZoneInfo(os.environ["TIMEZONE"])

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    jobstores = {
        "default": SQLAlchemyJobStore(url=f"sqlite:///{SCHEDULER_DB_PATH}")
    }
    scheduler = BackgroundScheduler(jobstores=jobstores, timezone=tz)
    scheduler.start()
    logger.info("Nudge runner: started (checking every %ds)", CHECK_INTERVAL_SECONDS)

    # Handle graceful shutdown
    def _shutdown(signum, frame):
        logger.info("Nudge runner: shutting down")
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    # Load queue on startup (covers post-restart case)
    queue = _load_queue()
    if queue:
        _schedule_nudge(scheduler, queue, tz)
    else:
        logger.info("Nudge runner: no queue found at startup, waiting for briefing.py")

    # Poll loop: pick up queue file written by today's briefing.py run
    last_queue_mtime = NUDGE_QUEUE_PATH.stat().st_mtime if NUDGE_QUEUE_PATH.exists() else 0

    while True:
        time.sleep(CHECK_INTERVAL_SECONDS)
        if not NUDGE_QUEUE_PATH.exists():
            continue
        try:
            current_mtime = NUDGE_QUEUE_PATH.stat().st_mtime
        except FileNotFoundError:
            continue
        if current_mtime > last_queue_mtime:
            last_queue_mtime = current_mtime
            queue = _load_queue()
            if queue:
                _schedule_nudge(scheduler, queue, tz)


if __name__ == "__main__":
    run()
