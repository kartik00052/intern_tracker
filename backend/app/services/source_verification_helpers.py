from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crawler.spiders.base import ATS_GREENHOUSE, ATS_LEVER
from app.models.company import Company


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "unknown"


def endpoint_for(ats: str, token: str) -> str:
    if ats == ATS_GREENHOUSE:
        return f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
    if ats == ATS_LEVER:
        return f"https://api.lever.co/v0/postings/{token}?mode=json"
    raise ValueError(f"unsupported ATS: {ats}")


def jobs_in_payload(ats: str, payload: Any) -> int:
    if ats == ATS_GREENHOUSE:
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise ValueError("expected Greenhouse JSON object with jobs list")
        jobs = payload["jobs"]
        if jobs and not all(
            isinstance(job, dict) and job.get("id") is not None for job in jobs
        ):
            raise ValueError("expected Greenhouse jobs with id fields")
        return len(jobs)
    if ats == ATS_LEVER:
        if not isinstance(payload, list):
            raise ValueError("expected Lever JSON array")
        if payload and not all(
            isinstance(job, dict) and job.get("id") and job.get("text")
            for job in payload
        ):
            raise ValueError("expected Lever postings with id and text fields")
        return len(payload)
    raise ValueError(f"unsupported ATS: {ats}")


async def get_or_create_company(
    session: AsyncSession, name: str, careers_url: str | None
) -> Company:
    normalized = slugify(name)
    result = await session.execute(
        select(Company).where(Company.normalized_name == normalized)
    )
    company = result.scalar_one_or_none()
    if company is None:
        company = Company(
            name=name, normalized_name=normalized, careers_url=careers_url
        )
        session.add(company)
        await session.flush()
    elif careers_url and not company.careers_url:
        company.careers_url = careers_url
    return company
