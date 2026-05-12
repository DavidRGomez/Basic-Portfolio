from __future__ import annotations

import webbrowser
from datetime import datetime
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from . import sources
from .config import ensure_dirs, load_criteria
from .filters import apply_filters, dedupe
from .storage import (
    application_dir,
    get_application,
    list_applications,
    load_candidates,
    merge_jobs,
    update_application,
)

app = typer.Typer(help="Assisted job application automation.", no_args_is_help=True)
console = Console()


@app.command()
def search(
    only: Optional[str] = typer.Option(None, "--source", help="Only fetch from this source"),
    limit_per_source: Optional[int] = typer.Option(None, "--limit", help="Override per-source limit"),
):
    """Fetch postings from all configured sources, filter, and store."""
    ensure_dirs()
    criteria = load_criteria()
    if limit_per_source:
        criteria.per_source_limit = limit_per_source

    only_list = [only] if only else None
    console.print(f"[bold]Fetching from:[/bold] {only_list or criteria.sources}")
    raw = sources.fetch_all(criteria, only=only_list)
    console.print(f"  fetched [cyan]{len(raw)}[/cyan] raw postings")

    deduped = dedupe(raw)
    filtered = apply_filters(deduped, criteria)
    console.print(f"  kept [green]{len(filtered)}[/green] after filters")

    merge_jobs(filtered)
    console.print(f"[bold green]Stored {len(filtered)} new candidates.[/bold green]")


@app.command("list")
def list_cmd(status: Optional[str] = typer.Option(None, "--status")):
    """List candidates, optionally filtered by status."""
    apps = list_applications()
    if status:
        apps = [a for a in apps if a.status == status]
    apps.sort(key=lambda a: (a.job.score, a.job.salary_max or 0), reverse=True)

    table = Table(show_lines=False)
    for col in ["job_id", "company", "title", "salary", "source", "status", "score"]:
        table.add_column(col)
    for a in apps[:200]:
        sal = (
            f"${(a.job.salary_min or 0)//1000}-${(a.job.salary_max or 0)//1000}k"
            if (a.job.salary_min or a.job.salary_max)
            else ("?" if a.job.salary_unknown else "")
        )
        table.add_row(
            a.job.job_id, a.job.company, a.job.title, sal, a.job.source, a.status,
            f"{a.job.score:.2f}",
        )
    console.print(table)
    console.print(f"[dim]{len(apps)} total[/dim]")


@app.command()
def tailor(
    job_id: Optional[str] = typer.Option(None, "--id"),
    all_new: bool = typer.Option(False, "--all", help="Tailor every candidate with status 'new'"),
    limit: int = typer.Option(10, "--limit"),
):
    """Generate tailored resume + cover letter."""
    from .tailor import tailor_for_job

    apps = load_candidates()
    targets = []
    if job_id:
        a = apps.get(job_id)
        if not a:
            console.print(f"[red]Job {job_id} not found.[/red]")
            raise typer.Exit(1)
        targets = [a]
    elif all_new:
        targets = [a for a in apps.values() if a.status == "new"][:limit]
    else:
        console.print("[yellow]Provide --id JOB_ID or --all.[/yellow]")
        raise typer.Exit(1)

    for a in targets:
        console.print(f"[bold]Tailoring[/bold] {a.job.company} — {a.job.title}")
        try:
            result = tailor_for_job(a)
            console.print(f"  -> {result['out_dir']}")
            console.print(
                f"  [dim]tokens in={result['usage']['input_tokens']} "
                f"cache_read={result['usage']['cache_read_input_tokens']} "
                f"out={result['usage']['output_tokens']}[/dim]"
            )
        except Exception as exc:
            console.print(f"[red]  failed: {exc}[/red]")


@app.command("open")
def open_cmd(job_id: str):
    """Open the apply URL for a job in your default browser."""
    a = get_application(job_id)
    if not a:
        console.print(f"[red]Job {job_id} not found.[/red]")
        raise typer.Exit(1)
    console.print(f"Opening {a.job.url}")
    webbrowser.open(a.job.url)


@app.command("mark-applied")
def mark_applied(job_id: str, notes: str = typer.Option("", "--notes")):
    """Record that you've submitted an application."""
    a = get_application(job_id)
    if not a:
        console.print(f"[red]Job {job_id} not found.[/red]")
        raise typer.Exit(1)
    a.status = "applied"
    a.applied_at = datetime.utcnow()
    if notes:
        a.notes = (a.notes + "\n" + notes).strip()
    update_application(a)
    console.print(f"[green]Marked {a.job.company} — {a.job.title} as applied.[/green]")


@app.command()
def sync():
    """Push local candidates to Google Sheets."""
    from .tracker import push

    n = push()
    console.print(f"[green]Synced {n} rows to Google Sheets.[/green]")


@app.command("email-check")
def email_check(limit: int = typer.Option(25, "--limit")):
    """Scan Gmail for application responses and classify them."""
    from .email_monitor import check

    results = check(limit=limit)
    table = Table()
    for col in ["subject", "kind", "matched"]:
        table.add_column(col)
    for r in results:
        table.add_row(r["subject"][:80], r["kind"], r["matched_company"] or "—")
    console.print(table)
    console.print(f"[green]Processed {len(results)} messages.[/green]")


@app.command()
def recruiters():
    """Generate personalized outreach drafts from data/recruiters.csv."""
    from .recruiter import generate_all

    paths = generate_all()
    if not paths:
        console.print("[yellow]No recruiters in data/recruiters.csv (or file missing).[/yellow]")
        return
    for p in paths:
        console.print(f"  wrote {p}")


@app.command()
def daily():
    """One-shot: search + tailor new + sync to Sheets."""
    search()
    tailor(all_new=True)
    try:
        sync()
    except Exception as exc:
        console.print(f"[yellow]sync skipped: {exc}[/yellow]")


if __name__ == "__main__":
    app()
