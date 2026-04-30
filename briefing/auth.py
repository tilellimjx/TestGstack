"""
Google OAuth2 flow for Calendar + Gmail read access.

Run locally once to get GOOGLE_REFRESH_TOKEN, then paste into Railway env vars.
Usage: python briefing/auth.py
"""
import json
import os
from pathlib import Path

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/gmail.readonly",
]

CREDENTIALS_FILE = "credentials.json"
TOKEN_FILE = "token.json"


def get_credentials() -> Credentials:
    """Return valid credentials, refreshing or re-authorizing as needed."""
    creds = None

    # Try building from Railway env vars (deployed path)
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    refresh_token = os.getenv("GOOGLE_REFRESH_TOKEN")

    if client_id and client_secret and refresh_token:
        creds = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret,
            scopes=SCOPES,
        )

    # Fall back to local token.json (local dev path)
    elif Path(TOKEN_FILE).exists():
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    # Refresh if expired
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        if Path(TOKEN_FILE).exists():
            Path(TOKEN_FILE).write_text(creds.to_json())

    # Full OAuth flow (local dev only)
    if not creds or not creds.valid:
        if not Path(CREDENTIALS_FILE).exists():
            raise FileNotFoundError(
                f"{CREDENTIALS_FILE} not found. Download from Google Cloud Console "
                "and place in the project root."
            )
        flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
        creds = flow.run_local_server(port=0)
        Path(TOKEN_FILE).write_text(creds.to_json())
        print(f"\nRefresh token: {creds.refresh_token}")
        print("Copy this value into GOOGLE_REFRESH_TOKEN in Railway env vars.\n")

    return creds


def get_calendar_service(creds: Credentials | None = None):
    """Return an authorized Google Calendar API service."""
    if creds is None:
        creds = get_credentials()
    return build("calendar", "v3", credentials=creds)


if __name__ == "__main__":
    creds = get_credentials()
    print("Auth successful.")
    token_data = json.loads(creds.to_json())
    print(f"Refresh token: {token_data.get('refresh_token', '(already stored)')}")
