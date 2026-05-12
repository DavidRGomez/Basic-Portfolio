from __future__ import annotations

from datetime import datetime
from typing import List

import feedparser

from ..config import SearchCriteria
from ..models import Job

FEEDS = [
    "https://weworkremotely.com/categories/remote-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-full-stack-programming-jobs.rss",
    "https://weworkremotely.com/categories/remote-front-end-programming-jobs.rss",
]


def fetch(criteria: SearchCriteria) -> List[Job]:
    out: List[Job] = []
    titles_lc = [t.lower() for t in criteria.target_titles] if criteria.target_titles else None

    for feed_url in FEEDS:
        parsed = feedparser.parse(feed_url)
        for entry in parsed.entries[: criteria.per_source_limit]:
            title_full = entry.get("title", "")
            # WWR titles are typically "Company: Job Title"
            if ":" in title_full:
                company, _, title = title_full.partition(":")
                company, title = company.strip(), title.strip()
            else:
                company, title = "", title_full

            if titles_lc and not any(t in title.lower() for t in titles_lc):
                continue

            url = entry.get("link", "")
            description = entry.get("summary", "")
            try:
                posted_at = datetime(*entry.published_parsed[:6]) if entry.get("published_parsed") else None
            except Exception:
                posted_at = None

            out.append(
                Job(
                    job_id=Job.make_id("weworkremotely", company, title, url),
                    source="weworkremotely",
                    company=company,
                    title=title,
                    url=url,
                    description=description,
                    location="Remote",
                    remote=True,
                    posted_at=posted_at,
                )
            )
    return out
