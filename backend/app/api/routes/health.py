from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.db import get_db

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", status_code=200)
async def check_health(db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    try:
        await db.execute(text("SELECT 1"))
        database = "ok"
    except SQLAlchemyError:
        database = "error"
    return {"status": "ok" if database == "ok" else "error", "database": database}
