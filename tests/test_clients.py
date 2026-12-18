"""Offline unit tests for Crossref, Europe PMC, UniProtKB, and DiskApiCache."""

from __future__ import annotations

from pathlib import Path

import httpx
import respx

from conjectures_auditor.clients import (
    CrossrefClient,
    DiskApiCache,
    EuropePmcClient,
    UniProtClient,
)
from conjectures_auditor.config import AuditorSettings


def test_disk_api_cache_roundtrip(tmp_path: Path) -> None:
    cache = DiskApiCache(tmp_path / "cache.db", ttl_seconds=3600, enabled=True)
    assert cache.get("ns", {"k": 1}) is None
    cache.set("ns", {"k": 1}, {"hello": "world"})
    assert cache.get("ns", {"k": 1}) == {"hello": "world"}


@respx.mock
def test_crossref_resolves_and_detects_retraction(tmp_settings: AuditorSettings) -> None:
    respx.get("https://api.crossref.org/works/10.1038%2F248152a0").mock(
        return_value=httpx.Response(
            200,
            json={
                "message": {
                    "DOI": "10.1038/248152a0",
                    "title": ["Second naturally occurring beta-galactosidase in E. coli"],
                    "container-title": ["Nature"],
                    "published-print": {"date-parts": [[1974, 3, 8]]},
                }
            },
        )
    )
    respx.get("https://api.crossref.org/works/10.9999%2Fretracted.1").mock(
        return_value=httpx.Response(
            200,
            json={
                "message": {
                    "DOI": "10.9999/retracted.1",
                    "title": ["Retracted: Bogus claim"],
                    "updated-by": [{"type": "retraction", "label": "Retraction"}],
                }
            },
        )
    )
    respx.get("https://api.crossref.org/works/10.9999%2Fmissing").mock(
        return_value=httpx.Response(404)
    )

    client = CrossrefClient(settings=tmp_settings, cache=DiskApiCache(tmp_settings.cache_db_path))

    ok = client.lookup_doi("https://doi.org/10.1038/248152a0")
    assert ok["found"] is True
    assert ok["year"] == 1974
    assert ok["is_retracted"] is False

    retracted = client.lookup_doi("10.9999/retracted.1")
    assert retracted["found"] is True
    assert retracted["is_retracted"] is True

    missing = client.lookup_doi("10.9999/missing")
    assert missing["found"] is False


@respx.mock
def test_europe_pmc_parses_preprints_and_citations(tmp_settings: AuditorSettings) -> None:
    respx.get(EuropePmcClient.SEARCH_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "resultList": {
                    "result": [
                        {
                            "source": "PPR",
                            "id": "PPR12345",
                            "title": "Preprint on phage RNA-guided nucleases.",
                            "pubYear": "2026",
                            "doi": "10.1101/2026.01.01.123456",
                            "citedByCount": 4,
                            "authorString": "Doe J, Smith A",
                            "pubTypeList": {"pubType": ["Preprint"]},
                        }
                    ]
                }
            },
        )
    )

    client = EuropePmcClient(settings=tmp_settings)
    hits = client.search("phage nuclease")
    assert len(hits) == 1
    assert hits[0]["is_preprint"] is True
    assert hits[0]["cited_by_count"] == 4
    assert hits[0]["doi"] == "10.1101/2026.01.01.123456"


@respx.mock
def test_uniprot_parses_reviewed_entry_and_domains(tmp_settings: AuditorSettings) -> None:
    respx.get("https://rest.uniprot.org/uniprotkb/P06864.json").mock(
        return_value=httpx.Response(
            200,
            json={
                "primaryAccession": "P06864",
                "uniProtkbId": "EBGA_ECOLI",
                "entryType": "UniProtKB reviewed (Swiss-Prot)",
                "annotationScore": 4.0,
                "proteinExistence": "1: Evidence at protein level",
                "proteinDescription": {
                    "recommendedName": {
                        "fullName": {"value": "Evolved beta-galactosidase subunit alpha"}
                    }
                },
                "comments": [
                    {
                        "commentType": "FUNCTION",
                        "texts": [{"value": "Natural substrate is unknown."}],
                    }
                ],
                "uniProtKBCrossReferences": [
                    {
                        "database": "InterPro",
                        "id": "IPR006101",
                        "properties": [{"key": "EntryName", "value": "Glyco_hydro_2"}],
                    },
                    {
                        "database": "GO",
                        "id": "GO:0004565",
                        "properties": [{"key": "GoTerm", "value": "F:beta-galactosidase activity"}],
                    },
                ],
            },
        )
    )

    client = UniProtClient(settings=tmp_settings)
    rec = client.get_by_accession("P06864")
    assert rec is not None
    assert rec["uniprot_accession"] == "P06864"
    assert rec["uniprot_reviewed"] is True
    assert rec["uniprot_annotation_score"] == 4
    assert "IPR006101: Glyco_hydro_2" in rec["interpro_domains"]
    assert rec["alphafold_url"] == "https://alphafold.ebi.ac.uk/entry/P06864"
