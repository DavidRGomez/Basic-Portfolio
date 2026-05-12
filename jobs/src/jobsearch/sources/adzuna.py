from __future__ import annotations

from datetime import datetime
from typing import List

import httpx

from ..config import SearchCriteria, env
from ..models import Job

BASE = "https://api.adzuna.com/v1/api/jobs/{country}/search/1"


def fetch(criteria: SearchCriteria) -> List[Job]:
    app_id = env("ADZUNA_APP_ID")
    app_key = env("ADZUNA_APP_KEY")
    if not app_id or not app_key:
        return []

    country = "us" if criteria.locations_us_only else "us"
    url = BASE.format(country=country)
    out: List[Job] = []

    for title in criteria.target_titles or [""]:
        params = {
            "app_id": app_id,
            "app_key": app_key,
            "results_per_page": min(criteria.per_source_limit, 50),
            "what": title,
            "salary_min": criteria.min_salary_usd,
            "max_days_old": criteria.posted_within_days,
            "content-type": "application/json",
        }
        if criteria.remote_only:
            params["what_or"] = "remote"

        r = httpx.get(url, params=params, timeout=30)
        if r.status_code != 200:
            continue
        for item in r.json().get("results", []):
            company = (item.get("company") or {}).get("display_name", "")
            job_title = item.get("title", "")
            link = item.get("redirect_url", "")
            loc = (item.get("location") or {}).get("display_name", "")
            posted = item.get("created")
            try:
                posted_at = datetime.fromisoformat(posted.replace("Z", "+00:00")) if posted else None
            except Exception:
                posted_at = None
            salary_min = item.get("salary_min")
            salary_max = item.get("salary_max")
            out.append(
                Job(
                    job_id=Job.make_id("adzuna", company, job_title, link),
                    source="adzuna",
                    company=company,
                    title=job_title,
                    url=link,
                    description=item.get("description", ""),
                    location=loc,
                    remote="remote" in (loc + " " + job_title).lower(),
                    salary_min=int(salary_min) if salary_min else None,
                    salary_max=int(salary_max) if salary_max else None,
                    posted_at=posted_at,
                )
            )
    return out
