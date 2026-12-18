"""Step 1 — Ingest structured JSON conjecture cards into SQLite with Pydantic v2 validation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from conjectures_auditor.db.repository import AuditRepository
from conjectures_auditor.models import ConjectureInput


@dataclass
class IngestSummary:
    """Result summary for an ingestion batch."""

    total_files: int
    inserted_or_updated: int
    unchanged: int
    conjecture_ids: list[str]


def load_conjecture_file(path: Path) -> ConjectureInput:
    """Read and validate a single conjecture JSON card via Pydantic v2."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return ConjectureInput.model_validate(raw)


def ingest_path(source_path: Path, repo: AuditRepository) -> IngestSummary:
    """Ingest a single JSON file or a directory of *.json conjecture cards."""
    if source_path.is_file():
        files = [source_path]
    elif source_path.is_dir():
        files = sorted(source_path.glob("*.json"))
    else:
        raise FileNotFoundError(f"Conjecture source path does not exist: {source_path}")

    inserted_or_updated = 0
    unchanged = 0
    ids: list[str] = []

    for json_file in files:
        conjecture = load_conjecture_file(json_file)
        _, changed = repo.upsert_conjecture(conjecture)
        ids.append(conjecture.conjecture_id)
        if changed:
            inserted_or_updated += 1
        else:
            unchanged += 1

    return IngestSummary(
        total_files=len(files),
        inserted_or_updated=inserted_or_updated,
        unchanged=unchanged,
        conjecture_ids=ids,
    )
