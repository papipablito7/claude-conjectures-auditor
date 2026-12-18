"""Application configuration loaded from environment variables and defaults."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuditorSettings(BaseSettings):
    """Runtime settings for API clients, caching, and storage paths."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ncbi_email: str = Field(
        default="claude-conjectures-auditor@users.noreply.github.com",
        validation_alias="NCBI_EMAIL",
        description="Contact email passed to NCBI Entrez E-utilities.",
    )
    ncbi_api_key: str | None = Field(
        default=None,
        validation_alias="NCBI_API_KEY",
        description="Optional NCBI API key (increases throughput from 3 to 10 req/s).",
    )
    tool_name: str = Field(
        default="claude_conjectures_auditor",
        description="Tool identifier sent to NCBI/Crossref/UniProt APIs.",
    )
    http_timeout_seconds: float = Field(default=25.0, ge=1.0, le=120.0)
    cache_ttl_seconds: int = Field(
        default=604_800,  # 7 days
        validation_alias="CCA_CACHE_TTL_SECONDS",
        ge=0,
    )
    cache_db_path: Path = Field(default=Path(".cache/api_cache.db"))
    audit_db_path: Path = Field(default=Path("data/audit.db"))
    conjectures_dir: Path = Field(default=Path("data/conjectures"))
    reports_dir: Path = Field(default=Path("reports"))

    @property
    def ncbi_requests_per_second(self) -> float:
        """Respect NCBI E-utilities rate limits cleanly."""
        return 8.0 if self.ncbi_api_key else 2.5

    @property
    def user_agent(self) -> str:
        """Polite User-Agent header for Crossref, Europe PMC, and UniProt."""
        return (
            f"ClaudeConjecturesAuditor/0.1.0 "
            f"(https://github.com/claude-conjectures-auditor; mailto:{self.ncbi_email})"
        )
