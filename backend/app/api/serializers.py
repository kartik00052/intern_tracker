from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Any

from app.models.company import Company
from app.models.crawl_run import CrawlRun
from app.models.internship import Internship
from app.schemas.internship import (
    AtsBreakdown,
    CompanyRead,
    CrawlRunRead,
    DiscoveryPoint,
    FacetItem,
    Facets,
    InternshipRead,
    LinkCheckRead,
    LinkHealthItem,
    OverviewRead,
    SourceRecordRead,
    Stage,
)

ALL_ATS = ["greenhouse", "lever", "ashby", "smartrecruiters", "generic"]
ALL_STATUSES = ["live", "redirected", "closed", "dead"]
STAGE_NAMES = [
    ("discover", "Discover", "Boards matched from verified source registry"),
    ("crawl", "Crawl", "Public ATS endpoints fetched this run"),
    ("extract", "Extract", "Raw postings parsed into candidates"),
    ("normalize", "Normalize", "Conservative Stage 1 normalization"),
    ("verify", "Verify", "Application link checks (Stage 3)"),
    ("publish", "Publish", "Internships served by the API"),
]


def as_float(value: Any) -> float | None:
    return None if value is None else float(value)


def serialize_status(value: str) -> str:
    return "live" if value == "active" else value


def serialize_internship(record: Internship) -> InternshipRead:
    source_records = [
        SourceRecordRead(
            source=item.source.ats_name if item.source else "unknown",
            ats_job_id=item.ats_job_id,
            url=item.source_url,
            discovered_at=item.first_seen_at,
            field_provenance=item.field_provenance or {},
        )
        for item in record.source_records
    ]
    link_check = None
    if record.link_checks:
        checks = sorted(record.link_checks, key=lambda item: item.checked_at)
        latest = checks[-1]
        link_check = LinkCheckRead(
            internship_id=record.id,
            http_status=latest.http_status,
            latency_ms=latest.latency_ms,
            redirect_to=latest.redirect_to,
            checked_at=latest.checked_at,
            history=[
                {"status": item.http_status, "checked_at": item.checked_at.isoformat()}
                for item in checks
            ],
        )
    return InternshipRead(
        id=record.id,
        company_id=record.company_id,
        company_name=record.company.name if record.company else "",
        title=record.title,
        normalized_title=record.normalized_title,
        location=record.location,
        city=record.city,
        country=record.country,
        remote=record.is_remote,
        employment_type=record.employment_type,
        stipend_min=as_float(record.stipend_min),
        stipend_max=as_float(record.stipend_max),
        currency=record.currency,
        duration_months=record.duration_months,
        deadline=record.deadline,
        posted_at=record.posted_at,
        discovered_at=record.discovered_at,
        last_verified_at=record.last_verified_at,
        status=serialize_status(record.status),
        ats=record.ats,
        apply_url=record.apply_url,
        skills=list(record.skills or []),
        experience=record.experience,
        source_records=source_records,
        content_hash=record.content_hash,
        duplicate_count=len(source_records),
        link_check=link_check,
    )


def serialize_company(
    company: Company,
    internships: list[Internship],
    ats: str,
    last_crawled_at: datetime | None,
) -> CompanyRead:
    now = datetime.now(UTC)
    bucket = timedelta(days=7)
    spark: list[int] = []
    for index in range(10):
        end = now - (9 - index) * bucket
        start = end - bucket
        spark.append(
            sum(
                1
                for item in internships
                if start
                <= (
                    item.discovered_at.astimezone(UTC)
                    if item.discovered_at.tzinfo
                    else item.discovered_at
                )
                < end
            )
        )
    published = [
        item
        for item in internships
        if item.status == "active" and item.classification == "internship"
    ]
    return CompanyRead(
        id=company.id,
        name=company.name,
        domain=company.domain,
        careers_url=company.careers_url,
        ats=ats,
        last_crawled_at=last_crawled_at,
        open_roles=len(published),
        sample_roles=len(published),
        spark=spark,
    )


def serialize_crawl_run(run: CrawlRun) -> CrawlRunRead:
    return CrawlRunRead(
        id=run.id,
        adapter=run.adapter,
        target=run.target,
        started_at=run.started_at,
        duration_s=run.duration_s,
        status=run.status,
        discovered=run.discovered,
        new=run.new,
        errors=run.errors,
        error_detail=run.error_summary,
    )


def build_stages(discovered: int, published: int) -> list[Stage]:
    discarded = max(0, discovered - published)
    counts = {
        "discover": (discovered, 0),
        "crawl": (discovered, 0),
        "extract": (discovered, 0),
        "normalize": (published, discarded),
        "verify": (0, 0),
        "publish": (published, 0),
    }
    return [
        Stage(
            key=key,
            name=name,
            description=description,
            count=counts[key][0],
            discarded=counts[key][1],
        )
        for key, name, description in STAGE_NAMES
    ]


def build_facets(items: list[dict[str, Any]]) -> Facets:
    return Facets(
        **{key: [FacetItem(**item) for item in value] for key, value in items.items()}
    )


def build_overview(
    internships: list[Internship],
    runs: list[CrawlRun],
    companies: list[Company],
    serialized: list[InternshipRead],
) -> OverviewRead:
    now = datetime.now(UTC)
    discovered = sum(run.discovered for run in runs)
    published = len(internships)
    ats_counts = {item.ats: 0 for item in internships}
    for item in internships:
        ats_counts[item.ats] = ats_counts.get(item.ats, 0) + 1
    discovery: list[DiscoveryPoint] = []
    for offset in range(30):
        day = (now - timedelta(days=29 - offset)).date()
        day_items = [item for item in internships if item.discovered_at.date() == day]
        discovery.append(
            DiscoveryPoint(
                date=day.isoformat(),
                label=day.strftime("%b %d"),
                discovered=len(day_items),
                published=len(day_items),
            )
        )
    last_crawl_at = max((run.started_at for run in runs), default=None)
    verified_times = [
        item.last_verified_at for item in internships if item.last_verified_at
    ]
    verified_at = max(verified_times, default=None)
    median_minutes = (
        float(
            median(
                [
                    (item.last_verified_at - item.fetched_at).total_seconds() / 60
                    for item in internships
                    if item.last_verified_at
                ]
            )
        )
        if verified_times
        else 0.0
    )
    new_ids = [str(item.id) for item in serialized[:6]]
    return OverviewRead(
        liveCount=published,
        totalRecords=published,
        verifiedAt=verified_at,
        lastCrawlAt=last_crawl_at,
        discovered24h=sum(
            1 for item in internships if now - item.discovered_at <= timedelta(hours=24)
        ),
        discovered7d=sum(
            1 for item in internships if now - item.discovered_at <= timedelta(days=7)
        ),
        newCompanies7d=sum(
            1 for company in companies if now - company.created_at <= timedelta(days=7)
        ),
        medianVerifyMinutes=median_minutes,
        discovery=discovery,
        atsBreakdown=[
            AtsBreakdown(
                ats=ats,
                count=ats_counts.get(ats, 0),
                share=ats_counts.get(ats, 0) / published if published else 0.0,
            )
            for ats in ALL_ATS
        ],
        linkHealth=[
            LinkHealthItem(status=status, label=status.title(), count=0, percent=0.0)
            for status in ALL_STATUSES
        ],
        stages=build_stages(discovered, published),
        newIds=new_ids,
        newArrivals=serialized[:6],
    )
