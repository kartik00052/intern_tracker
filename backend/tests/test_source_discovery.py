from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.models.source import Source
from app.models.source_candidate import SourceCandidate
from app.services.source_discovery import (
    CandidateInput,
    upsert_candidate,
    verify_candidate,
)
from app.utils.safe_http import SafeResponse


class FakeClient:
    def __init__(self, response=None, exc: Exception | None = None):
        self._response = response
        self._exc = exc

    async def get(self, url: str, params=None):
        if self._exc:
            raise self._exc
        return self._response


@pytest.mark.asyncio
async def test_candidate_verified_separately_from_source(db_session) -> None:
    candidate = await upsert_candidate(
        db_session,
        CandidateInput(
            company_name="Example",
            ats="greenhouse",
            board_token="example",
            careers_url="https://example.com/careers",
            discovery_origin="test",
        ),
    )
    await db_session.commit()

    payload = {"jobs": [{"id": 1, "title": "Intern"}]}
    resp = SafeResponse(
        200,
        "https://boards-api.greenhouse.io/v1/boards/example/jobs?content=true",
        b"{}",
        {"content-type": "application/json"},
    )
    # monkeypatch json
    resp.json = lambda: payload  # type: ignore[method-assign]
    result = await verify_candidate(
        db_session, FakeClient(resp), candidate, now=datetime(2026, 1, 1, tzinfo=UTC)
    )
    await db_session.commit()

    assert result.status == "verified"
    src = (await db_session.execute(select(Source))).scalar_one()
    cand = (await db_session.execute(select(SourceCandidate))).scalar_one()
    assert src.enabled is True
    assert cand.status == "verified"
    assert cand.verified_at is not None


@pytest.mark.asyncio
async def test_rejected_candidate_cooldown(db_session) -> None:
    candidate = SourceCandidate(
        company_name="Bad",
        ats_name="greenhouse",
        board_token="bad",
        status="rejected",
        rejected_at=datetime(2026, 1, 1, tzinfo=UTC),
        last_checked_at=datetime(2026, 1, 1, tzinfo=UTC),
        rejection_count=1,
        rejection_reason="not_found:ValueError:HTTP 404",
        next_retry_at=datetime(2026, 2, 1, tzinfo=UTC),
    )
    db_session.add(candidate)
    await db_session.commit()

    result = await verify_candidate(
        db_session, FakeClient(), candidate, now=datetime(2026, 1, 15, tzinfo=UTC)
    )
    assert result.status == "skipped"
    assert result.reason == "cooldown_active"
