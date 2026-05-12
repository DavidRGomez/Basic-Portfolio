from __future__ import annotations

import random
import time
from typing import List
from urllib.parse import quote_plus

from ..config import CREDENTIALS_DIR, SearchCriteria
from ..models import Job

STATE_FILE = CREDENTIALS_DIR / "indeed_state.json"
SEARCH_URL = "https://www.indeed.com/jobs?q={kw}&sc=0kf%3Aattr%28DSQF7%29%3B&fromage={days}"


def _polite_sleep() -> None:
    time.sleep(random.uniform(4.0, 9.0))


def fetch(criteria: SearchCriteria) -> List[Job]:
    if not STATE_FILE.exists():
        print("[indeed] session not found; run scripts/login_indeed.py first")
        return []

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[indeed] playwright not installed")
        return []

    out: List[Job] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(storage_state=str(STATE_FILE))
        page = context.new_page()

        for title in criteria.target_titles or ["Software Engineer"]:
            url = SEARCH_URL.format(kw=quote_plus(title + " remote"), days=criteria.posted_within_days)
            page.goto(url, wait_until="domcontentloaded")
            _polite_sleep()
            cards = page.query_selector_all("a.tapItem, div.job_seen_beacon")
            for card in cards[: criteria.per_source_limit]:
                try:
                    href = card.get_attribute("href")
                    if href and not href.startswith("http"):
                        href = "https://www.indeed.com" + href
                    job_title_el = card.query_selector("h2.jobTitle span")
                    job_title = job_title_el.inner_text().strip() if job_title_el else ""
                    company_el = card.query_selector(".companyName, span.companyName")
                    company = company_el.inner_text().strip() if company_el else ""
                    loc_el = card.query_selector(".companyLocation")
                    loc = loc_el.inner_text().strip() if loc_el else ""
                except Exception:
                    continue
                if not (job_title and href):
                    continue
                out.append(
                    Job(
                        job_id=Job.make_id("indeed", company, job_title, href),
                        source="indeed",
                        company=company,
                        title=job_title,
                        url=href,
                        location=loc,
                        remote="remote" in loc.lower(),
                    )
                )
            _polite_sleep()

        browser.close()

    return out
