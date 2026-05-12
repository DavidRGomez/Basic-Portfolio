from datetime import datetime, timedelta, timezone

from jobsearch.config import SearchCriteria
from jobsearch.filters import (
    apply_filters,
    dedupe,
    extract_salary,
    is_remote,
    score_keywords,
)
from jobsearch.models import Job


def make_job(**overrides) -> Job:
    defaults = dict(
        job_id="x",
        source="test",
        company="Acme",
        title="Software Engineer",
        url="https://example.com/x",
        description="React TypeScript role.",
        location="Remote",
        remote=True,
        salary_min=120_000,
        salary_max=150_000,
        posted_at=datetime.now(timezone.utc),
    )
    defaults.update(overrides)
    return Job(**defaults)


def test_extract_salary_range():
    lo, hi = extract_salary("Pay range: $120,000 - $160,000 per year")
    assert lo == 120_000
    assert hi == 160_000


def test_extract_salary_k_shorthand():
    lo, hi = extract_salary("Compensation: $130k-$170k")
    assert lo == 130_000
    assert hi == 170_000


def test_extract_salary_hourly():
    lo, hi = extract_salary("Rate is $60/hour W2.")
    assert lo == 60 * 2080
    assert hi == 60 * 2080


def test_is_remote_from_text():
    j = make_job(remote=False, location="Anywhere", description="100% remote, work from home")
    assert is_remote(j) is True


def test_score_keywords():
    j = make_job(description="Looking for React, Node, Python skills.")
    s = score_keywords(j, ["react", "node", "rust"])
    assert 0.5 < s < 1.0


def test_apply_filters_drops_low_salary():
    crit = SearchCriteria(min_salary_usd=110_000, posted_within_days=30, target_titles=["Engineer"])
    high = make_job(job_id="hi", salary_min=120_000, salary_max=140_000)
    low = make_job(job_id="lo", salary_min=70_000, salary_max=90_000)
    kept = apply_filters([high, low], crit)
    ids = {j.job_id for j in kept}
    assert "hi" in ids
    assert "lo" not in ids


def test_apply_filters_drops_non_remote():
    crit = SearchCriteria(
        min_salary_usd=110_000, posted_within_days=30, target_titles=["Engineer"], remote_only=True
    )
    remote = make_job(job_id="r")
    onsite = make_job(
        job_id="o",
        remote=False,
        location="New York, NY",
        description="In-office full-time required.",
    )
    kept = apply_filters([remote, onsite], crit)
    ids = {j.job_id for j in kept}
    assert "r" in ids
    assert "o" not in ids


def test_apply_filters_drops_stale():
    crit = SearchCriteria(min_salary_usd=110_000, posted_within_days=3, target_titles=["Engineer"])
    fresh = make_job(job_id="f")
    stale = make_job(job_id="s", posted_at=datetime.now(timezone.utc) - timedelta(days=30))
    kept = apply_filters([fresh, stale], crit)
    ids = {j.job_id for j in kept}
    assert "f" in ids
    assert "s" not in ids


def test_dedupe():
    a = make_job(job_id="dup")
    b = make_job(job_id="dup")
    c = make_job(job_id="other")
    assert len(dedupe([a, b, c])) == 2


def test_salary_unknown_flag():
    crit = SearchCriteria(min_salary_usd=110_000, posted_within_days=30, target_titles=["Engineer"])
    no_salary = make_job(
        job_id="ns", salary_min=None, salary_max=None, description="Great team, fun product."
    )
    kept = apply_filters([no_salary], crit)
    assert len(kept) == 1
    assert kept[0].salary_unknown is True
