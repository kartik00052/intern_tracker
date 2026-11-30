import argparse
import asyncio
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import async_session_factory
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


async def run(path: Path, limit: int | None, dry_run: bool) -> int:
    items = load_candidate_csv(path, origin=str(path))
    if limit is not None:
        items = items[:limit]
    now = datetime.now(UTC)
    counts: Counter[str] = Counter()

    async with async_session_factory() as session, SafeHTTPClient() as client:
        for item in items:
            candidate = await upsert_candidate(session, item)
        await session.commit()

        stmt = select(SourceCandidate).order_by(
            SourceCandidate.ats_name, SourceCandidate.board_token
        )
        candidates = list((await session.execute(stmt)).scalars().all())
        for candidate in candidates:
            if limit is not None and sum(counts.values()) >= limit:
                break
            result = await verify_candidate(session, client, candidate, now=now)
            counts[result.status] += 1
            label = result.status.upper()
            detail = result.reason or (
                f"jobs={result.jobs_seen}" if result.jobs_seen is not None else ""
            )
            print(
                f"{label:8s} {candidate.ats_name:10s} {candidate.board_token:24s} {detail}"
            )
            if not dry_run:
                await session.commit()
        if dry_run:
            await session.rollback()

    print(
        f"SUMMARY accepted={counts.get('verified', 0)} rejected={counts.get('rejected', 0)} skipped={counts.get('skipped', 0)}"
    )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Discover/verify candidate ATS sources."
    )
    parser.add_argument("--candidates", required=True, help="CSV of candidate sources")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(Path(args.candidates), args.limit, args.dry_run)))


if __name__ == "__main__":
    main()
