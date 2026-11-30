import asyncio
import csv
import re
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.crawler.spiders.base import ATS_GREENHOUSE, ATS_LEVER
from app.db.session import async_session_factory
from app.models.company import Company
from app.models.source import Source
from app.utils.safe_http import SafeHTTPClient, SafeHTTPError

_policy = getattr(asyncio, "WindowsSelectorEventLoopPolicy", None)
if _policy is not None:
    asyncio.set_event_loop_policy(_policy())


@dataclass(frozen=True)
class Candidate:
    company_name: str
    ats: str
    board_token: str
    careers_url: str
    region: str
    notes: str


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


def load_candidates(path: Path) -> list[Candidate]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        rows = csv.DictReader(handle)
        return [
            Candidate(
                company_name=row["company_name"].strip(),
                ats=row["ats"].strip().lower(),
                board_token=row["board_token"].strip(),
                careers_url=row["careers_url"].strip(),
                region=row.get("region", "").strip(),
                notes=row.get("notes", "").strip(),
            )
            for row in rows
            if row.get("board_token", "").strip()
        ]


async def get_or_create_company(
    session: Any,
    name: str,
    careers_url: str,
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
    return company


async def upsert_verified_source(
    session: Any,
    candidate: Candidate,
    jobs_seen: int,
    http_status: int,
    checked_at: datetime,
) -> None:
    company = await get_or_create_company(
        session, candidate.company_name, candidate.careers_url
    )
    result = await session.execute(
        select(Source).where(
            Source.ats_name == candidate.ats,
            Source.board_token == candidate.board_token,
        )
    )
    source = result.scalar_one_or_none()
    if source is None:
        source = Source(
            company_id=company.id,
            ats_name=candidate.ats,
            board_token=candidate.board_token,
            base_url=endpoint_for(candidate.ats, candidate.board_token),
        )
        session.add(source)
    else:
        source.company_id = company.id
        source.base_url = endpoint_for(candidate.ats, candidate.board_token)
    source.enabled = True
    source.status = "verified"
    source.last_success_at = checked_at
    source.last_http_status = http_status
    source.jobs_seen = jobs_seen
    source.verified_on = checked_at
    source.failure_count = 0
    source.notes = candidate.notes or None


async def verify(candidates_path: Path, rejected_path: Path) -> int:
    candidates = load_candidates(candidates_path)
    rejected: list[dict[str, str]] = []
    verified: list[tuple[str, str, int]] = []
    checked_at = datetime.now(UTC)

    async with SafeHTTPClient() as client, async_session_factory() as session:
        for candidate in candidates:
            url = endpoint_for(candidate.ats, candidate.board_token)
            try:
                response = await client.get(url)
                if response.status_code != 200:
                    raise ValueError(f"HTTP {response.status_code}")
                jobs_seen = jobs_in_payload(candidate.ats, response.json())
            except (SafeHTTPError, ValueError, TypeError, httpx.HTTPError) as exc:
                status = getattr(exc, "status_code", "")
                rejected.append(
                    {
                        "company_name": candidate.company_name,
                        "ats": candidate.ats,
                        "board_token": candidate.board_token,
                        "http_status": str(status),
                        "reason": f"{type(exc).__name__}: {exc}",
                        "checked_at": checked_at.isoformat(),
                    }
                )
                print(
                    f"REJECT {candidate.ats:10s} {candidate.board_token:20s} {type(exc).__name__}: {exc}"
                )
                continue

            await upsert_verified_source(
                session, candidate, jobs_seen, response.status_code, checked_at
            )
            verified.append((candidate.ats, candidate.board_token, jobs_seen))
            print(
                f"VERIFY {candidate.ats:10s} {candidate.board_token:20s} HTTP 200 jobs={jobs_seen}"
            )
        await session.commit()

    rejected_path.parent.mkdir(parents=True, exist_ok=True)
    with rejected_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "company_name",
                "ats",
                "board_token",
                "http_status",
                "reason",
                "checked_at",
            ],
        )
        writer.writeheader()
        writer.writerows(rejected)

    counts: dict[str, int] = {}
    for ats, _, _ in verified:
        counts[ats] = counts.get(ats, 0) + 1
    print(f"VERIFIED SOURCES: {counts}")
    print(f"REJECTED CANDIDATES: {len(rejected)} -> {rejected_path}")
    if any(count < 3 for count in counts.values()):
        print("GATE 1 FAIL: each ATS needs at least 3 verified sources")
        return 1
    print("GATE 1 SOURCE CHECK: PASS")
    return 0


def main() -> None:
    backend_root = Path(__file__).resolve().parents[1]
    candidates_path = backend_root / "data" / "candidate_sources.csv"
    rejected_path = backend_root / "data" / "rejected_sources.csv"
    raise SystemExit(asyncio.run(verify(candidates_path, rejected_path)))


if __name__ == "__main__":
    main()
