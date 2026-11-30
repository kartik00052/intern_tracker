from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.dependencies.db import get_db
from app.api.serializers import build_overview, build_stages, serialize_internship
from app.models.company import Company
from app.models.crawl_run import CrawlRun
from app.models.internship import Internship
from app.models.source_record import SourceRecord
from app.schemas.internship import OverviewRead, PipelineRead

router = APIRouter(prefix="", tags=["Analytics"])


async def load_data(
    db: AsyncSession,
) -> tuple[list[Internship], list[CrawlRun], list[Company]]:
    internship_result = await db.execute(
        select(Internship)
        .options(
            selectinload(Internship.company),
            selectinload(Internship.source_records).selectinload(SourceRecord.source),
            selectinload(Internship.link_checks),
        )
        .where(Internship.classification == "internship")
    )
    run_result = await db.execute(select(CrawlRun))
    company_result = await db.execute(select(Company))
    return (
        list(internship_result.scalars().all()),
        list(run_result.scalars().all()),
        list(company_result.scalars().all()),
    )


@router.get("/overview", response_model=OverviewRead)
async def get_overview(db: AsyncSession = Depends(get_db)) -> OverviewRead:
    internships, runs, companies = await load_data(db)
    serialized = [serialize_internship(item) for item in internships]
    return build_overview(internships, runs, companies, serialized)


@router.get("/pipeline", response_model=PipelineRead)
async def get_pipeline(db: AsyncSession = Depends(get_db)) -> PipelineRead:
    internships, runs, _ = await load_data(db)
    discovered = sum(run.discovered for run in runs)
    published = len(internships)
    last_crawl_at = max((run.started_at for run in runs), default=None)
    return PipelineRead(
        stages=build_stages(discovered, published),
        discovered=discovered,
        discarded=max(0, discovered - published),
        published=published,
        lastCrawlAt=last_crawl_at,
    )
