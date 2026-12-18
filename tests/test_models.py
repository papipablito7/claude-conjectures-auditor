"""Unit tests for Pydantic v2 input schemas and real MVP JSON cards."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from conjectures_auditor.models import ConjectureInput
from conjectures_auditor.pipeline import load_conjecture_file


def test_catalog_json_cards_validate_cleanly() -> None:
    cards_dir = Path(__file__).resolve().parent.parent / "data" / "conjectures"
    json_files = sorted(cards_dir.glob("*.json"))
    assert len(json_files) == 270

    seen_ids: set[str] = set()
    for path in json_files:
        conj = load_conjecture_file(path)
        assert conj.conjecture_id not in seen_ids
        seen_ids.add(conj.conjecture_id)
        assert len(conj.content_sha256()) == 64
        assert len(conj.targets) >= 1
        assert len(conj.cited_references) >= 1


def test_conjecture_sha256_is_deterministic(sample_bacteria_conjecture: ConjectureInput) -> None:
    h1 = sample_bacteria_conjecture.content_sha256()
    clone = ConjectureInput.model_validate(sample_bacteria_conjecture.model_dump())
    assert h1 == clone.content_sha256()


def test_invalid_conjecture_id_rejected(sample_bacteria_conjecture: ConjectureInput) -> None:
    bad = sample_bacteria_conjecture.model_dump()
    bad["conjecture_id"] = "bad id with spaces!"
    with pytest.raises(ValidationError):
        ConjectureInput.model_validate(bad)
