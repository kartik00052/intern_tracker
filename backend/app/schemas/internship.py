import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


def as_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if value is None or value == "":
        return []
    return [value]


class SourceRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: str
    ats_job_id: str | None = None
    url: str
    discovered_at: datetime
    field_provenance: dict[str, str] = Field(default_factory=dict)


class LinkCheckRead(BaseModel):
    internship_id: uuid.UUID
    http_status: int | None = None
    latency_ms: int | None = None
    redirect_to: str | None = None
    checked_at: datetime
    history: list[dict[str, Any]] = Field(default_factory=list)


class InternshipRead(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    title: str
    normalized_title: str | None = None
    location: str | None = None
    city: str | None = None
    country: str | None = None
    remote: bool
    employment_type: str | None = None
    stipend_min: float | None = None
    stipend_max: float | None = None
    currency: str | None = None
    duration_months: int | None = None
    deadline: date | None = None
    posted_at: datetime | None = None
    discovered_at: datetime
    last_verified_at: datetime | None = None
    status: str
    ats: str
    apply_url: str
    skills: list[str] = Field(default_factory=list)
    experience: str | None = None
    source_records: list[SourceRecordRead] = Field(default_factory=list)
    content_hash: str | None = None
    duplicate_count: int = 0
    link_check: LinkCheckRead | None = None


class FacetItem(BaseModel):
    value: str | int | float
    label: str
    count: int


class Facets(BaseModel):
    locations: list[FacetItem] = Field(default_factory=list)
    cities: list[FacetItem] = Field(default_factory=list)
    ats: list[FacetItem] = Field(default_factory=list)
    statuses: list[FacetItem] = Field(default_factory=list)
    skills: list[FacetItem] = Field(default_factory=list)
    duration: list[FacetItem] = Field(default_factory=list)


class InternshipSearchParams(BaseModel):
    q: str = ""
    location: list[str] = Field(default_factory=list)
    remote: bool | None = None
    ats: list[str] = Field(default_factory=list)
    status: list[str] = Field(default_factory=list)
    stipendMin: float | None = None
    stipendMax: float | None = None
    duration: list[int] = Field(default_factory=list)
    postedWithin: str | None = None
    skills: list[str] = Field(default_factory=list)
    hasDeadline: bool | None = None
    stipendStated: bool | None = None
    sort: str = "newest"
    page: int = Field(default=1, ge=1)
    pageSize: int = Field(default=10, ge=1, le=100)

    @field_validator("location", "ats", "status", "skills", mode="before")
    @classmethod
    def split_lists(cls, value: Any) -> list[Any]:
        return as_list(value)

    @field_validator("duration", mode="before")
    @classmethod
    def split_durations(cls, value: Any) -> list[int]:
        return [int(item) for item in as_list(value) if str(item).isdigit()]


class PaginatedInternshipsResponse(BaseModel):
    items: list[InternshipRead]
    total: int
    page: int
    pageSize: int
    totalPages: int
    facets: Facets


class CompanyRead(BaseModel):
    id: uuid.UUID
    name: str
    domain: str | None = None
    careers_url: str | None = None
    ats: str
    last_crawled_at: datetime | None = None
    open_roles: int = 0
    sample_roles: int = 0
    spark: list[int] = Field(default_factory=list)
    internships: list[InternshipRead] | None = None


class CrawlRunRead(BaseModel):
    id: uuid.UUID
    adapter: str
    target: str
    started_at: datetime
    duration_s: int
    status: str
    discovered: int
    new: int
    errors: int
    error_detail: str | None = None


class DiscoveryPoint(BaseModel):
    date: str
    label: str
    discovered: int
    published: int


class AtsBreakdown(BaseModel):
    ats: str
    count: int
    share: float


class LinkHealthItem(BaseModel):
    status: str
    label: str
    count: int
    percent: float


class Stage(BaseModel):
    key: str
    name: str
    description: str
    count: int
    discarded: int


class OverviewRead(BaseModel):
    liveCount: int
    totalRecords: int
    verifiedAt: datetime | None = None
    lastCrawlAt: datetime | None = None
    discovered24h: int
    discovered7d: int
    newCompanies7d: int
    medianVerifyMinutes: float
    discovery: list[DiscoveryPoint]
    atsBreakdown: list[AtsBreakdown]
    linkHealth: list[LinkHealthItem]
    stages: list[Stage]
    newIds: list[str]
    newArrivals: list[InternshipRead]


class PipelineRead(BaseModel):
    stages: list[Stage]
    discovered: int
    discarded: int
    published: int
    lastCrawlAt: datetime | None = None
