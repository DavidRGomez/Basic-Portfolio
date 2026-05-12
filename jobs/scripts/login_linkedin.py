"""One-time interactive login to LinkedIn. Saves the session state so the
linkedin source can scrape search results headlessly without re-authenticating.

Run:  python scripts/login_linkedin.py
"""
from __future__ import annotations

from pathlib import Path

from jobsearch.config import CREDENTIALS_DIR, ensure_dirs

STATE_FILE = CREDENTIALS_DIR / "linkedin_state.json"


def main() -> None:
    ensure_dirs()
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False)
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto("https://www.linkedin.com/login")
        print("Log in manually in the opened browser. When you see your feed, press Enter here.")
        input()
        ctx.storage_state(path=str(STATE_FILE))
        print(f"Saved session to {STATE_FILE}")
        browser.close()


if __name__ == "__main__":
    main()
