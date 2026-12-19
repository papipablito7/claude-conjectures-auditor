"""Command-line interface (`cca` / `conjectures-auditor`) for the 4-stage audit pipeline (4 -> 270 scale)."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeRemainingColumn,
)
from rich.table import Table

from conjectures_auditor.clients import (
    CrossrefClient,
    DataCiteClient,
    DiskApiCache,
    EuropePmcClient,
    HostRateLimiter,
    NcbiEntrezClient,
    OpenAlexClient,
    UniProtClient,
)
from conjectures_auditor.config import AuditorSettings
from conjectures_auditor.db import AuditRepository
from conjectures_auditor.models import ConjectureInput, TrafficLight
from conjectures_auditor.pipeline import ConjectureVerifier, fetch_full_catalog, ingest_path
from conjectures_auditor.reporting import ReportGenerator

app = typer.Typer(
    name="conjectures-auditor",
    help="Traceable scientific audit pipeline for Anthropic's Claude Conjectures catalog (up to all 270 entries).",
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
            UniProtClient.HOST_KEY: 8.0,
            EuropePmcClient.HOST_KEY: 8.0,
            CrossrefClient.HOST_KEY: 6.0,
            DataCiteClient.HOST_KEY: 6.0,
            OpenAlexClient.HOST_KEY: 7.0,
        }
    )
    return ConjectureVerifier(
        ncbi=NcbiEntrezClient(settings=settings, cache=cache, rate_limiter=limiter),
        europe_pmc=EuropePmcClient(settings=settings, cache=cache, rate_limiter=limiter),
        uniprot=UniProtClient(settings=settings, cache=cache, rate_limiter=limiter),
        crossref=CrossrefClient(settings=settings, cache=cache, rate_limiter=limiter),
        datacite=DataCiteClient(settings=settings, cache=cache, rate_limiter=limiter),
        openalex=OpenAlexClient(settings=settings, cache=cache, rate_limiter=limiter),
    )


@app.command("fetch-catalog")
def fetch_catalog(
    out_dir: Annotated[
        Path,
        typer.Option("--out", help="Directory where the 270 validated JSON cards will be written."),
    ] = Path("data/conjectures"),
    workers: Annotated[
        int,
        typer.Option("--workers", min=1, max=24, help="Concurrent HTTP download workers."),
    ] = 12,
    keep_existing: Annotated[
        bool,
        typer.Option("--keep-existing", help="Keep pre-existing JSON files instead of replacing them."),
    ] = False,
) -> None:
    """Download and parse all 270 official conjectures from https://conjectures.claude.com/."""
    settings = AuditorSettings()
    console.print("[bold cyan]Fetching official Anthropic Catalog I: Genome Gazing (270 conjectures)...[/bold cyan]")
    summary = fetch_full_catalog(
        output_dir=out_dir,
        settings=settings,
        max_workers=workers,
        clean_existing=not keep_existing,
    )
    console.print(
        f"[bold green]Downloaded & validated {summary.written_files}/{summary.total_in_index} conjectures[/bold green] "
        f"into {summary.output_dir}"
    )
    if summary.failed_slugs:
        console.print(f"[bold red]Failed ({len(summary.failed_slugs)}):[/bold red] {summary.failed_slugs[:10]}")
        raise typer.Exit(code=1)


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
    preview = ", ".join(summary.conjecture_ids[:8])
    if len(summary.conjecture_ids) > 8:
        preview += f", ... (+{len(summary.conjecture_ids) - 8} more)"
    console.print(
        f"[bold green]Ingested {summary.total_files} file(s)[/bold green] "
        f"({summary.inserted_or_updated} inserted/updated, {summary.unchanged} unchanged): {preview}"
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
    workers: Annotated[
        int,
        typer.Option("--workers", min=1, max=12, help="Concurrent conjecture workers (respecting host rate limits)."),
    ] = 6,
    resume: Annotated[
        bool,
        typer.Option("--resume/--no-resume", help="Skip conjectures already audited with the same SHA-256."),
    ] = True,
    limit: Annotated[
        int | None,
        typer.Option("--limit", min=1, help="Optional cap on number of conjectures to audit in this run."),
    ] = None,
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

    if resume and conjecture_id is None and not no_cache:
        already_done = repo.get_audited_sha256_map()
        pending = [c for c in targets if already_done.get(c.conjecture_id) != c.content_sha256()]
        skipped = len(targets) - len(pending)
        if skipped > 0:
            console.print(f"[dim]Resuming: skipping {skipped} already-audited unchanged conjecture(s).[/dim]")
        targets = pending

    if limit is not None:
        targets = targets[:limit]

    if not targets:
        console.print("[bold green]All ingested conjectures are already audited and up to date.[/bold green]")
        return

    verifier = _build_verifier(settings, use_cache=not no_cache)
    db_lock = threading.Lock()
    counts = {
        TrafficLight.GREEN: 0,
        TrafficLight.AMBER: 0,
        TrafficLight.RED: 0,
        TrafficLight.GRAY: 0,
    }
    errors: list[tuple[str, str]] = []

    def _run_one(conj: ConjectureInput) -> tuple[str, str, float, TrafficLight, int, int, int]:
        started = datetime.now(UTC)
        dossier = verifier.audit(conj)
        with db_lock:
            repo.save_audit_dossier(dossier, started_at_utc=started)
        verified_cits = sum(
            1
            for c in dossier.citations_checked
            if c.status.value in ("verified", "verified_erratum", "verified_preprint", "verified_low_overlap")
        )
        return (
            conj.conjecture_id,
            conj.catalog_slug,
            dossier.score.total_score,
            dossier.score.traffic_light,
            verified_cits,
            len(dossier.citations_checked),
            len(dossier.score.hard_flags),
        )

    rows_summary: list[tuple[str, str, float, TrafficLight, int, int, int]] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        task_id = progress.add_task("Auditing conjectures...", total=len(targets))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            future_map = {pool.submit(_run_one, conj): conj for conj in targets}
            for fut in as_completed(future_map):
                conj = future_map[fut]
                try:
                    res = fut.result()
                    rows_summary.append(res)
                    counts[res[3]] += 1
                except Exception as exc:
                    errors.append((conj.conjecture_id, str(exc)))
                progress.update(
                    task_id,
                    advance=1,
                    description=(
                        f"Auditing (G:{counts[TrafficLight.GREEN]} "
                        f"A:{counts[TrafficLight.AMBER]} "
                        f"R:{counts[TrafficLight.RED]} "
                        f"E:{counts[TrafficLight.GRAY]})"
                    ),
                )

    rows_summary.sort(key=lambda r: (int(r[1]) if r[1].isdigit() else 9999, r[0]))

    # Print compact summary table (full table if <= 20, else breakdown)
    if len(rows_summary) <= 20:
        table = Table(title="Claude Conjectures Audit Summary")
        table.add_column("ID", style="bold cyan")
        table.add_column("Catalog #")
        table.add_column("Score", justify="right")
        table.add_column("Severity")
        table.add_column("Citations Verified")
        table.add_column("Flags")
        for cid, slug, sc, light, vc, tc, fl in rows_summary:
            color = {"GREEN": "green", "AMBER": "yellow", "RED": "red", "GRAY": "bright_black"}[
                light.value
            ]
            table.add_row(
                cid,
                slug,
                f"{sc:.1f}/100",
                f"[bold {color}]{light.value}[/bold {color}]",
                f"{vc}/{tc}",
                str(fl),
            )
        console.print(table)
    else:
        avg = sum(r[2] for r in rows_summary) / len(rows_summary)
        console.print(
            f"\n[bold green]Completed {len(rows_summary)} conjecture audits[/bold green] "
            f"(Avg score: [bold]{avg:.1f}/100[/bold]) — "
            f"[green]GREEN: {counts[TrafficLight.GREEN]}[/green] | "
            f"[yellow]AMBER: {counts[TrafficLight.AMBER]}[/yellow] | "
            f"[red]RED: {counts[TrafficLight.RED]}[/red] | "
            f"[bright_black]GRAY: {counts[TrafficLight.GRAY]}[/bright_black]"
        )

    if errors:
        console.print(f"[bold red]{len(errors)} conjecture(s) failed:[/bold red]")
        for cid, msg in errors[:10]:
            console.print(f"  - {cid}: {msg}")
        raise typer.Exit(code=1)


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
    console.print(
        f"[bold green]Generated {len(written)} HTML report file(s)[/bold green] "
        f"(dashboard: {written[0]}, dossiers: {len(written) - 1})"
    )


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
    fetch: Annotated[
        bool,
        typer.Option("--fetch", help="Download all 270 conjectures from conjectures.claude.com first."),
    ] = False,
    workers: Annotated[
        int,
        typer.Option("--workers", min=1, max=12, help="Concurrent audit workers."),
    ] = 6,
    resume: Annotated[
        bool,
        typer.Option("--resume/--no-resume", help="Resume from already-audited conjectures."),
    ] = True,
    no_cache: Annotated[
        bool,
        typer.Option("--no-cache", help="Bypass local API cache."),
    ] = False,
) -> None:
    """Execute the full pipeline: [fetch-catalog ->] ingest -> audit -> report."""
    if fetch:
        fetch_catalog(out_dir=source)
    ingest(source=source, db_path=db_path)
    audit(conjecture_id=None, db_path=db_path, no_cache=no_cache, workers=workers, resume=resume)
    report(out_dir=out_dir, db_path=db_path)


if __name__ == "__main__":
    app()
