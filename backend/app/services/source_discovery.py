from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crawler.spiders.base import ATS_GREENHOUSE, ATS_LEVER
from app.models.source import Source
from app.models.source_candidate import SourceCandidate
from app.services.source_verification_helpers import (
    endpoint_for,
    get_or_create_company,
    jobs_in_payload,
)
from app.utils.safe_http import SafeHTTPClient, SafeHTTPError

REJECTION_COOLDOWN_DAYS = {
    "not_found": 30,
    "oversize": 14,
    "unsupported": 90,
    "invalid_shape": 14,
    "transient": 2,
    "unknown": 7,
}


@dataclass(frozen=True)
class CandidateInput:
    company_name: str
    ats: str
    board_token: str
    careers_url: str | None = None
    region: str | None = None
    notes: str | None = None
    discovery_origin: str | None = "csv"


@dataclass
class VerificationResult:
    status: str  # verified|rejected|skipped
    reason: str | None = None
    jobs_seen: int | None = None
    http_status: int | None = None


def classify_rejection(exc: Exception) -> str:
    msg = str(exc).lower()
    name = type(exc).__name__.lower()
    if "404" in msg or "not found" in msg:
        return "not_found"
    if "exceeded" in msg and "bytes" in msg:
        return "oversize"
    if "unsupported" in msg:
        return "unsupported"
    if (
        "unexpected" in msg
        or "expected" in msg
        or isinstance(exc, (ValueError, TypeError))
    ):
        return "invalid_shape"
    if "timeout" in msg or "transient" in msg or "429" in msg or "5" in msg[:1]:
        return "transient"
    if "safehttperror" in name or "http" in name:
        return "transient"
    return "unknown"


def cooldown_for(reason_category: str, rejection_count: int) -> timedelta:
    days = REJECTION_COOLDOWN_DAYS.get(
        reason_category, REJECTION_COOLDOWN_DAYS["unknown"]
    )
    # exponential backoff, capped
    days = min(days * (2 ** max(0, rejection_count - 1)), 90)
    return timedelta(days=days)


def load_candidate_csv(path: Path, origin: str | None = None) -> list[CandidateInput]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = csv.DictReader(handle)
        out: list[CandidateInput] = []
        for row in rows:
            token = (row.get("board_token") or "").strip()
            if not token:
                continue
            out.append(
                CandidateInput(
                    company_name=(row.get("company_name") or "").strip(),
                    ats=(row.get("ats") or "").strip().lower(),
                    board_token=token,
                    careers_url=(row.get("careers_url") or "").strip() or None,
                    region=(row.get("region") or "").strip() or None,
                    notes=(row.get("notes") or "").strip() or None,
                    discovery_origin=origin or str(path),
                )
            )
        return out


async def upsert_candidate(
    session: AsyncSession, item: CandidateInput
) -> SourceCandidate:
    stmt = select(SourceCandidate).where(
        SourceCandidate.ats_name == item.ats,
        SourceCandidate.board_token == item.board_token,
    )
    existing = (await session.execute(stmt)).scalar_one_or_none()
    if existing is None:
        existing = SourceCandidate(
            company_name=item.company_name,
            ats_name=item.ats,
            board_token=item.board_token,
            careers_url=item.careers_url,
            region=item.region,
            discovery_origin=item.discovery_origin,
            notes=item.notes,
            status="candidate",
        )
        session.add(existing)
        await session.flush()
        return existing
    # Preserve verification/rejection state; refresh metadata.
    existing.company_name = item.company_name or existing.company_name
    existing.careers_url = item.careers_url or existing.careers_url
    existing.region = item.region or existing.region
    existing.discovery_origin = item.discovery_origin or existing.discovery_origin
    if item.notes:
        existing.notes = item.notes
    return existing


async def verify_candidate(
    session: AsyncSession,
    client: SafeHTTPClient,
    candidate: SourceCandidate,
    *,
    now: datetime | None = None,
) -> VerificationResult:
    now = now or datetime.now(UTC)
    if candidate.status == "verified":
        return VerificationResult(status="skipped", reason="already_verified")
    if (
        candidate.status == "rejected"
        and candidate.next_retry_at
        and candidate.next_retry_at > now
    ):
        return VerificationResult(status="skipped", reason="cooldown_active")

    # Do not re-verify if an enabled verified Source already exists.
    existing_source = (
        await session.execute(
            select(Source).where(
                Source.ats_name == candidate.ats_name,
                Source.board_token == candidate.board_token,
                Source.enabled.is_(True),
            )
        )
    ).scalar_one_or_none()
    if existing_source is not None:
        candidate.status = "verified"
        candidate.verified_at = candidate.verified_at or now
        candidate.last_checked_at = now
        candidate.rejection_reason = None
        candidate.next_retry_at = None
        return VerificationResult(status="skipped", reason="source_already_verified")

    if candidate.ats_name not in {ATS_GREENHOUSE, ATS_LEVER}:
        candidate.status = "rejected"
        candidate.last_checked_at = now
        candidate.rejected_at = now
        candidate.rejection_count += 1
        candidate.rejection_reason = f"unsupported ATS: {candidate.ats_name}"
        candidate.next_retry_at = now + cooldown_for(
            "unsupported", candidate.rejection_count
        )
        return VerificationResult(status="rejected", reason=candidate.rejection_reason)

    url = endpoint_for(candidate.ats_name, candidate.board_token)
    try:
        response = await client.get(url)
        if response.status_code != 200:
            raise ValueError(f"HTTP {response.status_code}")
        jobs_seen = jobs_in_payload(candidate.ats_name, response.json())
    except (SafeHTTPError, ValueError, TypeError) as exc:
        category = classify_rejection(exc)
        candidate.status = "rejected"
        candidate.last_checked_at = now
        candidate.rejected_at = now
        candidate.rejection_count += 1
        candidate.rejection_reason = f"{category}:{type(exc).__name__}:{exc}"
        candidate.http_status = getattr(exc, "status_code", None)
        candidate.next_retry_at = now + cooldown_for(
            category, candidate.rejection_count
        )
        return VerificationResult(
            status="rejected",
            reason=candidate.rejection_reason,
            http_status=candidate.http_status,
        )

    company = await get_or_create_company(
        session, candidate.company_name, candidate.careers_url
    )
    source = (
        await session.execute(
            select(Source).where(
                Source.ats_name == candidate.ats_name,
                Source.board_token == candidate.board_token,
            )
        )
    ).scalar_one_or_none()
    if source is None:
        source = Source(
            company_id=company.id,
            ats_name=candidate.ats_name,
            board_token=candidate.board_token,
            base_url=url,
        )
        session.add(source)
    source.company_id = company.id
    source.base_url = url
    source.enabled = True
    source.status = "verified"
    source.last_success_at = now
    source.last_http_status = response.status_code
    source.jobs_seen = jobs_seen
    source.verified_on = now
    source.failure_count = 0
    source.notes = candidate.notes

    candidate.status = "verified"
    candidate.last_checked_at = now
    candidate.verified_at = now
    candidate.rejection_reason = None
    candidate.next_retry_at = None
    candidate.jobs_seen = jobs_seen
    candidate.http_status = response.status_code
    return VerificationResult(
        status="verified", jobs_seen=jobs_seen, http_status=response.status_code
    )
