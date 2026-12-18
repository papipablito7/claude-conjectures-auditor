"""Normalized SQLite repository for conjectures, audit runs, evidence, and scores."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from conjectures_auditor.models import (
    AuditDossier,
    CitationAuditRecord,
    ClinicalVariantSummary,
    ConjectureInput,
    LiteratureHit,
    ProteinGeneRecord,
    ScoreBreakdown,
    WetLabRecommendation,
)

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS conjectures (
    conjecture_id TEXT PRIMARY KEY,
    catalog_slug TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    title TEXT NOT NULL,
    organism TEXT NOT NULL,
    organism_group TEXT NOT NULL,
    is_human INTEGER NOT NULL,
    mechanism_category TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    ingested_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    conjecture_id TEXT NOT NULL,
    conjecture_sha256 TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    tool_version TEXT NOT NULL,
    queries_json TEXT NOT NULL,
    status TEXT NOT NULL,
    FOREIGN KEY (conjecture_id) REFERENCES conjectures(conjecture_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS citations_checked (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    identifier_type TEXT NOT NULL,
    identifier_value TEXT,
    status TEXT NOT NULL,
    is_retracted INTEGER NOT NULL,
    keyword_overlap_score REAL NOT NULL,
    payload_json TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES audit_runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS literature_hits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    source TEXT NOT NULL,
    pmid TEXT,
    doi TEXT,
    year INTEGER,
    is_preprint INTEGER NOT NULL,
    signal TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES audit_runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS protein_gene_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    queried_entity TEXT NOT NULL,
    uniprot_accession TEXT,
    ncbi_gene_id TEXT,
    is_uncharacterized INTEGER NOT NULL,
    alignment_assessment TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES audit_runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS clinical_summaries (
    run_id INTEGER PRIMARY KEY,
    applicable INTEGER NOT NULL,
    gene_symbol TEXT,
    total_clinvar_records INTEGER NOT NULL,
    pathogenic_count INTEGER NOT NULL,
    likely_pathogenic_count INTEGER NOT NULL,
    payload_json TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES audit_runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_scores (
    run_id INTEGER PRIMARY KEY,
    total_score REAL NOT NULL,
    traffic_light TEXT NOT NULL,
    hard_flags_count INTEGER NOT NULL,
    score_json TEXT NOT NULL,
    wetlab_json TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES audit_runs(run_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_audit_runs_conjecture ON audit_runs(conjecture_id, run_id DESC);
CREATE INDEX IF NOT EXISTS idx_scores_traffic_light ON audit_scores(traffic_light);
"""


class AuditRepository:
    """Manages idempotent ingestion and versioned audit persistence in SQLite."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def upsert_conjecture(self, conjecture: ConjectureInput) -> tuple[str, bool]:
        """Insert or update a conjecture idempotently. Returns (sha256, changed)."""
        now = datetime.now(UTC).isoformat()
        digest = conjecture.content_sha256()
        payload = conjecture.model_dump_json()

        with self._connect() as conn:
            existing = conn.execute(
                "SELECT content_sha256 FROM conjectures WHERE conjecture_id = ?",
                (conjecture.conjecture_id,),
            ).fetchone()

            if existing is not None and existing["content_sha256"] == digest:
                return digest, False

            if existing is None:
                conn.execute(
                    """
                    INSERT INTO conjectures (
                        conjecture_id, catalog_slug, content_sha256, title, organism,
                        organism_group, is_human, mechanism_category, payload_json,
                        ingested_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        conjecture.conjecture_id,
                        conjecture.catalog_slug,
                        digest,
                        conjecture.title,
                        conjecture.organism,
                        conjecture.organism_group,
                        int(conjecture.is_human),
                        conjecture.mechanism_category.value,
                        payload,
                        now,
                        now,
                    ),
                )
            else:
                conn.execute(
                    """
                    UPDATE conjectures
                    SET catalog_slug = ?, content_sha256 = ?, title = ?, organism = ?,
                        organism_group = ?, is_human = ?, mechanism_category = ?,
                        payload_json = ?, updated_at = ?
                    WHERE conjecture_id = ?
                    """,
                    (
                        conjecture.catalog_slug,
                        digest,
                        conjecture.title,
                        conjecture.organism,
                        conjecture.organism_group,
                        int(conjecture.is_human),
                        conjecture.mechanism_category.value,
                        payload,
                        now,
                        conjecture.conjecture_id,
                    ),
                )
        return digest, True

    def list_conjectures(self) -> list[ConjectureInput]:
        """Return all ingested conjectures ordered by catalog slug / ID."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT payload_json FROM conjectures ORDER BY CAST(catalog_slug AS INTEGER), conjecture_id"
            ).fetchall()
        return [ConjectureInput.model_validate_json(row["payload_json"]) for row in rows]

    def get_conjecture(self, conjecture_id: str) -> ConjectureInput | None:
        """Fetch a single conjecture by ID."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM conjectures WHERE conjecture_id = ?",
                (conjecture_id,),
            ).fetchone()
        if row is None:
            return None
        return ConjectureInput.model_validate_json(row["payload_json"])

    def save_audit_dossier(self, dossier: AuditDossier, started_at_utc: datetime | None = None) -> int:
        """Persist a full audit run across normalized tables and return run_id."""
        started = (started_at_utc or dossier.audited_at_utc).isoformat()
        completed = dossier.audited_at_utc.isoformat()

        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO audit_runs (
                    conjecture_id, conjecture_sha256, started_at, completed_at,
                    tool_version, queries_json, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dossier.conjecture.conjecture_id,
                    dossier.conjecture_sha256,
                    started,
                    completed,
                    dossier.tool_version,
                    json.dumps(dossier.queries_executed),
                    "COMPLETED",
                ),
            )
            run_id = int(cursor.lastrowid)

            for cit in dossier.citations_checked:
                conn.execute(
                    """
                    INSERT INTO citations_checked (
                        run_id, identifier_type, identifier_value, status,
                        is_retracted, keyword_overlap_score, payload_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        cit.identifier_type,
                        cit.identifier_value,
                        cit.status.value,
                        int(cit.is_retracted),
                        cit.keyword_overlap_score,
                        cit.model_dump_json(),
                    ),
                )

            for hit in dossier.literature_hits:
                conn.execute(
                    """
                    INSERT INTO literature_hits (
                        run_id, source, pmid, doi, year, is_preprint, signal, payload_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        hit.source,
                        hit.pmid,
                        hit.doi,
                        hit.year,
                        int(hit.is_preprint),
                        hit.signal.value,
                        hit.model_dump_json(),
                    ),
                )

            for rec in dossier.protein_gene_records:
                conn.execute(
                    """
                    INSERT INTO protein_gene_records (
                        run_id, queried_entity, uniprot_accession, ncbi_gene_id,
                        is_uncharacterized, alignment_assessment, payload_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        rec.queried_entity,
                        rec.uniprot_accession,
                        rec.ncbi_gene_id,
                        int(rec.is_uncharacterized),
                        rec.alignment_assessment,
                        rec.model_dump_json(),
                    ),
                )

            clin = dossier.clinical_summary
            conn.execute(
                """
                INSERT INTO clinical_summaries (
                    run_id, applicable, gene_symbol, total_clinvar_records,
                    pathogenic_count, likely_pathogenic_count, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    int(clin.applicable),
                    clin.gene_symbol,
                    clin.total_clinvar_records,
                    clin.pathogenic_count,
                    clin.likely_pathogenic_count,
                    clin.model_dump_json(),
                ),
            )

            conn.execute(
                """
                INSERT INTO audit_scores (
                    run_id, total_score, traffic_light, hard_flags_count, score_json, wetlab_json
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    dossier.score.total_score,
                    dossier.score.traffic_light.value,
                    len(dossier.score.hard_flags),
                    dossier.score.model_dump_json(),
                    dossier.wetlab_plan.model_dump_json(),
                ),
            )

        dossier.run_id = run_id
        return run_id

    def get_latest_dossier(self, conjecture_id: str) -> AuditDossier | None:
        """Reconstruct the latest AuditDossier for a given conjecture_id."""
        with self._connect() as conn:
            run_row = conn.execute(
                """
                SELECT * FROM audit_runs
                WHERE conjecture_id = ?
                ORDER BY run_id DESC
                LIMIT 1
                """,
                (conjecture_id,),
            ).fetchone()
            if run_row is None:
                return None

            return self._hydrate_dossier(conn, run_row)

    def get_audited_sha256_map(self) -> dict[str, str]:
        """Return {conjecture_id: conjecture_sha256} for the latest COMPLETED run of each conjecture."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT ar.conjecture_id, ar.conjecture_sha256
                FROM audit_runs ar
                INNER JOIN (
                    SELECT conjecture_id, MAX(run_id) AS max_run_id
                    FROM audit_runs
                    WHERE status = 'COMPLETED'
                    GROUP BY conjecture_id
                ) latest ON ar.run_id = latest.max_run_id
                """
            ).fetchall()
        return {str(r["conjecture_id"]): str(r["conjecture_sha256"]) for r in rows}

    def list_latest_dossiers(self) -> list[AuditDossier]:
        """Return the latest AuditDossier for every audited conjecture."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT ar.*
                FROM audit_runs ar
                INNER JOIN (
                    SELECT conjecture_id, MAX(run_id) AS max_run_id
                    FROM audit_runs
                    GROUP BY conjecture_id
                ) latest ON ar.run_id = latest.max_run_id
                INNER JOIN conjectures c ON c.conjecture_id = ar.conjecture_id
                ORDER BY CAST(c.catalog_slug AS INTEGER), c.conjecture_id
                """
            ).fetchall()
            return [self._hydrate_dossier(conn, row) for row in rows]

    def _hydrate_dossier(self, conn: sqlite3.Connection, run_row: sqlite3.Row) -> AuditDossier:
        run_id = int(run_row["run_id"])
        conj_row = conn.execute(
            "SELECT payload_json FROM conjectures WHERE conjecture_id = ?",
            (run_row["conjecture_id"],),
        ).fetchone()
        conjecture = ConjectureInput.model_validate_json(conj_row["payload_json"])

        cit_rows = conn.execute(
            "SELECT payload_json FROM citations_checked WHERE run_id = ? ORDER BY id",
            (run_id,),
        ).fetchall()
        lit_rows = conn.execute(
            "SELECT payload_json FROM literature_hits WHERE run_id = ? ORDER BY id",
            (run_id,),
        ).fetchall()
        prot_rows = conn.execute(
            "SELECT payload_json FROM protein_gene_records WHERE run_id = ? ORDER BY id",
            (run_id,),
        ).fetchall()
        clin_row = conn.execute(
            "SELECT payload_json FROM clinical_summaries WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        score_row = conn.execute(
            "SELECT score_json, wetlab_json FROM audit_scores WHERE run_id = ?",
            (run_id,),
        ).fetchone()

        return AuditDossier(
            conjecture=conjecture,
            conjecture_sha256=run_row["conjecture_sha256"],
            run_id=run_id,
            audited_at_utc=datetime.fromisoformat(run_row["completed_at"]),
            tool_version=run_row["tool_version"],
            queries_executed=json.loads(run_row["queries_json"]),
            citations_checked=[
                CitationAuditRecord.model_validate_json(r["payload_json"]) for r in cit_rows
            ],
            literature_hits=[
                LiteratureHit.model_validate_json(r["payload_json"]) for r in lit_rows
            ],
            protein_gene_records=[
                ProteinGeneRecord.model_validate_json(r["payload_json"]) for r in prot_rows
            ],
            clinical_summary=ClinicalVariantSummary.model_validate_json(clin_row["payload_json"]),
            score=ScoreBreakdown.model_validate_json(score_row["score_json"]),
            wetlab_plan=WetLabRecommendation.model_validate_json(score_row["wetlab_json"]),
        )
