import math
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.db import get_db
from app.api.serializers import build_facets, serialize_internship
from app.repositories.internship_repo import InternshipRepository
from app.schemas.internship import InternshipSearchParams, PaginatedInternshipsResponse

router = APIRouter(prefix="/internships", tags=["Internships"])

MULTI_KEYS = {"location", "ats", "status", "skills", "duration"}
PARAM_KEYS = {
    "q",
    "location",
    "remote",
    "ats",
    "status",
    "stipendMin",
    "stipendMax",
    "duration",
    "postedWithin",
    "skills",
    "hasDeadline",
    "stipendStated",
    "sort",
    "page",
    "pageSize",
}


def params_from_request(request: Request) -> InternshipSearchParams:
    raw: dict[str, Any] = {}
    for key in PARAM_KEYS:
        if key in MULTI_KEYS:
            values = request.query_params.getlist(key)
            if values:
                raw[key] = values
        else:
            value = request.query_params.get(key)
            if value not in (None, ""):
                raw[key] = value
    return InternshipSearchParams(**raw)


@router.get(
    "", response_model=PaginatedInternshipsResponse, status_code=status.HTTP_200_OK
)
async def list_internships(
    request: Request, db: AsyncSession = Depends(get_db)
) -> PaginatedInternshipsResponse:
    params = params_from_request(request)
    items, total, facets = await InternshipRepository(db).search(params)
    return PaginatedInternshipsResponse(
        items=[serialize_internship(item) for item in items],
        total=total,
        page=params.page,
        pageSize=params.pageSize,
        totalPages=max(1, math.ceil(total / params.pageSize)),
        facets=build_facets(facets),
    )


@router.get("/{internship_id}", response_model=dict, status_code=status.HTTP_200_OK)
async def get_internship(
    internship_id: str, db: AsyncSession = Depends(get_db)
) -> dict[str, Any]:
    try:
        parsed = uuid.UUID(internship_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="internship not found") from exc
    record = await InternshipRepository(db).get_by_id(parsed)
    if record is None or record.classification != "internship":
        raise HTTPException(status_code=404, detail="internship not found")
    return serialize_internship(record).model_dump(mode="json")
