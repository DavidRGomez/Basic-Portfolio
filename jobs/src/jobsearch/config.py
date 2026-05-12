from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
OUTPUT_DIR = REPO_ROOT / "output"
CREDENTIALS_DIR = REPO_ROOT / "credentials"
APPLICATIONS_DIR = OUTPUT_DIR / "applications"
RECRUITERS_DIR = OUTPUT_DIR / "recruiter_drafts"
CONFIG_PATH = REPO_ROOT / "config.yaml"


class SearchCriteria(BaseModel):
    target_titles: List[str] = []
    remote_only: bool = True
    min_salary_usd: int = 110_000
    min_hourly_usd: int = 53
    excluded_companies: List[str] = []
    keywords_boost: List[str] = []
    locations_us_only: bool = True
    posted_within_days: int = 7
    sources: List[str] = ["remotive", "remoteok", "weworkremotely"]
    per_source_limit: int = 50


@lru_cache(maxsize=1)
def load_criteria() -> SearchCriteria:
    if not CONFIG_PATH.exists():
        return SearchCriteria()
    with CONFIG_PATH.open() as f:
        raw = yaml.safe_load(f) or {}
    return SearchCriteria(**raw)


def load_env() -> None:
    load_dotenv(REPO_ROOT / ".env")


def env(name: str, default: str = "") -> str:
    load_env()
    return os.environ.get(name, default)


def require_env(name: str) -> str:
    value = env(name)
    if not value:
        raise RuntimeError(
            f"{name} is not set. Copy .env.example to .env and fill it in."
        )
    return value


def ensure_dirs() -> None:
    for path in (DATA_DIR, OUTPUT_DIR, APPLICATIONS_DIR, RECRUITERS_DIR, CREDENTIALS_DIR):
        path.mkdir(parents=True, exist_ok=True)
