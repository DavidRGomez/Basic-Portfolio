"""One-time Gmail OAuth setup.

Prerequisites:
  1. In Google Cloud Console, create OAuth client credentials (Desktop app)
     for a project with the Gmail API enabled.
  2. Download the JSON and save it to credentials/gmail_client_secret.json
  3. Run:  python scripts/setup_gmail.py

This will open a browser, ask you to grant Gmail modify access, and write a
token file to credentials/gmail_token.json. After that the email-check command
will work without further prompts.
"""
from __future__ import annotations

from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

from jobsearch.config import CREDENTIALS_DIR, ensure_dirs

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
CLIENT_SECRET = CREDENTIALS_DIR / "gmail_client_secret.json"
TOKEN_PATH = CREDENTIALS_DIR / "gmail_token.json"


def main() -> None:
    ensure_dirs()
    if not CLIENT_SECRET.exists():
        raise SystemExit(
            f"Missing {CLIENT_SECRET}. Download OAuth client JSON from "
            "Google Cloud Console (Desktop app type) and place it there."
        )
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES)
    creds = flow.run_local_server(port=0)
    TOKEN_PATH.write_text(creds.to_json())
    print(f"Saved token to {TOKEN_PATH}")


if __name__ == "__main__":
    main()
