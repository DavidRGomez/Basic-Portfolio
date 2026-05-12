from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


JobStatus = Literal[
    "new",
    "filtered_out",
    "tailored",
    "applied",
    "responded",
    "rejected",
    "interview",
    "offer",
    "closed",
]

ResponseKind = Literal[
    "none",
    "confirmation",
    "rejection",
    "interview_request",
    "recruiter_outreach",
    "take_home",
    "offer",
    "other",
]


class Job(BaseModel):
    job_id: str
    source: str
    company: str
    title: str
    url: str
    description: str = ""
    location: str = ""
    remote: bool = False
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str = "USD"
    salary_unknown: bool = False
    posted_at: Optional[datetime] = None
    fetched_at: datetime = Field(default_factory=datetime.utcnow)
    score: float = 0.0

    @staticmethod
    def make_id(source: str, company: str, title: str, url: str) -> str:
        key = f"{source}|{company.lower().strip()}|{title.lower().strip()}|{url}"
        return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


class Application(BaseModel):
    job: Job
    status: JobStatus = "new"
    tailored_at: Optional[datetime] = None
    applied_at: Optional[datetime] = None
    last_response_at: Optional[datetime] = None
    response_kind: ResponseKind = "none"
    notes: str = ""
