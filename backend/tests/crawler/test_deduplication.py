from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import func, select

from app.crawler.pipelines.normalization import NormalizedInternship
from app.models.source_record import SourceRecord
from app.repositories.internship_repo import InternshipRepository


@pytest.mark.asyncio
async def test_upsert_is_idempotent_by_source_and_ats_id(
    seeded_db: SimpleNamespace,
) -> None:
    existing = seeded_db.internships[0]
    repository = InternshipRepository(seeded_db.session)

    normalized = _normalized_copy(seeded_db, existing, existing.content_hash)
    record, action = await repository.upsert(
        seeded_db.source.id, normalized, seeded_db.snapshot.id
    )
    await seeded_db.session.commit()

    assert action == "unchanged"
    assert record.id == existing.id
    assert await _source_record_count(seeded_db) == 2


@pytest.mark.asyncio
async def test_upsert_updates_changed_content_in_place(
    seeded_db: SimpleNamespace,
) -> None:
    existing = seeded_db.internships[0]
    repository = InternshipRepository(seeded_db.session)

    normalized = _normalized_copy(
        seeded_db,
        existing,
        "9" * 64,
        title="Software Engineering Intern - Summer 2026",
    )
    record, action = await repository.upsert(
        seeded_db.source.id, normalized, seeded_db.snapshot.id
    )
    await seeded_db.session.commit()

    assert action == "updated"
    assert record.id == existing.id
    assert record.title == "Software Engineering Intern - Summer 2026"
    assert record.content_hash == "9" * 64
    assert await _source_record_count(seeded_db) == 2


@pytest.mark.asyncio
async def test_upsert_creates_new_record_for_new_ats_id(
    seeded_db: SimpleNamespace,
) -> None:
    existing = seeded_db.internships[0]
    repository = InternshipRepository(seeded_db.session)

    normalized = _normalized_copy(
        seeded_db, existing, "3" * 64, original_job_id="7909563004"
    )
    record, action = await repository.upsert(
        seeded_db.source.id, normalized, seeded_db.snapshot.id
    )
    await seeded_db.session.commit()

    assert action == "new"
    assert record.id != existing.id
    assert await _source_record_count(seeded_db) == 3


def _normalized_copy(
    seeded_db: SimpleNamespace,
    existing: Any,
    content_hash: str,
    **overrides: Any,
) -> NormalizedInternship:
    values = {
        "company_id": existing.company_id,
        "original_job_id": existing.original_job_id,
        "title": existing.title,
        "classification": existing.classification,
        "classification_reasons": existing.classification_reasons,
        "content_hash": content_hash,
        "fetched_at": datetime.now(UTC),
        "location": existing.location,
        "city": existing.city,
        "country": existing.country,
        "is_remote": existing.is_remote,
    }
    values.update(overrides)
    return seeded_db.normalized_factory(**values)


async def _source_record_count(seeded_db: SimpleNamespace) -> int:
    result = await seeded_db.session.scalar(
        select(func.count()).select_from(SourceRecord)
    )
    return int(result or 0)
