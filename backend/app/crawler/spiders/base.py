import hashlib
import uuid
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import orjson

from app.utils.safe_http import SafeHTTPClient

ATS_GREENHOUSE = "greenhouse"
ATS_LEVER = "lever"
SUPPORTED_ATS = frozenset({ATS_GREENHOUSE, ATS_LEVER})


@dataclass
class CompanyTarget:
    source_id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    ats: str
    board_token: str
    base_url: str
    careers_url: str | None = None


@dataclass
class SourceFetch:
    source_id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    url: str
    payload: dict[str, Any] | list[Any]
    payload_text: str
    content_hash: str
    fetched_at: datetime
    http_status: int
    size_bytes: int

    @property
    def raw_jobs(self) -> list[dict[str, Any]]:
        if isinstance(self.payload, dict):
            jobs = self.payload.get("jobs")
            return (
                [job for job in jobs if isinstance(job, dict)]
                if isinstance(jobs, list)
                else []
            )
        return [job for job in self.payload if isinstance(job, dict)]


@dataclass
class JobCandidate:
    source_id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    ats: str
    ats_job_id: str
    source_url: str
    application_url: str
    title: str
    location: str | None = None
    department: str | None = None
    employment_type: str | None = None
    posted_at: datetime | None = None
    description_html: str | None = None
    description_text: str | None = None
    content_hash: str = ""
    fetched_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    extracted_fields: dict[str, Any] = field(default_factory=dict)
    inferred_fields: dict[str, Any] = field(default_factory=dict)


@dataclass
class RawJobRecord:
    source_adapter: str
    source_url: str
    raw_payload: str
    payload_hash: str
    company_id: uuid.UUID
    content_type: str = "application/json"
    ats_job_id: str | None = None
    crawled_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class ExtractedJob:
    source_adapter: str
    company_id: uuid.UUID
    title: str
    application_url: str
    source_url: str
    ats_job_id: str | None = None
    department: str | None = None
    location: str | None = None
    is_remote: bool = False
    remote_type: str | None = None
    description_text: str | None = None
    extracted_fields: dict[str, Any] = field(default_factory=dict)
    inferred_fields: dict[str, Any] = field(default_factory=dict)


class BaseSourceAdapter(ABC):
    ats_name: str

    def __init__(self, client: SafeHTTPClient | None = None) -> None:
        self._client = client
        self._owns_client = client is None

    async def _get_client(self) -> SafeHTTPClient:
        if self._client is None:
            self._client = SafeHTTPClient()
        return self._client

    async def close(self) -> None:
        if self._owns_client and self._client is not None:
            await self._client.close()

    @abstractmethod
    async def discover_jobs(self, target: CompanyTarget) -> SourceFetch:
        """Fetch the official public board listing and return a raw snapshot."""

    @abstractmethod
    def parse_job(self, fetch: SourceFetch, raw_job: dict[str, Any]) -> JobCandidate:
        """Parse one raw ATS job object into a candidate record."""

    async def collect(
        self, target: CompanyTarget
    ) -> tuple[SourceFetch, list[JobCandidate]]:
        fetch = await self.discover_jobs(target)
        candidates = [self.parse_job(fetch, raw_job) for raw_job in fetch.raw_jobs]
        return fetch, candidates

    async def fetch_jobs(self, target: CompanyTarget) -> AsyncIterator[RawJobRecord]:
        fetch = await self.discover_jobs(target)
        for raw_job in fetch.raw_jobs:
            payload = orjson.dumps(raw_job)
            identifier = raw_job.get("id") or raw_job.get("ats_job_id")
            yield RawJobRecord(
                source_adapter=self.ats_name,
                source_url=fetch.url,
                raw_payload=payload.decode("utf-8"),
                payload_hash=hashlib.sha256(payload).hexdigest(),
                company_id=target.company_id,
                ats_job_id=str(identifier) if identifier is not None else None,
                crawled_at=fetch.fetched_at,
            )
