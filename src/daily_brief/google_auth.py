from __future__ import annotations

import pickle
import os
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/tasks.readonly",
    "https://www.googleapis.com/auth/chat.messages.readonly",
]


def get_credentials(
    credentials_file: str = "credentials.json",
    token_file: str = "token.pickle",
) -> Credentials:
    creds: Credentials | None = None

    if os.path.exists(token_file):
        with open(token_file, "rb") as t:
            creds = pickle.load(t)

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    elif not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(credentials_file, SCOPES)
        creds = flow.run_local_server(port=0)

        with open(token_file, "wb") as t:
            pickle.dump(creds, t)

    return creds
