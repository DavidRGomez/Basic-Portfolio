from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Iterable, List

from .config import SearchCriteria
from .models import Job

SALARY_RE = re.compile(
    r"\$?\s?(\d{2,3})(?:,(\d{3}))?(?:[kK])?\s?[-–to]+\s?\$?\s?(\d{2,3})(?:,(\d{3}))?(?:[kK])?",
)
HOURLY_RE = re.compile(r"\$\s?(\d{2,3})(?:\.\d+)?\s?(?:/|per)\s?(?:hr|hour)", re.I)


def _parse_number(whole: str, thousands: str | None) -> int:
    raw = whole + (thousands or "")
    n = int(raw)
    return n * 1000 if n < 1000 else n


def extract_salary(text: str) -> tuple[int | None, int | None]:
    if not text:
        return (None, None)
    if m := SALARY_RE.search(text):
        lo = _parse_number(m.group(1), m.group(2))
        hi = _parse_number(m.group(3), m.group(4))
        # Heuristic: numbers < 500 are likely $k shorthand
        if lo < 500:
            lo *= 1000
        if hi < 500:
            hi *= 1000
        return (lo, hi)
    if m := HOURLY_RE.search(text):
        hourly = int(m.group(1))
        annual = hourly * 2080
        return (annual, annual)
    return (None, None)


def is_remote(job: Job) -> bool:
    if job.remote:
        return True
    blob = f"{job.location} {job.title} {job.description[:1000]}".lower()
    return any(k in blob for k in ("remote", "work from home", "wfh", "anywhere"))


def is_us_eligible(job: Job, us_only: bool) -> bool:
    if not us_only:
        return True
    blob = f"{job.location} {job.description[:500]}".lower()
    # Exclude obvious non-US-only postings
    excluded_markers = ("emea only", "europe only", "uk only", "eu only", "apac only")
    if any(m in blob for m in excluded_markers):
        return False
    return True


def score_keywords(job: Job, keywords: list[str]) -> float:
    if not keywords:
        return 0.0
    blob = f"{job.title} {job.description}".lower()
    hits = sum(1 for k in keywords if k.lower() in blob)
    return hits / max(len(keywords), 1)


def matches_titles(job: Job, titles: list[str]) -> bool:
    if not titles:
        return True
    t = job.title.lower()
    return any(target.lower() in t or t in target.lower() for target in titles)


def recent_enough(job: Job, days: int) -> bool:
    if job.posted_at is None:
        return True
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    posted = job.posted_at
    if posted.tzinfo is None:
        posted = posted.replace(tzinfo=timezone.utc)
    return posted >= cutoff


def apply_filters(jobs: Iterable[Job], criteria: SearchCriteria) -> List[Job]:
    kept: List[Job] = []
    excluded_lc = {c.lower() for c in criteria.excluded_companies}

    for job in jobs:
        if job.company.lower() in excluded_lc:
            continue
        if criteria.remote_only and not is_remote(job):
            continue
        if not is_us_eligible(job, criteria.locations_us_only):
            continue
        if not matches_titles(job, criteria.target_titles):
            continue
        if not recent_enough(job, criteria.posted_within_days):
            continue

        # Salary check
        if job.salary_min is None and job.salary_max is None:
            lo, hi = extract_salary(job.description)
            if lo or hi:
                job.salary_min, job.salary_max = lo, hi
            else:
                job.salary_unknown = True

        salary_top = job.salary_max or job.salary_min
        if salary_top is not None and salary_top < criteria.min_salary_usd:
            continue

        job.score = score_keywords(job, criteria.keywords_boost)
        kept.append(job)

    kept.sort(key=lambda j: (j.score, j.salary_max or 0), reverse=True)
    return kept


def dedupe(jobs: Iterable[Job]) -> List[Job]:
    seen: set[str] = set()
    out: List[Job] = []
    for j in jobs:
        if j.job_id in seen:
            continue
        seen.add(j.job_id)
        out.append(j)
    return out
