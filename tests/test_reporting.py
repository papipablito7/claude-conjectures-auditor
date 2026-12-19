"""End-to-end HTML dossier and portfolio dashboard generation tests."""

from __future__ import annotations

from pathlib import Path

from conjectures_auditor.models import AuditDossier
from conjectures_auditor.reporting import ReportGenerator


def test_render_portfolio_produces_valid_html_and_direct_links(
    tmp_path: Path, sample_dossier: AuditDossier
) -> None:
    generator = ReportGenerator()
    paths = generator.render_portfolio([sample_dossier], tmp_path / "reports")

    assert len(paths) == 2
    index_file = tmp_path / "reports" / "index.html"
    dossier_file = tmp_path / "reports" / "dossiers" / "conj-032-ebg.html"
    assert index_file.exists()
    assert dossier_file.exists()

    index_html = index_file.read_text(encoding="utf-8")
    assert "CONJ-032-EBG" in index_html
    assert "dossiers/conj-032-ebg.html" in index_html
    assert "window.addEventListener('pageshow'" in index_html
    assert "catalog_order" in index_html
    assert "__HUMANS__" in index_html
    assert "GRAY" in index_html
    assert "AMBER" in index_html

    dossier_html = dossier_file.read_text(encoding="utf-8")
    assert "https://pubmed.ncbi.nlm.nih.gov/4593691/" in dossier_html
    assert "https://doi.org/10.1038/248152a0" in dossier_html
    assert "https://www.uniprot.org/uniprotkb/P06864" in dossier_html
    assert "https://www.ncbi.nlm.nih.gov/gene/947577" in dossier_html
    assert "Michaelis-Menten" in dossier_html
    assert sample_dossier.conjecture_sha256 in dossier_html
