"""Tests for feedback_parser.extract_yn (pure function, no IMAP)."""
import pytest
from briefing.feedback_parser import extract_yn


# ---------------------------------------------------------------------------
# Positive: Y variants
# ---------------------------------------------------------------------------

def test_uppercase_Y():
    assert extract_yn("Y") == "Y"


def test_lowercase_y():
    assert extract_yn("y") == "Y"


def test_yes_lowercase():
    assert extract_yn("yes") == "Y"


def test_yes_capitalized():
    assert extract_yn("Yes") == "Y"


def test_yes_uppercase():
    assert extract_yn("YES") == "Y"


def test_Y_with_trailing_space():
    assert extract_yn("Y ") == "Y"


def test_Y_with_leading_space():
    assert extract_yn("  Y  ") == "Y"


# ---------------------------------------------------------------------------
# Positive: N variants
# ---------------------------------------------------------------------------

def test_uppercase_N():
    assert extract_yn("N") == "N"


def test_lowercase_n():
    assert extract_yn("n") == "N"


def test_no_lowercase():
    assert extract_yn("no") == "N"


def test_no_capitalized():
    assert extract_yn("No") == "N"


def test_no_uppercase():
    assert extract_yn("NO") == "N"


def test_N_with_trailing_space():
    assert extract_yn("N ") == "N"


# ---------------------------------------------------------------------------
# N followed by explanation (common email reply pattern)
# ---------------------------------------------------------------------------

def test_N_with_explanation_on_next_line():
    text = "N\nThe meeting I was most prepared for was the client call, not the standup."
    assert extract_yn(text) == "N"


def test_Y_with_follow_up_comment():
    text = "Y\nGreat pick, I spent 2 hours prepping for it."
    assert extract_yn(text) == "Y"


# ---------------------------------------------------------------------------
# Non-matching first lines → None
# ---------------------------------------------------------------------------

def test_empty_string_returns_none():
    assert extract_yn("") is None


def test_only_whitespace_returns_none():
    assert extract_yn("   \n   \n   ") is None


def test_unrecognized_first_line_returns_none():
    assert extract_yn("Sure, sounds good!") is None


def test_number_returns_none():
    assert extract_yn("1") is None


def test_maybe_returns_none():
    assert extract_yn("maybe") is None


# ---------------------------------------------------------------------------
# Multiline with empty first lines
# ---------------------------------------------------------------------------

def test_skips_empty_lines_before_answer():
    text = "\n\nY\nSome follow-up text"
    assert extract_yn(text) == "Y"


def test_skips_empty_lines_before_N():
    text = "\n\n\nno"
    assert extract_yn(text) == "N"
