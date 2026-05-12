from __future__ import annotations

from datetime import datetime
from typing import List

import httpx
from bs4 import BeautifulSoup

from ..config import SearchCriteria
from ..models import Job

API = "https://remotive.com/api/remote-jobs"


def _strip_html(html: str) -> str:
    return BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)


def fetch(criteria: SearchCriteria) -> List[Job]:
    out: List[Job] = []
    for title in criteria.target_titles or [""]:
        params = {"limit": criteria.per_source_limit}
        if title:
            params["search"] = title
        r = httpx.get(API, params=params, timeout=30)
        r.raise_for_status()
        for item in r.json().get("jobs", []):
            posted = item.get("publication_date")
            try:
                posted_at = datetime.fromisoformat(posted.replace("Z", "+00:00")) if posted else None
            except Exception:
                posted_at = None
            url = item.get("url", "")
            company = item.get("company_name", "")
            job_title = item.get("title", "")
            out.append(
                Job(
                    job_id=Job.make_id("remotive", company, job_title, url),
                    source="remotive",
                    company=company,
                    title=job_title,
                    url=url,
                    description=_strip_html(item.get("description", "")),
                    location=item.get("candidate_required_location", "Remote"),
                    remote=True,
                    posted_at=posted_at,
                )
            )
    return out
