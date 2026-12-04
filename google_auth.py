"""Google sign-in (OAuth) and API clients for Calendar and Gmail.

Scopes are deliberately narrow:
  - calendar.events : read/create/change/delete calendar events
  - gmail.readonly  : read and search mail
  - gmail.compose   : create DRAFTS (Dot can never send an email by itself)
"""
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

import config

SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]


def get_credentials():
    creds = None
    if config.TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(config.TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not config.CREDENTIALS_FILE.exists():
                raise FileNotFoundError(
                    f"credentials.json not found at {config.CREDENTIALS_FILE}. "
                    "See README.md, step 3 (Google setup)."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(config.CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0, prompt="consent")
        config.TOKEN_FILE.write_text(creds.to_json())
    return creds


# google API clients are not thread-safe, so build a fresh one per call.
def calendar_service():
    return build("calendar", "v3", credentials=get_credentials(), cache_discovery=False)


def gmail_service():
    return build("gmail", "v1", credentials=get_credentials(), cache_discovery=False)
