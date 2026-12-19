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

        # Sort dossiers by official Anthropic catalog_order (Chapter I -> VIII) by default
        dossiers = sorted(
            dossiers,
            key=lambda d: (
                d.conjecture.catalog_order if d.conjecture.catalog_order > 0 else 9999,
                int(d.conjecture.catalog_slug) if d.conjecture.catalog_slug.isdigit() else 9999,
                d.conjecture.conjecture_id,
            ),
        )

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
            "amber": sum(1 for d in dossiers if d.score.traffic_light == TrafficLight.AMBER),
            "red": sum(1 for d in dossiers if d.score.traffic_light == TrafficLight.RED),
            "gray": sum(1 for d in dossiers if d.score.traffic_light == TrafficLight.GRAY),
            "humans": sum(1 for d in dossiers if d.conjecture.is_human),
            "non_humans": sum(1 for d in dossiers if not d.conjecture.is_human),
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
            "in_silico": sum(
                1
                for d in dossiers
                if d.conjecture.anthropic_validation_status.value == "computational_only"
            ),
            "avg_score": round(
                sum(d.score.total_score for d in dossiers) / len(dossiers), 1
            )
            if dossiers
            else 0.0,
        }

        # Organism counts sorted by frequency (Humans pinned first for quick access)
        org_counter: dict[str, int] = {}
        for d in dossiers:
            org_counter[d.conjecture.organism_group] = org_counter.get(d.conjecture.organism_group, 0) + 1
        organism_groups = sorted(
            org_counter.items(),
            key=lambda kv: (0 if kv[0] == "Humans" else 1, -kv[1], kv[0]),
        )

        # Chapter summaries ordered by official chapter_number (1..8)
        ch_map: dict[str, dict] = {}
        for d in dossiers:
            ch = d.conjecture.catalog_chapter
            if ch not in ch_map:
                ch_map[ch] = {
                    "label": ch,
                    "short": ch.replace("Catalog I > ", ""),
                    "number": d.conjecture.chapter_number or 99,
                    "total": 0,
                    "green": 0,
                    "amber": 0,
                    "red": 0,
                    "gray": 0,
                }
            ch_map[ch]["total"] += 1
            ch_map[ch][d.score.traffic_light.value.lower()] += 1
        chapters = sorted(ch_map.values(), key=lambda c: (c["number"], c["label"]))

        # Clean stale dossier HTML files from previous runs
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
