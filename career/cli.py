import os
import webbrowser
from pathlib import Path

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

load_dotenv()

app = typer.Typer(help="Career agent — fetch, score, and review job listings.")
console = Console()


def _require_env(*names: str) -> dict[str, str]:
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        console.print(f"[red]Missing env vars: {', '.join(missing)}[/red]")
        raise typer.Exit(1)
    return {n: os.environ[n] for n in names}


def _salary_str(job: dict) -> str:
    s_min = job.get("salary_min")
    s_max = job.get("salary_max")
    if s_min and s_max:
        return f"${s_min:,} – ${s_max:,}"
    if s_min:
        return f"${s_min:,}+"
    return "—"


@app.command()
def fetch(
    profile_path: Path = typer.Option(Path("profile.yaml"), "--profile", "-p", help="Path to profile.yaml"),
    db_path: Path = typer.Option(Path("career.db"), "--db", help="Path to SQLite database"),
):
    """Fetch jobs from Adzuna and JSearch and store them in the local database."""
    from career.db import get_connection, create_schema, upsert_job
    from career.fetch import fetch_all
    from career.profile import load_profile, validate_profile

    env = _require_env("ADZUNA_APP_ID", "ADZUNA_APP_KEY", "JSEARCH_API_KEY")

    try:
        profile = load_profile(profile_path)
        validate_profile(profile)
    except (FileNotFoundError, ValueError) as e:
        console.print(f"[red]Profile error: {e}[/red]")
        raise typer.Exit(1)

    conn = get_connection(db_path)
    create_schema(conn)

    console.print(f"Fetching jobs for {len(profile['target_roles'])} roles...")
    jobs = fetch_all(profile, env["ADZUNA_APP_ID"], env["ADZUNA_APP_KEY"], env["JSEARCH_API_KEY"])

    for job in jobs:
        upsert_job(conn, job)

    console.print(f"[green]Done — {len(jobs)} jobs stored.[/green]")


@app.command()
def score(
    profile_path: Path = typer.Option(Path("profile.yaml"), "--profile", "-p", help="Path to profile.yaml"),
    db_path: Path = typer.Option(Path("career.db"), "--db", help="Path to SQLite database"),
):
    """Embed jobs and compute fit scores against your profile."""
    import openai
    from career.db import get_connection, get_all_jobs, update_job_embedding
    from career.profile import load_profile, validate_profile, profile_to_text
    from career.score import embed_text, serialize_embedding, score_all_jobs

    env = _require_env("OPENAI_API_KEY")

    try:
        profile = load_profile(profile_path)
        validate_profile(profile)
    except (FileNotFoundError, ValueError) as e:
        console.print(f"[red]Profile error: {e}[/red]")
        raise typer.Exit(1)

    conn = get_connection(db_path)
    client = openai.OpenAI(api_key=env["OPENAI_API_KEY"])

    profile_embedding = embed_text(profile_to_text(profile), client)

    jobs = get_all_jobs(conn, include_dismissed=True)
    to_embed = [j for j in jobs if j.get("embedding") is None]

    if to_embed:
        console.print(f"Embedding {len(to_embed)} new jobs...")
        for job in to_embed:
            emb = embed_text(job["description"], client)
            update_job_embedding(conn, job["id"], serialize_embedding(emb))
    else:
        console.print("All jobs already embedded.")

    score_all_jobs(conn, profile, profile_embedding)
    console.print(f"[green]Scored {len(jobs)} jobs.[/green]")


@app.command(name="list")
def list_jobs(
    limit: int = typer.Option(20, "--limit", "-n", help="Max jobs to display"),
    min_score: int = typer.Option(0, "--min-score", "-s", help="Minimum fit score"),
    all_jobs: bool = typer.Option(False, "--all", help="Include dismissed jobs"),
    db_path: Path = typer.Option(Path("career.db"), "--db", help="Path to SQLite database"),
):
    """List top jobs ranked by fit score."""
    from career.db import get_connection, get_all_jobs
    from career.score import confidence, recommendation

    conn = get_connection(db_path)
    jobs = get_all_jobs(conn, include_dismissed=all_jobs)

    filtered = [j for j in jobs if (j.get("fit_score") or 0) >= min_score][:limit]

    if not filtered:
        console.print("No jobs found. Run [bold]career fetch[/bold] then [bold]career score[/bold] first.")
        return

    table = Table(show_header=True, header_style="bold cyan", box=None)
    table.add_column("#", width=5, justify="right")
    table.add_column("Score", width=6, justify="right")
    table.add_column("Conf", width=7)
    table.add_column("Action", width=7)
    table.add_column("Status", width=8)
    table.add_column("Title", min_width=30)
    table.add_column("Company", min_width=18)
    table.add_column("Location", min_width=18)
    table.add_column("Salary", min_width=20)

    for job in filtered:
        fit = job.get("fit_score") or 0
        conf = confidence(fit)
        rec = recommendation(fit)
        color = "green" if rec == "apply" else ("yellow" if rec == "review" else "dim")
        status = job.get("status") or "new"
        status_display = {
            "new": "[dim]new[/dim]",
            "applied": "[green]applied[/green]",
            "dismissed": "[red]dismissed[/red]",
        }.get(status, status)

        table.add_row(
            str(job.get("rowid", "")),
            f"[{color}]{fit}[/{color}]",
            f"[{color}]{conf}[/{color}]",
            f"[{color}]{rec}[/{color}]",
            status_display,
            job.get("title", ""),
            job.get("company", ""),
            job.get("location") or "—",
            _salary_str(job),
        )

    console.print(table)
    console.print(f"\n[dim]{len(filtered)} jobs shown — use [bold]career show <#>[/bold] for full details[/dim]")


@app.command()
def show(
    rowid: int = typer.Argument(..., help="Job # from career list"),
    db_path: Path = typer.Option(Path("career.db"), "--db", help="Path to SQLite database"),
):
    """Show full details and description for a job."""
    from career.db import get_connection, get_job_by_rowid
    from career.score import confidence, recommendation

    conn = get_connection(db_path)
    job = get_job_by_rowid(conn, rowid)

    if not job:
        console.print(f"[red]No job found with # {rowid}[/red]")
        raise typer.Exit(1)

    fit = job.get("fit_score") or 0
    rec = recommendation(fit)
    conf = confidence(fit)
    color = "green" if rec == "apply" else ("yellow" if rec == "review" else "dim")
    status = job.get("status") or "new"

    console.print()
    console.print(f"[bold]{job['title']}[/bold]  [dim]#{rowid}[/dim]")
    console.print(f"[cyan]{job['company']}[/cyan]  ·  {job.get('location') or 'Location not listed'}")
    console.print(f"Salary:    {_salary_str(job) or 'Not listed'}")
    console.print(f"Remote:    {'Yes' if job.get('remote') else 'No'}")
    console.print(f"Seniority: {job.get('seniority') or '—'}")
    console.print(f"Source:    {job.get('source', '—')}  ·  Posted: {job.get('posted_at') or '—'}")
    console.print(f"URL:       {job.get('url') or 'Not available'}")
    console.print(f"Status:    {status}")
    console.print(f"Score:     [{color}]{fit} — {conf} confidence — {rec}[/{color}]")
    console.print()
    console.rule("[dim]Description[/dim]")
    console.print()
    console.print(job.get("description", "No description available."))


@app.command(name="open")
def open_job(
    rowid: int = typer.Argument(..., help="Job # from career list"),
    db_path: Path = typer.Option(Path("career.db"), "--db", help="Path to SQLite database"),
):
    """Open the job listing in your browser."""
    from career.db import get_connection, get_job_by_rowid

    conn = get_connection(db_path)
    job = get_job_by_rowid(conn, rowid)

    if not job:
        console.print(f"[red]No job found with # {rowid}[/red]")
        raise typer.Exit(1)

    url = job.get("url")
    if not url:
        console.print(f"[yellow]No URL stored for job #{rowid} — use [bold]career show {rowid}[/bold] to view details.[/yellow]")
        raise typer.Exit(1)

    console.print(f"Opening: {url}")
    webbrowser.open(url)


@app.command()
def apply(
    rowid: int = typer.Argument(..., help="Job # from career list"),
    db_path: Path = typer.Option(Path("career.db"), "--db", help="Path to SQLite database"),
):
    """Mark a job as applied."""
    from career.db import get_connection, get_job_by_rowid, update_job_status

    conn = get_connection(db_path)
    job = get_job_by_rowid(conn, rowid)

    if not job:
        console.print(f"[red]No job found with # {rowid}[/red]")
        raise typer.Exit(1)

    update_job_status(conn, job["id"], "applied")
    console.print(f"[green]Marked as applied:[/green] {job['title']} at {job['company']}")


@app.command()
def dismiss(
    rowid: int = typer.Argument(..., help="Job # from career list"),
    db_path: Path = typer.Option(Path("career.db"), "--db", help="Path to SQLite database"),
):
    """Dismiss a job — hides it from future list output."""
    from career.db import get_connection, get_job_by_rowid, update_job_status

    conn = get_connection(db_path)
    job = get_job_by_rowid(conn, rowid)

    if not job:
        console.print(f"[red]No job found with # {rowid}[/red]")
        raise typer.Exit(1)

    update_job_status(conn, job["id"], "dismissed")
    console.print(f"[dim]Dismissed:[/dim] {job['title']} at {job['company']}")
