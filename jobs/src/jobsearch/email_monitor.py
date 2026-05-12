from __future__ import annotations

import base64
from datetime import datetime
from pathlib import Path
from typing import Optional

from .config import env, require_env
from .models import Application
from .storage import load_candidates, update_application
from .tailor import classify_email

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
LABEL_PREFIX = "jobs/"


def _gmail_service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    token_path = Path(require_env("GMAIL_TOKEN_JSON"))
    if not token_path.exists():
        raise RuntimeError(
            f"Gmail token missing at {token_path}. Run scripts/setup_gmail.py first."
        )
    creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    return build("gmail", "v1", credentials=creds)


def _ensure_label(service, name: str) -> str:
    labels = service.users().labels().list(userId="me").execute().get("labels", [])
    for l in labels:
        if l["name"] == name:
            return l["id"]
    created = service.users().labels().create(
        userId="me",
        body={"name": name, "labelListVisibility": "labelShow", "messageListVisibility": "show"},
    ).execute()
    return created["id"]


def _body_text(payload) -> str:
    if not payload:
        return ""
    if "data" in payload.get("body", {}):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
    text_parts = []
    for part in payload.get("parts", []) or []:
        mime = part.get("mimeType", "")
        if mime == "text/plain" and "data" in part.get("body", {}):
            text_parts.append(base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace"))
        elif "parts" in part:
            text_parts.append(_body_text(part))
    return "\n".join(text_parts)


def _header(headers, name: str) -> str:
    for h in headers or []:
        if h["name"].lower() == name.lower():
            return h["value"]
    return ""


def check(*, limit: int = 25, query: str = "newer_than:14d -label:jobs/processed") -> list[dict]:
    """Scan recent inbox messages, classify, label, and update the local store + sheet rows."""
    service = _gmail_service()
    processed_label = _ensure_label(service, "jobs/processed")

    apps = load_candidates()
    companies = sorted({app.job.company for app in apps.values() if app.job.company})
    by_company = {app.job.company.lower(): app for app in apps.values()}

    msgs_resp = service.users().messages().list(
        userId="me", q=query, maxResults=limit
    ).execute()
    msg_ids = [m["id"] for m in msgs_resp.get("messages", [])]

    results: list[dict] = []
    for msg_id in msg_ids:
        msg = service.users().messages().get(
            userId="me", id=msg_id, format="full"
        ).execute()
        headers = msg["payload"].get("headers", [])
        subject = _header(headers, "Subject")
        sender = _header(headers, "From")
        body = _body_text(msg["payload"])[:5000]

        classification = classify_email(subject, body, companies)
        kind = classification.get("kind", "other")
        company = (classification.get("company") or "").strip().lower()

        target_app: Optional[Application] = by_company.get(company)
        if target_app is None:
            # Heuristic: try to match by sender domain
            for c, app in by_company.items():
                if c and c.split()[0] in sender.lower():
                    target_app = app
                    break

        kind_label = _ensure_label(service, f"{LABEL_PREFIX}{kind}")
        service.users().messages().modify(
            userId="me",
            id=msg_id,
            body={"addLabelIds": [kind_label, processed_label]},
        ).execute()

        if target_app:
            target_app.last_response_at = datetime.utcnow()
            target_app.response_kind = kind  # type: ignore[assignment]
            if kind == "rejection":
                target_app.status = "rejected"
            elif kind == "interview_request":
                target_app.status = "interview"
            elif kind == "offer":
                target_app.status = "offer"
            elif target_app.status == "applied":
                target_app.status = "responded"
            target_app.notes = (target_app.notes + "\n" + classification.get("summary", "")).strip()
            update_application(target_app)

        results.append({
            "id": msg_id,
            "subject": subject,
            "from": sender,
            "kind": kind,
            "matched_company": target_app.job.company if target_app else None,
        })

    return results
