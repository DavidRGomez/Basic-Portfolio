from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Optional

from .config import env, require_env
from .models import Application
from .storage import load_candidates

HEADERS = [
    "job_id",
    "source",
    "company",
    "title",
    "url",
    "location",
    "remote",
    "salary_min",
    "salary_max",
    "score",
    "posted_at",
    "status",
    "tailored_at",
    "applied_at",
    "last_response_at",
    "response_kind",
    "notes",
]


def _open_sheet():
    import gspread
    from google.oauth2.service_account import Credentials

    sa_path = require_env("GOOGLE_SERVICE_ACCOUNT_JSON")
    sheet_id = require_env("GOOGLE_SHEET_ID")
    creds = Credentials.from_service_account_file(
        sa_path,
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    gc = gspread.authorize(creds)
    sh = gc.open_by_key(sheet_id)
    try:
        ws = sh.worksheet("applications")
    except Exception:
        ws = sh.add_worksheet(title="applications", rows=2000, cols=len(HEADERS))
        ws.update("A1", [HEADERS])
    return ws


def _app_to_row(app: Application) -> list:
    j = app.job
    return [
        j.job_id,
        j.source,
        j.company,
        j.title,
        j.url,
        j.location,
        "yes" if j.remote else "no",
        j.salary_min or "",
        j.salary_max or "",
        round(j.score, 3),
        j.posted_at.isoformat() if j.posted_at else "",
        app.status,
        app.tailored_at.isoformat() if app.tailored_at else "",
        app.applied_at.isoformat() if app.applied_at else "",
        app.last_response_at.isoformat() if app.last_response_at else "",
        app.response_kind,
        app.notes,
    ]


def push() -> int:
    """Push all local candidates to the Sheet, upserting by job_id."""
    ws = _open_sheet()
    existing = ws.get_all_values()
    header = existing[0] if existing else []
    if header != HEADERS:
        ws.update("A1", [HEADERS])
        existing_rows = {}
    else:
        existing_rows = {
            row[0]: idx + 2  # 1-indexed + header
            for idx, row in enumerate(existing[1:])
            if row
        }

    apps = load_candidates()
    updates_payload = []
    appends = []
    for app in apps.values():
        row = _app_to_row(app)
        if app.job.job_id in existing_rows:
            r = existing_rows[app.job.job_id]
            updates_payload.append({"range": f"A{r}", "values": [row]})
        else:
            appends.append(row)

    if updates_payload:
        ws.batch_update(updates_payload, value_input_option="RAW")
    if appends:
        ws.append_rows(appends, value_input_option="RAW")

    return len(apps)


def pull_status_for(job_id: str) -> Optional[dict]:
    ws = _open_sheet()
    cell = ws.find(job_id)
    if not cell:
        return None
    row = ws.row_values(cell.row)
    return dict(zip(HEADERS, row + [""] * (len(HEADERS) - len(row))))
