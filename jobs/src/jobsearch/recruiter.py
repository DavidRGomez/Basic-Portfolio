from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

from .config import DATA_DIR, RECRUITERS_DIR, require_env
from .tailor import load_master_resume

RECRUITERS_CSV = DATA_DIR / "recruiters.csv"
OUTREACH_MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """You are drafting a short personalized recruiter outreach email from the candidate to a recruiter. Tone: professional, specific, no fluff. 3 short paragraphs:

1. Who the candidate is (1-2 sentences anchored in their actual background).
2. Why this recruiter specifically — reference their focus_area and/or company.
3. Specific ask: 15-minute intro call to discuss roles matching the candidate's target profile (remote, $110k+).

Output strictly:

===SUBJECT===
<one-line subject>
===BODY===
<email body>
===END===

Do not invent skills or experience the candidate doesn't have. Sign with the candidate's name."""


def _client():
    from anthropic import Anthropic

    return Anthropic(api_key=require_env("ANTHROPIC_API_KEY"))


def _read_recruiters() -> list[dict]:
    if not RECRUITERS_CSV.exists():
        return []
    with RECRUITERS_CSV.open() as f:
        return list(csv.DictReader(f))


def generate_all() -> list[str]:
    """Generate outreach drafts for every recruiter in data/recruiters.csv."""
    recruiters = _read_recruiters()
    if not recruiters:
        return []

    master = load_master_resume()
    client = _client()
    paths: list[str] = []

    for r in recruiters:
        name = r.get("name", "").strip()
        company = r.get("company", "").strip()
        email = r.get("email", "").strip()
        focus = r.get("focus_area", "").strip()
        if not name:
            continue

        user = (
            f"Recruiter name: {name}\n"
            f"Recruiter company: {company}\n"
            f"Recruiter focus area: {focus}\n"
            f"Recruiter email: {email}\n"
        )

        resp = client.messages.create(
            model=OUTREACH_MODEL,
            max_tokens=1024,
            system=[
                {"type": "text", "text": SYSTEM_PROMPT},
                {
                    "type": "text",
                    "text": f"# CANDIDATE MASTER RESUME\n\n{master}",
                    "cache_control": {"type": "ephemeral"},
                },
            ],
            messages=[{"role": "user", "content": user}],
        )
        body_text = "".join(b.text for b in resp.content if b.type == "text")
        slug = name.lower().replace(" ", "_").replace("/", "-")
        out_path = RECRUITERS_DIR / f"{slug}.md"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            f"<!-- Generated {datetime.utcnow().isoformat()}Z -->\n"
            f"# Outreach: {name} ({company})\n\n"
            f"**To:** {email}\n\n{body_text.strip()}\n"
        )
        paths.append(str(out_path))

    return paths
