import argparse
import asyncio
import csv
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import async_session_factory
from app.models.source import Source
from app.models.source_candidate import SourceCandidate
from app.services.source_discovery import (
    load_candidate_csv,
    upsert_candidate,
    verify_candidate,
)
from app.utils.safe_http import SafeHTTPClient

_policy = getattr(asyncio, "WindowsSelectorEventLoopPolicy", None)
if _policy is not None:
    asyncio.set_event_loop_policy(_policy())


async def verify(candidates_path: Path, rejected_path: Path) -> int:
    items = load_candidate_csv(candidates_path, origin=str(candidates_path))
    checked_at = datetime.now(UTC)
    counts: Counter[str] = Counter()
    rejected_rows: list[dict[str, str]] = []

    async with async_session_factory() as session, SafeHTTPClient() as client:
        for item in items:
            await upsert_candidate(session, item)
        await session.commit()

        candidates = list(
            (
                await session.execute(
                    select(SourceCandidate).order_by(
                        SourceCandidate.ats_name, SourceCandidate.board_token
                    )
                )
            )
            .scalars()
            .all()
        )
        for candidate in candidates:
            result = await verify_candidate(session, client, candidate, now=checked_at)
            counts[result.status] += 1
            detail = result.reason or (
                f"HTTP {result.http_status} jobs={result.jobs_seen}"
                if result.jobs_seen is not None
                else ""
            )
            print(
                f"{result.status.upper():8s} {candidate.ats_name:10s} {candidate.board_token:24s} {detail}"
            )
            if result.status == "rejected":
                rejected_rows.append(
                    {
                        "company_name": candidate.company_name,
                        "ats": candidate.ats_name,
                        "board_token": candidate.board_token,
                        "http_status": str(candidate.http_status or ""),
                        "reason": candidate.rejection_reason or "",
                        "checked_at": (
                            candidate.last_checked_at or checked_at
                        ).isoformat(),
                        "next_retry_at": candidate.next_retry_at.isoformat()
                        if candidate.next_retry_at
                        else "",
                    }
                )
        await session.commit()

        verified_sources = list(
            (await session.execute(select(Source).where(Source.enabled.is_(True))))
            .scalars()
            .all()
        )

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
                "next_retry_at",
            ],
        )
        writer.writeheader()
        writer.writerows(rejected_rows)

    by_ats: Counter[str] = Counter(s.ats_name for s in verified_sources)
    print(f"VERIFIED SOURCES: {dict(by_ats)}")
    print(f"REJECTED CANDIDATES: {len(rejected_rows)} -> {rejected_path}")
    print(
        f"SUMMARY accepted={counts.get('verified', 0)} rejected={counts.get('rejected', 0)} skipped={counts.get('skipped', 0)}"
    )
    if any(count < 3 for count in by_ats.values()):
        print("GATE 1 FAIL: each ATS needs at least 3 verified sources")
        return 1
    print("GATE 1 SOURCE CHECK: PASS")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify candidate ATS sources.")
    parser.add_argument(
        "--candidates",
        default=str(
            Path(__file__).resolve().parents[1] / "data" / "candidate_sources.csv"
        ),
    )
    parser.add_argument(
        "--rejected",
        default=str(
            Path(__file__).resolve().parents[1] / "data" / "rejected_sources.csv"
        ),
    )
    args = parser.parse_args()
    raise SystemExit(asyncio.run(verify(Path(args.candidates), Path(args.rejected))))


if __name__ == "__main__":
    main()
