from __future__ import annotations

import random
import time
from typing import List
from urllib.parse import quote_plus

from ..config import CREDENTIALS_DIR, SearchCriteria
from ..models import Job

STATE_FILE = CREDENTIALS_DIR / "linkedin_state.json"
SEARCH_URL = (
    "https://www.linkedin.com/jobs/search/"
    "?keywords={kw}&f_WT=2&f_TPR=r{seconds}&location=United%20States"
)


def _polite_sleep() -> None:
    time.sleep(random.uniform(3.0, 7.0))


def fetch(criteria: SearchCriteria) -> List[Job]:
    """Scrape LinkedIn job search results using a persisted login session.

    You must run `python scripts/login_linkedin.py` once to create the session.
    This function never auto-applies — it only collects titles/URLs to feed
    the tailor + manual-apply workflow.
    """
    if not STATE_FILE.exists():
        print("[linkedin] session not found; run scripts/login_linkedin.py first")
        return []

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("[linkedin] playwright not installed; pip install playwright && playwright install chromium")
        return []

    seconds = criteria.posted_within_days * 24 * 3600
    out: List[Job] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(storage_state=str(STATE_FILE))
        page = context.new_page()

        for title in criteria.target_titles or ["Software Engineer"]:
            url = SEARCH_URL.format(kw=quote_plus(title), seconds=seconds)
            page.goto(url, wait_until="domcontentloaded")
            _polite_sleep()
            cards = page.query_selector_all("div.job-card-container, li.jobs-search-results__list-item")
            for card in cards[: criteria.per_source_limit]:
                try:
                    a = card.query_selector("a")
                    href = a.get_attribute("href") if a else None
                    if not href:
                        continue
                    job_url = href.split("?")[0]
                    job_title = (card.query_selector(".job-card-list__title") or a).inner_text().strip()
                    company_el = card.query_selector(".job-card-container__primary-description, .job-card-container__company-name")
                    company = company_el.inner_text().strip() if company_el else ""
                    loc_el = card.query_selector(".job-card-container__metadata-item")
                    loc = loc_el.inner_text().strip() if loc_el else ""
                except Exception:
                    continue

                out.append(
                    Job(
                        job_id=Job.make_id("linkedin", company, job_title, job_url),
                        source="linkedin",
                        company=company,
                        title=job_title,
                        url=job_url,
                        description="",  # filled in on detail fetch
                        location=loc,
                        remote=True,
                    )
                )
            _polite_sleep()

        # Hydrate descriptions for top-N
        for job in out[:20]:
            try:
                page.goto(job.url, wait_until="domcontentloaded")
                _polite_sleep()
                desc_el = page.query_selector(".jobs-description-content, .description__text")
                if desc_el:
                    job.description = desc_el.inner_text()
            except Exception:
                continue

        browser.close()

    return out
