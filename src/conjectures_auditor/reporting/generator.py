"""Step 4 — Generate print-ready Regulatory Affairs / R&D HTML dossiers and portfolio index."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from conjectures_auditor import __version__
from conjectures_auditor.models import AuditDossier, TrafficLight


class ReportGenerator:
    """Renders individual HTML audit dossiers and an interactive summary index.html."""

    def __init__(self, templates_dir: Path | None = None) -> None:
        tpl_dir = templates_dir or (Path(__file__).parent / "templates")
        self.env = Environment(
            loader=FileSystemLoader(str(tpl_dir)),
            autoescape=select_autoescape(["html", "xml"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def render_dossier(self, dossier: AuditDossier, output_path: Path) -> Path:
        """Render a single AuditDossier to a standalone HTML file."""
        output_path.parent.mkdir(parents=True, exist_ok=True)
        template = self.env.get_template("dossier.html")
        html = template.render(
            dossier=dossier,
            generated_at_utc=datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC"),
            tool_version=__version__,
        )
        output_path.write_text(html, encoding="utf-8")
        return output_path

    def render_portfolio(self, dossiers: list[AuditDossier], output_dir: Path) -> list[Path]:
        """Generate all individual dossiers under output_dir/dossiers/ plus output_dir/index.html."""
        dossiers_dir = output_dir / "dossiers"
        dossiers_dir.mkdir(parents=True, exist_ok=True)

        written_paths: list[Path] = []
        dossier_entries: list[dict] = []

        for dossier in dossiers:
            filename = f"{dossier.conjecture.conjecture_id.lower()}.html"
            out_file = dossiers_dir / filename
            self.render_dossier(dossier, out_file)
            written_paths.append(out_file)
            dossier_entries.append(
                {
                    "dossier": dossier,
                    "rel_href": f"dossiers/{filename}",
                }
            )

        counts = {
            "total": len(dossiers),
            "green": sum(1 for d in dossiers if d.score.traffic_light == TrafficLight.GREEN),
            "yellow": sum(1 for d in dossiers if d.score.traffic_light == TrafficLight.YELLOW),
            "red": sum(1 for d in dossiers if d.score.traffic_light == TrafficLight.RED),
            "wetlab": sum(
                1
                for d in dossiers
                if d.conjecture.anthropic_validation_status.value == "preliminary_wetlab_by_anthropic"
            ),
            "being_tested": sum(
                1
                for d in dossiers
                if d.conjecture.anthropic_validation_status.value == "being_tested"
            ),
            "avg_score": round(
                sum(d.score.total_score for d in dossiers) / len(dossiers), 1
            )
            if dossiers
            else 0.0,
        }
        organism_groups = sorted({d.conjecture.organism_group for d in dossiers})
        chapters = sorted({d.conjecture.catalog_chapter for d in dossiers})

        # Clean stale dossier HTML files from previous runs (e.g., MVP filenames)
        current_names = {f"{d.conjecture.conjecture_id.lower()}.html" for d in dossiers}
        for existing in dossiers_dir.glob("*.html"):
            if existing.name not in current_names:
                existing.unlink()

        index_path = output_dir / "index.html"
        index_tpl = self.env.get_template("index.html")
        index_html = index_tpl.render(
            entries=dossier_entries,
            counts=counts,
            organism_groups=organism_groups,
            chapters=chapters,
            generated_at_utc=datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC"),
            tool_version=__version__,
        )
        index_path.write_text(index_html, encoding="utf-8")
        written_paths.insert(0, index_path)
        return written_paths
