from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from .config import APPLICATIONS_DIR, OUTPUT_DIR, ensure_dirs
from .models import Application, Job

CANDIDATES_PATH = OUTPUT_DIR / "candidates.json"


def _json_default(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Cannot serialize {type(obj)!r}")


def load_candidates() -> Dict[str, Application]:
    ensure_dirs()
    if not CANDIDATES_PATH.exists():
        return {}
    raw = json.loads(CANDIDATES_PATH.read_text())
    return {jid: Application.model_validate(item) for jid, item in raw.items()}


def save_candidates(apps: Dict[str, Application]) -> None:
    ensure_dirs()
    serial = {jid: app.model_dump() for jid, app in apps.items()}
    CANDIDATES_PATH.write_text(json.dumps(serial, indent=2, default=_json_default))


def merge_jobs(new_jobs: Iterable[Job]) -> Dict[str, Application]:
    """Merge newly-found jobs into the candidates store. New jobs only — existing
    rows are preserved with their status."""
    apps = load_candidates()
    for job in new_jobs:
        if job.job_id in apps:
            continue
        apps[job.job_id] = Application(job=job)
    save_candidates(apps)
    return apps


def get_application(job_id: str) -> Optional[Application]:
    return load_candidates().get(job_id)


def update_application(app: Application) -> None:
    apps = load_candidates()
    apps[app.job.job_id] = app
    save_candidates(apps)


def application_dir(job_id: str) -> Path:
    path = APPLICATIONS_DIR / job_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def list_applications() -> List[Application]:
    return list(load_candidates().values())
