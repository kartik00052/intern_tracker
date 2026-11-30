from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.dependencies.db import get_db
from app.api.serializers import serialize_company, serialize_internship
from app.models.company import Company
from app.models.internship import Internship
from app.models.source import Source
from app.models.source_record import SourceRecord

router = APIRouter(prefix="/companies", tags=["Companies"])


def listify(value: str | None) -> list[str]:
    return [value] if value else []


async def load_company_data(
    db: AsyncSession,
) -> tuple[list[Company], dict[Any, list[Internship]], dict[Any, tuple[str, Any]]]:
    company_result = await db.execute(select(Company))
    source_result = await db.execute(select(Source))
    internship_result = await db.execute(
        select(Internship)
        .options(
            selectinload(Internship.company),
            selectinload(Internship.source_records).selectinload(SourceRecord.source),
        )
        .where(Internship.classification == "internship")
    )
    by_company: dict[Any, list[Internship]] = {}
    for internship in internship_result.scalars().all():
        by_company.setdefault(internship.company_id, []).append(internship)
    source_info: dict[Any, tuple[str, Any]] = {}
    for source in source_result.scalars().all():
        current = source_info.get(source.company_id)
        if (
            current is None
            or source.last_success_at
            and (current[1] is None or source.last_success_at > current[1])
        ):
            source_info[source.company_id] = (source.ats_name, source.last_success_at)
    return list(company_result.scalars().all()), by_company, source_info


@router.get("", response_model=list[dict[str, Any]])
async def list_companies(
    request: Request, db: AsyncSession = Depends(get_db)
) -> list[dict[str, Any]]:
    companies, by_company, source_info = await load_company_data(db)
    q = (request.query_params.get("q") or "").strip().lower()
    tokens = q.split()
    ats_filter = request.query_params.getlist("ats")
    sort = request.query_params.get("sort", "name")
    result: list[dict[str, Any]] = []
    for company in companies:
        ats, last_crawled_at = source_info.get(company.id, ("unknown", None))
        if ats_filter and ats not in ats_filter:
            continue
        haystack = f"{company.name} {company.domain or ''} {ats}".lower()
        if any(token not in haystack for token in tokens):
            continue
        serialized = serialize_company(
            company, by_company.get(company.id, []), ats, last_crawled_at
        )
        result.append(serialized.model_dump(mode="json"))
    if sort == "roles":
        result.sort(key=lambda item: (-item["open_roles"], item["name"]))
    elif sort == "crawled":
        result.sort(key=lambda item: item["last_crawled_at"] or "", reverse=True)
    else:
        result.sort(key=lambda item: item["name"])
    return result


@router.get("/{company_id}", response_model=dict[str, Any])
async def get_company(
    company_id: str, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    companies, by_company, source_info = await load_company_data(db)
    company = next((item for item in companies if str(item.id) == company_id), None)
    if company is None:
        raise HTTPException(status_code=404, detail="company not found")
    ats, last_crawled_at = source_info.get(company.id, ("unknown", None))
    serialized = serialize_company(
        company, by_company.get(company.id, []), ats, last_crawled_at
    )
    payload = serialized.model_dump(mode="json")
    internships = sorted(
        by_company.get(company.id, []),
        key=lambda item: item.discovered_at,
        reverse=True,
    )
    payload["internships"] = [
        serialize_internship(item).model_dump(mode="json") for item in internships
    ]
    return payload
