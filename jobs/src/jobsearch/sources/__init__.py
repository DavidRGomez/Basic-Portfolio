from __future__ import annotations

from typing import Callable, Dict, List

from ..config import SearchCriteria
from ..models import Job
from . import adzuna, indeed, linkedin, remoteok, remotive, weworkremotely

FetchFn = Callable[[SearchCriteria], List[Job]]

REGISTRY: Dict[str, FetchFn] = {
    "remotive": remotive.fetch,
    "remoteok": remoteok.fetch,
    "weworkremotely": weworkremotely.fetch,
    "adzuna": adzuna.fetch,
    "linkedin": linkedin.fetch,
    "indeed": indeed.fetch,
}


def fetch_all(criteria: SearchCriteria, only: list[str] | None = None) -> list[Job]:
    sources = only if only else criteria.sources
    out: list[Job] = []
    for name in sources:
        fn = REGISTRY.get(name)
        if not fn:
            continue
        try:
            out.extend(fn(criteria))
        except Exception as exc:  # noqa: BLE001 — log and continue
            print(f"[{name}] failed: {exc}")
    return out
