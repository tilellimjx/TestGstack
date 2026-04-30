"""Tests for heuristic_scorer.score_events (pure function, no I/O)."""
import pytest
from briefing.heuristic_scorer import score_events, _score, DEFAULT_PRIORITY_KEYWORDS


def _event(
    summary="Meeting",
    attendees=None,
    duration_minutes=30,
    organizer_domain="mycompany.com",
    description="",
):
    return {
        "summary": summary,
        "attendees": attendees or [],
        "duration_minutes": duration_minutes,
        "organizer_domain": organizer_domain,
        "description": description,
    }


def _attendee(email):
    return {"email": email, "name": ""}


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_external_domain_scores_higher_than_internal():
    internal = _event("All hands", attendees=[_attendee("a@mycompany.com")] * 3)
    external = _event("board 1:1", attendees=[_attendee("investor@vc.com")])
    scored = score_events([internal, external])
    assert scored[0]["summary"] == "board 1:1", "external board meeting should rank first"


def test_keyword_adds_score():
    plain = _event("Sync", attendees=[_attendee("a@mycompany.com")])
    with_keyword = _event("Client demo", attendees=[_attendee("a@mycompany.com")])
    scored = score_events([plain, with_keyword])
    assert scored[0]["summary"] == "Client demo"


def test_long_duration_adds_score():
    short = _event("Quick sync", duration_minutes=15)
    long = _event("Deep dive", duration_minutes=60)
    scored = score_events([short, long])
    assert scored[0]["summary"] == "Deep dive"


def test_sorted_descending():
    events = [
        _event("board meeting", attendees=[_attendee("x@ext.com")]),
        _event("A"),
        _event("B", duration_minutes=60),
    ]
    scored = score_events(events)
    assert scored[0]["priority_score"] >= scored[1]["priority_score"]
    assert scored[1]["priority_score"] >= scored[2]["priority_score"]


def test_original_events_not_mutated():
    original = _event("Test")
    events = [original]
    score_events(events)
    assert "priority_score" not in original


# ---------------------------------------------------------------------------
# Attendee cap: large all-hands must NOT outrank small board 1:1
# ---------------------------------------------------------------------------

def test_attendee_cap_20_person_allhands_vs_board_11():
    allhands = _event(
        "All hands",
        attendees=[_attendee(f"p{i}@mycompany.com") for i in range(20)],
    )
    board = _event(
        "board meeting",
        attendees=[_attendee("investor@vc.com")],
    )
    scored = score_events([allhands, board])
    assert scored[0]["summary"] == "board meeting", (
        "board 1:1 with external investor should outrank 20-person internal all-hands"
    )


def test_attendee_score_capped_at_10():
    event = _event(attendees=[_attendee(f"p{i}@mycompany.com") for i in range(20)])
    score = _score(event, DEFAULT_PRIORITY_KEYWORDS, set())
    attendee_contribution = min(20, 5) * 2
    assert attendee_contribution == 10
    assert score == 10  # no external, no keyword, no long duration


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def test_empty_event_list_returns_empty():
    assert score_events([]) == []


def test_event_with_no_attendees_scores_zero_base():
    event = _event("Solo focus block", attendees=[])
    scored = score_events([event])
    assert scored[0]["priority_score"] == 0


def test_all_events_tied_returns_all():
    events = [_event(f"Meeting {i}") for i in range(5)]
    scored = score_events(events)
    assert len(scored) == 5


def test_extra_priority_keywords():
    event = _event("Sprint planning")
    scored_without = score_events([event])
    scored_with = score_events([event], priority_keywords=["sprint"])
    assert scored_with[0]["priority_score"] > scored_without[0]["priority_score"]


def test_extra_priority_domains_add_bonus():
    # Domain is already external (not organizer domain), but also in priority_domains.
    # priority_domain_score adds +3 on top of the external +5.
    event = _event(attendees=[_attendee("vip@bigclient.com")])
    scored_without = score_events([event])
    scored_with = score_events([event], priority_domains=["bigclient.com"])
    assert scored_with[0]["priority_score"] == scored_without[0]["priority_score"] + 3


def test_extra_priority_domains_detect_internal_vip():
    # When the attendee domain matches organizer domain, has_external is False.
    # priority_domains can still flag that attendee as high-value.
    event = _event(
        attendees=[_attendee("ceo@mycompany.com")],
        organizer_domain="mycompany.com",
    )
    scored_without = score_events([event])
    scored_with = score_events([event], priority_domains=["mycompany.com"])
    assert scored_with[0]["priority_score"] > scored_without[0]["priority_score"]
