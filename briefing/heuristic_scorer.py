"""
Pure function: score and rank calendar events by importance.

Priority score = min(attendees, 5) * 2
              + (has_external_domain * 5)
              + (duration_minutes > 45) * 3
              + (title_has_priority_keyword * 4)

Attendees are capped at 5 to prevent large all-hands from outranking
small high-stakes meetings (e.g., a 20-person all-hands scores 10,
while a 1:1 board meeting with external attendee scores 2+5+4=11).
"""
from typing import Any

DEFAULT_PRIORITY_KEYWORDS = {"review", "decision", "board", "client", "demo"}


def score_events(
    events: list[dict[str, Any]],
    priority_keywords: list[str] | None = None,
    priority_domains: list[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Score and sort events by priority. Returns a new list, highest score first.
    Input events untouched; each output event gets a 'priority_score' key added.
    """
    keywords = DEFAULT_PRIORITY_KEYWORDS | {k.lower() for k in (priority_keywords or [])}
    extra_domains = {d.lower() for d in (priority_domains or [])}

    scored = []
    for event in events:
        scored.append({**event, "priority_score": _score(event, keywords, extra_domains)})

    scored.sort(key=lambda e: e["priority_score"], reverse=True)
    return scored


def _score(
    event: dict[str, Any],
    keywords: set[str],
    extra_domains: set[str],
) -> int:
    attendees: list[dict] = event.get("attendees", [])
    title: str = event.get("summary", "").lower()
    duration_minutes: int = event.get("duration_minutes", 0)

    attendee_count = len(attendees)
    attendee_score = min(attendee_count, 5) * 2

    all_domains = {
        a.get("email", "").split("@")[-1].lower()
        for a in attendees
        if "@" in a.get("email", "")
    }
    organizer_domain = event.get("organizer_domain", "")
    has_external = any(
        d != organizer_domain and d not in ("", organizer_domain)
        for d in all_domains
    )
    external_score = 5 if has_external else 0

    # Extra bonus for explicitly listed high-value domains (VIP clients, investors)
    priority_domain_hit = any(d in all_domains for d in extra_domains)
    priority_domain_score = 3 if priority_domain_hit else 0

    duration_score = 3 if duration_minutes > 45 else 0

    keyword_score = 4 if any(kw in title for kw in keywords) else 0

    return attendee_score + external_score + priority_domain_score + duration_score + keyword_score
