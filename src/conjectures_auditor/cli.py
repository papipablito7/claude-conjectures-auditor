"""Command-line interface (`cca` / `conjectures-auditor`) for the 4-stage audit pipeline."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from conjectures_auditor.clients import (
    CrossrefClient,
    DiskApiCache,
    EuropePmcClient,
    HostRateLimiter,
    NcbiEntrezClient,
    UniProtClient,
)
from conjectures_auditor.config import AuditorSettings
from conjectures_auditor.db import AuditRepository
from conjectures_auditor.pipeline import ConjectureVerifier, ingest_path
from conjectures_auditor.reporting import ReportGenerator

app = typer.Typer(
    name="conjectures-auditor",
    help="Traceable scientific audit pipeline for Anthropic's Claude Conjectures catalog.",
    no_args_is_help=True,
)
console = Console()


def _build_verifier(settings: AuditorSettings, use_cache: bool) -> ConjectureVerifier:
    cache = DiskApiCache(
        db_path=settings.cache_db_path,
        ttl_seconds=settings.cache_ttl_seconds,
        enabled=use_cache,
    )
    limiter = HostRateLimiter(
        {
            NcbiEntrezClient.HOST_KEY: settings.ncbi_requests_per_second,
            UniProtClient.HOST_KEY: 5.0,
            EuropePmcClient.HOST_KEY: 5.0,
            CrossrefClient.HOST_KEY: 5.0,
        }
    )
    return ConjectureVerifier(
        ncbi=NcbiEntrezClient(settings=settings, cache=cache, rate_limiter=limiter),
        europe_pmc=EuropePmcClient(settings=settings, cache=cache, rate_limiter=limiter),
        uniprot=UniProtClient(settings=settings, cache=cache, rate_limiter=limiter),
        crossref=CrossrefClient(settings=settings, cache=cache, rate_limiter=limiter),
    )


@app.command()
def ingest(
    source: Annotated[
        Path,
        typer.Argument(help="Path to a conjecture JSON file or directory of *.json cards."),
    ] = Path("data/conjectures"),
    db_path: Annotated[
        Path | None,
        typer.Option("--db", help="SQLite database path."),
    ] = None,
) -> None:
    """Step 1: Validate JSON conjecture cards via Pydantic v2 and upsert into SQLite."""
    settings = AuditorSettings()
    repo = AuditRepository(db_path or settings.audit_db_path)
    summary = ingest_path(source, repo)
    console.print(
        f"[bold green]Ingested {summary.total_files} file(s)[/bold green] "
        f"({summary.inserted_or_updated} inserted/updated, {summary.unchanged} unchanged): "
        f"{', '.join(summary.conjecture_ids)}"
    )


@app.command()
def audit(
    conjecture_id: Annotated[
        str | None,
        typer.Option("--id", help="Audit a single conjecture ID (omit to audit all ingested)."),
    ] = None,
    db_path: Annotated[
        Path | None,
        typer.Option("--db", help="SQLite database path."),
    ] = None,
    no_cache: Annotated[
        bool,
        typer.Option("--no-cache", help="Bypass local HTTP/Entrez cache and query live APIs."),
    ] = False,
) -> None:
    """Step 2 & 3: Query PubMed, Europe PMC, Crossref, UniProtKB, NCBI Gene & ClinVar and score."""
    settings = AuditorSettings()
    repo = AuditRepository(db_path or settings.audit_db_path)

    if conjecture_id:
        item = repo.get_conjecture(conjecture_id)
        if item is None:
            console.print(f"[bold red]Conjecture ID not found in DB:[/bold red] {conjecture_id}")
            raise typer.Exit(code=1)
        targets = [item]
    else:
        targets = repo.list_conjectures()

    if not targets:
        console.print("[yellow]No conjectures found in SQLite. Run `cca ingest` first.[/yellow]")
        raise typer.Exit(code=1)

    verifier = _build_verifier(settings, use_cache=not no_cache)

    table = Table(title="Claude Conjectures Audit Summary")
    table.add_column("ID", style="bold cyan")
    table.add_column("Catalog #")
    table.add_column("Score", justify="right")
    table.add_column("Traffic Light")
    table.add_column("Citations Verified")
    table.add_column("Flags")

    for conj in targets:
        console.print(f"[dim]Auditing {conj.conjecture_id} ({conj.title[:65]}...)[/dim]")
        started = datetime.now(UTC)
        dossier = verifier.audit(conj)
        repo.save_audit_dossier(dossier, started_at_utc=started)

        light = dossier.score.traffic_light.value
        color = {"GREEN": "green", "YELLOW": "yellow", "RED": "red"}[light]
        verified_cits = sum(1 for c in dossier.citations_checked if c.status.value == "verified")
        table.add_row(
            conj.conjecture_id,
            conj.catalog_slug,
            f"{dossier.score.total_score:.1f}/100",
            f"[bold {color}]{light}[/bold {color}]",
            f"{verified_cits}/{len(dossier.citations_checked)}",
            str(len(dossier.score.hard_flags)),
        )

    console.print(table)


@app.command()
def report(
    out_dir: Annotated[
        Path | None,
        typer.Option("--out", help="Output directory for HTML dossiers and index.html."),
    ] = None,
    db_path: Annotated[
        Path | None,
        typer.Option("--db", help="SQLite database path."),
    ] = None,
) -> None:
    """Step 4: Generate print-ready HTML audit dossiers and portfolio index.html."""
    settings = AuditorSettings()
    repo = AuditRepository(db_path or settings.audit_db_path)
    dossiers = repo.list_latest_dossiers()
    if not dossiers:
        console.print("[yellow]No completed audit runs in SQLite. Run `cca audit` first.[/yellow]")
        raise typer.Exit(code=1)

    generator = ReportGenerator()
    target_dir = out_dir or settings.reports_dir
    written = generator.render_portfolio(dossiers, target_dir)
    console.print(f"[bold green]Generated {len(written)} HTML report file(s):[/bold green]")
    for p in written:
        console.print(f"  - {p}")


@app.command("run-all")
def run_all(
    source: Annotated[
        Path,
        typer.Option("--source", help="Directory or file of JSON conjecture cards."),
    ] = Path("data/conjectures"),
    out_dir: Annotated[
        Path,
        typer.Option("--out", help="Output directory for HTML reports."),
    ] = Path("reports"),
    db_path: Annotated[
        Path | None,
        typer.Option("--db", help="SQLite database path."),
    ] = None,
    no_cache: Annotated[
        bool,
        typer.Option("--no-cache", help="Bypass local API cache."),
    ] = False,
) -> None:
    """Execute the full 4-stage pipeline: ingest -> audit -> report."""
    ingest(source=source, db_path=db_path)
    audit(conjecture_id=None, db_path=db_path, no_cache=no_cache)
    report(out_dir=out_dir, db_path=db_path)


if __name__ == "__main__":
    app()
