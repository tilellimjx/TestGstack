# TODOS

## TODO-1: Setup README
Write step-by-step setup guide covering:
- Google Cloud project creation + OAuth credentials (client_id, client_secret)
- Running `python briefing/auth.py` locally to get GOOGLE_REFRESH_TOKEN
- Enabling IMAP in Gmail: Settings → See all settings → Forwarding and POP/IMAP → Enable IMAP
- Setting TIMEZONE in .env and adjusting railway.toml cron offset
- Railway deploy steps (create project, add volume, set env vars, Starter plan)

**Do before:** giving the tool to any external user or EA.
**Context:** Three identified failure modes (IMAP, timezone, OAuth) are setup prerequisites,
not code bugs. Without docs, every new deployer hits a broken state with no guidance.

---

## TODO-2: Graduation gate — define and track external users

Define "external user" and add tracking so the gate is verifiable:
- **Definition:** A person who has received ≥5 briefing emails with at least one Y/N reply
- **Mechanism:** Append `{email, first_run_date, run_count}` to `/data/users.jsonl`
  (keyed by GMAIL_ADDRESS from config)
- **Gate check script:** Reads `users.jsonl` + `feedback.log`, prints current status:
  "Y-rate: 4/5 (80%) | External users: 2/3 | Gate status: NOT MET"

**Do before:** actively recruiting external users.
**Context:** Current graduation gate ("≥3 external users") has no tracking mechanism.
The gate will be declared met arbitrarily without this.

---

## TODO-3: Mock calendar fixture + --dry-run mode

The fixture (`fixtures/sample_events.json`) and `--dry-run` flag are already built.

Remaining work:
- Keep the fixture updated as the heuristic evolves (add new event patterns you encounter)
- Consider adding a `--dry-run --send` flag that uses the fixture but still sends the email
  (useful for testing email formatting without needing calendar access)

**Do before:** starting active heuristic tuning during the 5-day validation run.
**Context:** Without dry-run, every heuristic or prompt change requires a live Calendar API
call + real emails to test.

---

## Deferred from CEO review

- **Slack "go viral" mechanic** — shareable link when a coworker asks how you get the briefing
- **End-of-week calendar audit email** — "Last week: 5 briefings, 4/5 correct"
- **Calendar quality grade / prescriptive coaching** — "You have 3 back-to-backs. Here's how to fix Tuesday."
- **Full B2B sales path / multi-user web dashboard** — Approach B (skipped; validate Approach A first)
