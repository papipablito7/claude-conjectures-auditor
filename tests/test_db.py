"""Unit tests for SQLite persistence, idempotent ingestion, and dossier hydration."""

from __future__ import annotations

from pathlib import Path

from conjectures_auditor.db import AuditRepository
from conjectures_auditor.models import AuditDossier, ConjectureInput


def test_idempotent_upsert_tracks_sha256(
    tmp_path: Path, sample_bacteria_conjecture: ConjectureInput
) -> None:
    repo = AuditRepository(tmp_path / "audit.db")

    digest1, changed1 = repo.upsert_conjecture(sample_bacteria_conjecture)
    assert changed1 is True

    digest2, changed2 = repo.upsert_conjecture(sample_bacteria_conjecture)
    assert changed2 is False
    assert digest1 == digest2

    modified = sample_bacteria_conjecture.model_copy(
        update={"title": "Updated title for Ebg enzyme conjecture"}
    )
    digest3, changed3 = repo.upsert_conjecture(modified)
    assert changed3 is True
    assert digest3 != digest1


def test_save_and_hydrate_full_audit_dossier(
    tmp_path: Path, sample_dossier: AuditDossier
) -> None:
    repo = AuditRepository(tmp_path / "audit.db")
    repo.upsert_conjecture(sample_dossier.conjecture)

    run_id = repo.save_audit_dossier(sample_dossier)
    assert run_id == 1

    hydrated = repo.get_latest_dossier(sample_dossier.conjecture.conjecture_id)
    assert hydrated is not None
    assert hydrated.run_id == 1
    assert hydrated.conjecture.conjecture_id == sample_dossier.conjecture.conjecture_id
    assert hydrated.score.total_score == sample_dossier.score.total_score
    assert hydrated.score.traffic_light == sample_dossier.score.traffic_light
    assert len(hydrated.citations_checked) == 1
    assert len(hydrated.literature_hits) == 1
    assert len(hydrated.protein_gene_records) == 1

    latest_list = repo.list_latest_dossiers()
    assert len(latest_list) == 1
