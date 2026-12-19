"""Scientific database API clients with local caching and rate limiting."""

from conjectures_auditor.clients.crossref_client import CrossrefClient
from conjectures_auditor.clients.datacite_client import DataCiteClient
from conjectures_auditor.clients.europe_pmc import EuropePmcClient
from conjectures_auditor.clients.http_cache import DiskApiCache, HostRateLimiter
from conjectures_auditor.clients.ncbi_client import NcbiEntrezClient
from conjectures_auditor.clients.openalex_client import OpenAlexClient
from conjectures_auditor.clients.uniprot_client import UniProtClient

__all__ = [
    "CrossrefClient",
    "DataCiteClient",
    "DiskApiCache",
    "EuropePmcClient",
    "HostRateLimiter",
    "NcbiEntrezClient",
    "OpenAlexClient",
    "UniProtClient",
]
