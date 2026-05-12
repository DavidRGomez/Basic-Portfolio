# jobs — assisted job application automation

A Python CLI that helps you apply to many remote roles ≥ $110k/yr **without** violating LinkedIn/Indeed ToS or spamming generic applications.

## What it does

1. **Search** — pulls postings from public APIs (Remotive, RemoteOK, Adzuna, WeWorkRemotely RSS) and optionally scrapes LinkedIn + Indeed search results using a persisted manual login.
2. **Filter** — drops anything non-remote, < $110k, stale, or outside the US.
3. **Tailor** — uses Claude (Sonnet 4.6) to generate a per-job tailored resume and cover letter, both rendered to PDF. The master resume is sent with prompt caching, so re-runs are ~10× cheaper.
4. **Apply** — you click submit yourself on each application. The CLI opens the URL and tracks status.
5. **Track** — pushes every candidate + status to a Google Sheet via gspread.
6. **Monitor** — scans your Gmail for replies, classifies each as rejection / interview / recruiter / take-home / offer / other (Claude Haiku 4.5), labels the message, and updates the sheet.
7. **Recruiter outreach** — generates per-recruiter draft emails from a CSV. You send them manually.

## Setup

### 1. Install

```
cd jobs
python -m venv .venv
source .venv/bin/activate
pip install -e .
playwright install chromium    # only if you want LinkedIn/Indeed scraping
```

WeasyPrint needs system libs on Linux: `apt install libpango-1.0-0 libpangoft2-1.0-0`. On macOS: `brew install pango`.

### 2. Configure

```
cp .env.example .env
# fill in ANTHROPIC_API_KEY (required) and optionally ADZUNA_*, GOOGLE_*, GMAIL_*
```

Edit `config.yaml` to adjust target titles, salary floor, and which sources to use.

### 3. Drop in your resume

```
cp data/master_resume.md.example data/master_resume.md
cp data/profile.yaml.example data/profile.yaml
# edit data/master_resume.md with your real content — the more concrete bullets the better
```

### 4. (Optional) LinkedIn / Indeed login

```
python scripts/login_linkedin.py
python scripts/login_indeed.py
```

A browser opens; log in manually; press Enter; the session is saved to `credentials/`.

### 5. (Optional) Google Sheets

- In Google Cloud Console: create a service account, download the JSON key to `credentials/gsheets_sa.json`.
- Create a Google Sheet, share it with the service account email (Editor).
- Put the sheet ID in `.env` as `GOOGLE_SHEET_ID`.

### 6. (Optional) Gmail monitoring

- In Google Cloud Console: create an OAuth client (Desktop app type), download JSON to `credentials/gmail_client_secret.json`.
- Run `python scripts/setup_gmail.py` and complete the browser flow.

## Daily workflow

```
jobs search                   # fetch + filter from configured sources
jobs list                     # see what came in
jobs tailor --all --limit 20  # generate resume + cover letter for top 20
jobs open <job_id>            # opens apply URL in your browser
# fill + submit yourself
jobs mark-applied <job_id>
jobs sync                     # push to Google Sheets
jobs email-check              # classify recent replies, update sheet
jobs recruiters               # regenerate recruiter outreach drafts
```

Or run the whole pipeline at once:

```
jobs daily
```

## Commands

| command | what it does |
| --- | --- |
| `jobs search [--source NAME] [--limit N]` | fetch new postings |
| `jobs list [--status STATUS]` | show candidates table |
| `jobs tailor --id JOB_ID` / `--all` | generate tailored resume + cover letter |
| `jobs open JOB_ID` | open apply URL in browser |
| `jobs mark-applied JOB_ID [--notes ...]` | record an application submission |
| `jobs sync` | push to Google Sheets |
| `jobs email-check [--limit N]` | scan Gmail, classify, update statuses |
| `jobs recruiters` | regenerate outreach drafts from data/recruiters.csv |
| `jobs daily` | search + tailor + sync in one shot |

## What it does NOT do (and why)

- **Auto-submit applications on LinkedIn / Indeed** — both platforms prohibit this. Auto-submitted apps also have terrible response rates. You hit submit; the tool removes the grunt work.
- **Auto-send recruiter emails** — high spam-risk, low reply rate. Drafts are saved as `output/recruiter_drafts/*.md`; you copy/paste and send.
- **Interview prep / scheduling** — out of scope for v1.

## Cost

Anthropic API cost per tailored application is roughly $0.02–$0.05 with prompt caching on the master resume (which is the largest static block in each call). Email classification uses Claude Haiku at ~$0.001 per email.

## Layout

```
jobs/
├── config.yaml             # search criteria
├── data/
│   ├── master_resume.md    # your master resume (gitignored is .env)
│   ├── profile.yaml        # structured contact info
│   └── recruiters.csv      # recruiter contact list
├── output/
│   ├── candidates.json     # local store of all candidates
│   ├── applications/<id>/  # tailored_resume.{md,pdf}, cover_letter.{md,pdf}, job.json, apply_url.txt
│   └── recruiter_drafts/   # generated outreach drafts
├── credentials/            # OAuth tokens + service account JSON + Playwright state
└── src/jobsearch/          # source code
```

## Tests

```
pip install -e ".[dev]"
pytest -q
```
