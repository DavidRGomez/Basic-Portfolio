from __future__ import annotations

from datetime import datetime
from typing import List

import httpx
from bs4 import BeautifulSoup

from ..config import SearchCriteria
from ..models import Job

API = "https://remoteok.com/api"
UA = "Mozilla/5.0 (compatible; jobsearch/0.1; +https://github.com/davidrgomez)"


def _strip_html(html: str) -> str:
    return BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)


def fetch(criteria: SearchCriteria) -> List[Job]:
    r = httpx.get(API, headers={"User-Agent": UA}, timeout=30)
    r.raise_for_status()
    data = r.json()
    # First element is metadata.
    items = data[1:] if data and isinstance(data[0], dict) and "legal" in data[0] else data

    titles_lc = [t.lower() for t in criteria.target_titles] if criteria.target_titles else None
    out: List[Job] = []
    for item in items[: criteria.per_source_limit * 4]:
        title = item.get("position") or item.get("title") or ""
        if titles_lc and not any(t in title.lower() for t in titles_lc):
            continue
        company = item.get("company", "")
        url = item.get("url", "") or item.get("apply_url", "")
        posted_raw = item.get("date") or item.get("epoch")
        try:
            if isinstance(posted_raw, (int, float)):
                posted_at = datetime.utcfromtimestamp(posted_raw)
            elif posted_raw:
                posted_at = datetime.fromisoformat(str(posted_raw).replace("Z", "+00:00"))
            else:
                posted_at = None
        except Exception:
            posted_at = None
        salary_min = item.get("salary_min")
        salary_max = item.get("salary_max")
        out.append(
            Job(
                job_id=Job.make_id("remoteok", company, title, url),
                source="remoteok",
                company=company,
                title=title,
                url=url,
                description=_strip_html(item.get("description", "")),
                location=item.get("location", "Remote"),
                remote=True,
                salary_min=int(salary_min) if salary_min else None,
                salary_max=int(salary_max) if salary_max else None,
                posted_at=posted_at,
            )
        )
        if len(out) >= criteria.per_source_limit:
            break
    return out
