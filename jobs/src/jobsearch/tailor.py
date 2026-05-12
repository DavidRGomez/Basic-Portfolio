from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from .config import DATA_DIR, require_env
from .models import Application, Job
from .storage import application_dir, update_application

MASTER_RESUME_PATH = DATA_DIR / "master_resume.md"
PROFILE_PATH = DATA_DIR / "profile.yaml"

TAILOR_MODEL = "claude-sonnet-4-6"
CLASSIFY_MODEL = "claude-haiku-4-5-20251001"

SYSTEM_PROMPT = """You are an expert technical recruiter and resume writer. Given a candidate's master resume and a single job description, produce:

1. A tailored resume in markdown that reorders, reweights, and rephrases the candidate's existing experience to match the job description. Do NOT invent skills, employers, dates, or accomplishments the candidate does not have. Prefer the candidate's exact phrasings when they fit.
2. A one-page cover letter in markdown, personal and specific to this role. Reference 1-2 concrete things from the job description and 1-2 concrete things from the candidate's background. No fluff, no generic enthusiasm. 250-350 words.

Output strictly as two fenced sections in this exact format:

===RESUME===
<tailored resume markdown>
===COVER_LETTER===
<cover letter markdown>
===END===
"""

SECTION_RE = re.compile(
    r"===RESUME===\s*(?P<resume>.*?)\s*===COVER_LETTER===\s*(?P<cover>.*?)\s*===END===",
    re.S,
)


def load_master_resume() -> str:
    if not MASTER_RESUME_PATH.exists():
        raise FileNotFoundError(
            f"Master resume not found at {MASTER_RESUME_PATH}. "
            "Create it from data/master_resume.md.example and paste your content."
        )
    return MASTER_RESUME_PATH.read_text()


def _client():
    from anthropic import Anthropic

    return Anthropic(api_key=require_env("ANTHROPIC_API_KEY"))


def tailor_for_job(app: Application, *, render_pdf: bool = True) -> dict:
    """Tailor resume + cover letter for a single job, write files, update application."""
    master = load_master_resume()
    job = app.job
    client = _client()

    user_text = (
        f"# Job\n\n**Company:** {job.company}\n**Title:** {job.title}\n"
        f"**Location:** {job.location}\n**URL:** {job.url}\n\n"
        f"## Description\n\n{job.description}"
    )

    response = client.messages.create(
        model=TAILOR_MODEL,
        max_tokens=4096,
        system=[
            {"type": "text", "text": SYSTEM_PROMPT},
            {
                "type": "text",
                "text": f"# CANDIDATE MASTER RESUME\n\n{master}",
                "cache_control": {"type": "ephemeral"},
            },
        ],
        messages=[{"role": "user", "content": user_text}],
    )

    text = "".join(block.text for block in response.content if block.type == "text")
    m = SECTION_RE.search(text)
    if not m:
        raise RuntimeError(
            "Tailor response did not match expected format. Got:\n" + text[:500]
        )
    resume_md = m.group("resume").strip()
    cover_md = m.group("cover").strip()

    out_dir = application_dir(job.job_id)
    (out_dir / "tailored_resume.md").write_text(resume_md)
    (out_dir / "cover_letter.md").write_text(cover_md)
    (out_dir / "job.json").write_text(job.model_dump_json(indent=2, exclude_none=False))
    (out_dir / "apply_url.txt").write_text(job.url + "\n")

    pdf_paths = {}
    if render_pdf:
        from .render import render_markdown_to_pdf

        pdf_paths["resume_pdf"] = render_markdown_to_pdf(
            resume_md, out_dir / "tailored_resume.pdf", title=f"{job.title} — Resume"
        )
        pdf_paths["cover_pdf"] = render_markdown_to_pdf(
            cover_md, out_dir / "cover_letter.pdf", title=f"{job.title} — Cover Letter"
        )

    app.status = "tailored"
    app.tailored_at = datetime.utcnow()
    update_application(app)

    return {
        "out_dir": str(out_dir),
        "usage": {
            "cache_creation_input_tokens": getattr(response.usage, "cache_creation_input_tokens", 0),
            "cache_read_input_tokens": getattr(response.usage, "cache_read_input_tokens", 0),
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        },
        **pdf_paths,
    }


def classify_email(subject: str, body: str, known_companies: list[str]) -> dict:
    """Use Haiku to classify a recruiter/application email."""
    client = _client()
    prompt = (
        "Classify the email below as one of: "
        "rejection, interview_request, recruiter_outreach, take_home, offer, confirmation, other. "
        "Also extract the company name if mentioned. "
        "Return strict JSON with keys: kind, company, summary (one-line). "
        "Known companies the candidate applied to (use these if matching): "
        f"{', '.join(known_companies[:50])}\n\n"
        f"Subject: {subject}\n\n{body[:4000]}"
    )
    response = client.messages.create(
        model=CLASSIFY_MODEL,
        max_tokens=300,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = "".join(b.text for b in response.content if b.type == "text").strip()
    # Tolerate fenced JSON
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
    try:
        return json.loads(raw)
    except Exception:
        return {"kind": "other", "company": "", "summary": raw[:200]}
