from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.db import get_db
from app.api.serializers import serialize_crawl_run
from app.models.crawl_run import CrawlRun

router = APIRouter(prefix="/crawl-runs", tags=["Crawl runs"])


@router.get("", response_model=list[dict[str, Any]])
async def list_crawl_runs(db: AsyncSession = Depends(get_db)) -> list[dict[str, Any]]:
    result = await db.execute(select(CrawlRun).order_by(CrawlRun.started_at.desc()))
    return [
        serialize_crawl_run(run).model_dump(mode="json")
        for run in result.scalars().all()
    ]
