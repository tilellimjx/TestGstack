"""Tests for config_loader.load_config (pure validation, no side effects)."""
import os
import pytest
from pathlib import Path
from unittest.mock import patch

import yaml

from briefing.config_loader import load_config, validate_env


def _write_config(tmp_path: Path, data: dict) -> Path:
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(data))
    return p


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------

def test_valid_email_delivery(tmp_path):
    cfg = load_config(_write_config(tmp_path, {"delivery": "email"}))
    assert cfg["delivery"] == "email"


def test_valid_slack_delivery(tmp_path):
    cfg = load_config(_write_config(tmp_path, {"delivery": "slack"}))
    assert cfg["delivery"] == "slack"


def test_valid_both_delivery(tmp_path):
    cfg = load_config(_write_config(tmp_path, {"delivery": "both"}))
    assert cfg["delivery"] == "both"


def test_optional_defaults_applied(tmp_path):
    cfg = load_config(_write_config(tmp_path, {"delivery": "email"}))
    assert cfg["target_user"] == "self"
    assert cfg["priority_keywords"] == []
    assert cfg["priority_domains"] == []
    assert cfg["nudge_enabled"] is True


def test_optional_overrides_respected(tmp_path):
    cfg = load_config(_write_config(tmp_path, {
        "delivery": "email",
        "nudge_enabled": False,
        "priority_keywords": ["exec review"],
    }))
    assert cfg["nudge_enabled"] is False
    assert "exec review" in cfg["priority_keywords"]


# ---------------------------------------------------------------------------
# Validation errors
# ---------------------------------------------------------------------------

def test_missing_delivery_raises(tmp_path):
    with pytest.raises(ValueError, match="delivery"):
        load_config(_write_config(tmp_path, {"nudge_enabled": True}))


def test_invalid_delivery_value_raises(tmp_path):
    with pytest.raises(ValueError, match="invalid"):
        load_config(_write_config(tmp_path, {"delivery": "telegram"}))


def test_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        load_config(Path("/nonexistent/config.yaml"))


def test_invalid_yaml_raises(tmp_path):
    p = tmp_path / "config.yaml"
    p.write_text("delivery: [unclosed")
    with pytest.raises(ValueError):
        load_config(p)


def test_non_mapping_yaml_raises(tmp_path):
    p = tmp_path / "config.yaml"
    p.write_text("- just a list item")
    with pytest.raises(ValueError, match="mapping"):
        load_config(p)


# ---------------------------------------------------------------------------
# Unknown keys
# ---------------------------------------------------------------------------

def test_unknown_key_does_not_raise(tmp_path, caplog):
    import logging
    with caplog.at_level(logging.WARNING):
        cfg = load_config(_write_config(tmp_path, {
            "delivery": "email",
            "mystery_field": "ignored",
        }))
    assert cfg["delivery"] == "email"
    assert any("mystery_field" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# validate_env
# ---------------------------------------------------------------------------

REQUIRED_ENV_VARS = [
    "GOOGLE_CLIENT_ID",
    "GOOGLE_CLIENT_SECRET",
    "GOOGLE_REFRESH_TOKEN",
    "GMAIL_ADDRESS",
    "GMAIL_APP_PASSWORD",
    "ANTHROPIC_API_KEY",
    "TIMEZONE",
]


def test_validate_env_passes_when_all_set():
    env = {k: "dummy" for k in REQUIRED_ENV_VARS}
    with patch.dict(os.environ, env, clear=False):
        validate_env()  # should not raise


def test_validate_env_raises_on_missing_timezone():
    env = {k: "dummy" for k in REQUIRED_ENV_VARS if k != "TIMEZONE"}
    clean_env = {k: "" for k in REQUIRED_ENV_VARS}
    clean_env.update(env)
    # Temporarily clear TIMEZONE
    with patch.dict(os.environ, {**clean_env, "TIMEZONE": ""}, clear=False):
        # patch.dict doesn't remove keys, set to empty string which os.getenv returns
        # Override validate_env to check for absence properly
        pass
    # Direct approach: use monkeypatch via pytest fixture is cleaner; test the error message
    with pytest.raises(ValueError, match="TIMEZONE"):
        with patch.dict(os.environ, {k: "" for k in REQUIRED_ENV_VARS}, clear=False):
            validate_env()
