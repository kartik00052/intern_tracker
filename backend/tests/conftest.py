import asyncio
import json
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import orjson
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.crawler.pipelines.normalization import NormalizedInternship
from app.crawler.spiders.base import (
    ATS_GREENHOUSE,
    ATS_LEVER,
    CompanyTarget,
    JobCandidate,
    SourceFetch,
)
from app.db.base import Base
from app.models import Company, CrawlRun, RawSnapshot, Source
from app.repositories.internship_repo import InternshipRepository
from app.utils.text import sha256_json

_policy = getattr(asyncio, "WindowsSelectorEventLoopPolicy", None)
if _policy is not None:
    asyncio.set_event_loop_policy(_policy())

FIXTURES_DIR = Path(__file__).parent / "fixtures"
GREENHOUSE_URL = "https://boards-api.greenhouse.io/v1/boards/airtable/jobs?content=true"
LEVER_URL = "https://api.lever.co/v0/postings/alloy?mode=json"


def read_fixture(name: str) -> Any:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


@pytest.fixture
def greenhouse_target() -> CompanyTarget:
    return CompanyTarget(
        source_id=uuid.UUID("10000000-0000-0000-0000-000000000001"),
        company_id=uuid.UUID("20000000-0000-0000-0000-000000000001"),
        company_name="Airtable",
        ats=ATS_GREENHOUSE,
        board_token="airtable",
        base_url=GREENHOUSE_URL,
        careers_url="https://airtable.com/careers",
    )


@pytest.fixture
def lever_target() -> CompanyTarget:
    return CompanyTarget(
        source_id=uuid.UUID("10000000-0000-0000-0000-000000000002"),
        company_id=uuid.UUID("20000000-0000-0000-0000-000000000002"),
        company_name="Alloy",
        ats=ATS_LEVER,
        board_token="alloy",
        base_url=LEVER_URL,
        careers_url="https://alloy.ai/careers",
    )


@pytest.fixture
def greenhouse_payload() -> dict[str, Any]:
    return read_fixture("greenhouse_airtable.json")


@pytest.fixture
def lever_payload() -> list[dict[str, Any]]:
    return read_fixture("lever_alloy.json")


@pytest.fixture
def source_fetch_factory() -> Callable[..., SourceFetch]:
    def factory(target: CompanyTarget, payload: Any) -> SourceFetch:
        fetched_at = datetime.now(UTC)
        payload_text = orjson.dumps(payload).decode("utf-8")
        return SourceFetch(
            source_id=target.source_id,
            company_id=target.company_id,
            company_name=target.company_name,
            url=target.base_url,
            payload=payload,
            payload_text=payload_text,
            content_hash=sha256_json(payload),
            fetched_at=fetched_at,
            http_status=200,
            size_bytes=len(payload_text.encode("utf-8")),
        )

    return factory


@pytest.fixture
def greenhouse_fetch(
    greenhouse_target: CompanyTarget,
    greenhouse_payload: dict[str, Any],
    source_fetch_factory: Callable[..., SourceFetch],
) -> SourceFetch:
    return source_fetch_factory(greenhouse_target, greenhouse_payload)


@pytest.fixture
def lever_fetch(
    lever_target: CompanyTarget,
    lever_payload: list[dict[str, Any]],
    source_fetch_factory: Callable[..., SourceFetch],
) -> SourceFetch:
    return source_fetch_factory(lever_target, lever_payload)


@pytest.fixture
def job_candidate_factory(
    greenhouse_target: CompanyTarget,
) -> Callable[..., JobCandidate]:
    def factory(title: str, **overrides: Any) -> JobCandidate:
        values: dict[str, Any] = {
            "source_id": greenhouse_target.source_id,
            "company_id": greenhouse_target.company_id,
            "company_name": greenhouse_target.company_name,
            "ats": ATS_GREENHOUSE,
            "ats_job_id": "7909563002",
            "source_url": GREENHOUSE_URL,
            "application_url": "https://job-boards.greenhouse.io/airtable/jobs/7909563002",
            "title": title,
        }
        values.update(overrides)
        return JobCandidate(**values)

    return factory


@pytest.fixture
def normalized_factory() -> Callable[..., NormalizedInternship]:
    def factory(
        *,
        company_id: uuid.UUID,
        ats: str = ATS_GREENHOUSE,
        original_job_id: str = "7909563002",
        title: str = "Software Engineering Intern",
        classification: str = "internship",
        classification_reasons: list[str] | None = None,
        content_hash: str | None = None,
        fetched_at: datetime | None = None,
        location: str | None = "San Francisco, CA, USA",
        city: str | None = "San Francisco",
        country: str | None = "United States",
        is_remote: bool = False,
    ) -> NormalizedInternship:
        fetched = fetched_at or datetime.now(UTC)
        return NormalizedInternship(
            company_id=company_id,
            title=title,
            normalized_title=title,
            location=location,
            city=city,
            country=country,
            is_remote=is_remote,
            employment_type="Internship",
            work_mode="remote" if is_remote else None,
            description_text=None,
            skills=[],
            experience=None,
            classification=classification,
            classification_reasons=classification_reasons or ["title_intern_signal"],
            ats=ats,
            source_url=f"https://example.invalid/jobs/{original_job_id}",
            apply_url=f"https://example.invalid/jobs/{original_job_id}/apply",
            original_job_id=original_job_id,
            fetched_at=fetched,
            content_hash=content_hash or uuid.uuid4().hex,
            discovered_at=fetched,
            last_verified_at=None,
            status="active",
            is_verified=False,
            needs_reverification=True,
            search_text=title.lower(),
            field_provenance={"title": f"ats:{ats}.title"},
            evidence=[],
        )

    return factory


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine(
        settings.TEST_DATABASE_URL, future=True, pool_pre_ping=True
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def seeded_db(
    db_session: AsyncSession,
    normalized_factory: Callable[..., NormalizedInternship],
) -> SimpleNamespace:
    now = datetime.now(UTC)
    company = Company(
        name="Airtable", normalized_name="airtable", domain="airtable.com"
    )
    source = Source(
        company=company,
        ats_name=ATS_GREENHOUSE,
        board_token="airtable",
        base_url=GREENHOUSE_URL,
        status="verified",
        last_success_at=now,
        last_http_status=200,
    )
    snapshot = RawSnapshot(
        source_id=source.id,
        url=GREENHOUSE_URL,
        fetched_at=now,
        http_status=200,
        content_hash=sha256_json({"jobs": []}),
        payload={"jobs": []},
        payload_text=orjson.dumps({"jobs": []}).decode("utf-8"),
        size_bytes=11,
    )
    db_session.add_all([company, source])
    await db_session.flush()
    snapshot = RawSnapshot(
        source_id=source.id,
        url=GREENHOUSE_URL,
        fetched_at=now,
        http_status=200,
        content_hash=sha256_json({"jobs": []}),
        payload={"jobs": []},
        payload_text=orjson.dumps({"jobs": []}).decode("utf-8"),
        size_bytes=11,
    )
    db_session.add(snapshot)
    await db_session.flush()

    repository = InternshipRepository(db_session)
    first, first_action = await repository.upsert(
        source.id,
        normalized_factory(
            company_id=company.id,
            original_job_id="7909563002",
            title="Software Engineering Intern",
            content_hash="1" * 64,
            fetched_at=now,
        ),
        snapshot.id,
    )
    second, second_action = await repository.upsert(
        source.id,
        normalized_factory(
            company_id=company.id,
            original_job_id="7909563003",
            title="Product Design Intern",
            content_hash="2" * 64,
            fetched_at=now,
            location="Bengaluru, India",
            city="Bengaluru",
            country="India",
            is_remote=True,
        ),
        snapshot.id,
    )
    crawl_run = CrawlRun(
        source_id=source.id,
        adapter=ATS_GREENHOUSE,
        target="airtable",
        started_at=now,
        finished_at=now,
        duration_s=1,
        status="success",
        discovered=2,
        new=2,
        updated=0,
        unchanged=0,
        errors=0,
    )
    db_session.add(crawl_run)
    await db_session.commit()
    return SimpleNamespace(
        session=db_session,
        company=company,
        source=source,
        snapshot=snapshot,
        internships=[first, second],
        actions=[first_action, second_action],
        normalized_factory=normalized_factory,
    )
