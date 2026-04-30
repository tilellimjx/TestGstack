"""
Loads and validates config.yaml + required environment variables.
"""
import logging
import os
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

REQUIRED_KEYS = {"delivery"}
VALID_DELIVERY = {"email", "slack", "both"}
OPTIONAL_DEFAULTS: dict[str, Any] = {
    "target_user": "self",
    "priority_keywords": [],
    "priority_domains": [],
    "nudge_enabled": True,
}

CONFIG_PATH = Path("config.yaml")


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    """Load and validate config.yaml. Raises ValueError on invalid config."""
    if not path.exists():
        raise FileNotFoundError(f"config.yaml not found at {path.resolve()}")

    try:
        raw = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise ValueError(f"config.yaml parse error: {e}") from e

    if not isinstance(raw, dict):
        raise ValueError("config.yaml must be a YAML mapping (key: value pairs)")

    # Check required keys
    missing = REQUIRED_KEYS - set(raw.keys())
    if missing:
        raise ValueError(
            f"config.yaml missing required key(s): {', '.join(sorted(missing))}. "
            f"Valid values for 'delivery': {', '.join(sorted(VALID_DELIVERY))}"
        )

    # Validate delivery value
    delivery = raw.get("delivery")
    if delivery not in VALID_DELIVERY:
        raise ValueError(
            f"config.yaml: delivery='{delivery}' is invalid. "
            f"Must be one of: {', '.join(sorted(VALID_DELIVERY))}"
        )

    # Warn on unknown keys
    known_keys = REQUIRED_KEYS | set(OPTIONAL_DEFAULTS.keys())
    for key in raw:
        if key not in known_keys:
            logger.warning("config.yaml: unknown key '%s' (ignored)", key)

    # Apply defaults for optional keys
    config = {**OPTIONAL_DEFAULTS, **raw}
    return config


def validate_env() -> None:
    """Validate required environment variables. Raises ValueError if missing."""
    required_env = [
        "GOOGLE_CLIENT_ID",
        "GOOGLE_CLIENT_SECRET",
        "GOOGLE_REFRESH_TOKEN",
        "GMAIL_ADDRESS",
        "GMAIL_APP_PASSWORD",
        "ANTHROPIC_API_KEY",
        "TIMEZONE",
    ]
    missing = [k for k in required_env if not os.getenv(k)]
    if missing:
        raise ValueError(
            f"Missing required environment variable(s): {', '.join(missing)}. "
            "Check your .env file or Railway environment settings."
        )
