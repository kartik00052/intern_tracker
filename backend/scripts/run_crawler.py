import argparse
import asyncio
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.crawler.pipelines.classification import classify
from app.crawler.pipelines.normalization import normalize
from app.crawler.spiders.base import (
    ATS_GREENHOUSE,
    ATS_LEVER,
    BaseSourceAdapter,
    CompanyTarget,
)
from app.crawler.spiders.greenhouse import GreenhouseAdapter
from app.crawler.spiders.lever import LeverAdapter
from app.db.session import async_session_factory
from app.models.crawl_run import CrawlRun
from app.models.raw_snapshot import RawSnapshot
from app.models.source import Source
from app.repositories.internship_repo import InternshipRepository
from app.utils.safe_http import SafeHTTPError

_policy = getattr(asyncio, "WindowsSelectorEventLoopPolicy", None)
if _policy is not None:
    asyncio.set_event_loop_policy(_policy())

ADAPTERS: dict[str, type[BaseSourceAdapter]] = {
    ATS_GREENHOUSE: GreenhouseAdapter,
    ATS_LEVER: LeverAdapter,
}


def target_for(source: Source) -> CompanyTarget:
    return CompanyTarget(
        source_id=source.id,
        company_id=source.company_id,
        company_name=source.company.name,
        ats=source.ats_name,
        board_token=source.board_token,
        base_url=source.base_url,
        careers_url=source.company.careers_url,
    )


async def crawl_source(session: AsyncSession, source: Source) -> dict[str, int]:
    adapter_cls = ADAPTERS.get(source.ats_name)
    if adapter_cls is None:
        raise ValueError(f"no adapter for ATS {source.ats_name}")
    adapter = adapter_cls()
    started_at = datetime.now(UTC)
    run = CrawlRun(
        source_id=source.id,
        adapter=source.ats_name,
        target=f"{source.company.name}/{source.board_token}",
        started_at=started_at,
        status="partial",
    )
    session.add(run)
    await session.flush()

    counts = Counter(
        discovered=0, new=0, updated=0, unchanged=0, excluded=0, uncertain=0, errors=0
    )
    class_counts = Counter(internship=0, uncertain=0, excluded=0)
    reasons: Counter[str] = Counter()
    repo = InternshipRepository(session)

    try:
        fetch, candidates = await adapter.collect(target_for(source))
        counts["discovered"] = len(candidates)
        snapshot = RawSnapshot(
            source_id=source.id,
            url=fetch.url,
            fetched_at=fetch.fetched_at,
            http_status=fetch.http_status,
            content_hash=fetch.content_hash,
            payload=fetch.payload,
            payload_text=fetch.payload_text,
            size_bytes=fetch.size_bytes,
        )
        session.add(snapshot)
        await session.flush()

        for candidate in candidates:
            try:
                if not candidate.ats_job_id or not candidate.title:
                    counts["errors"] += 1
                    reasons["missing_required_field"] += 1
                    continue
                classification, classification_reasons = classify(candidate)
                class_counts[classification] += 1
                reasons.update(classification_reasons)
                if classification != "internship":
                    counts[classification] += 1
                    continue
                normalized = normalize(
                    candidate, classification, classification_reasons
                )
                _, action = await repo.upsert(source.id, normalized, snapshot.id)
                counts[action] += 1
            except Exception as exc:  # noqa: BLE001 - bad record must not abort source
                counts["errors"] += 1
                reasons[f"parse_error:{type(exc).__name__}"] += 1
                continue

        source.status = "verified"
        source.last_success_at = datetime.now(UTC)
        source.last_http_status = fetch.http_status
        source.jobs_seen = len(candidates)
        source.internships_found = (
            counts["new"] + counts["updated"] + counts["unchanged"]
        )
        source.verified_on = source.last_success_at
        source.failure_count = 0
        source.notes = None
        run.status = "success" if counts["errors"] == 0 else "partial"
    except (SafeHTTPError, SQLAlchemyError, ValueError, TypeError, RuntimeError) as exc:
        await session.rollback()
        async with async_session_factory() as fail_session:
            fresh_source = await fail_session.get(Source, source.id)
            fail_run = CrawlRun(
                source_id=source.id,
                adapter=source.ats_name,
                target=f"{source.company.name}/{source.board_token}",
                started_at=started_at,
                finished_at=datetime.now(UTC),
                duration_s=int((datetime.now(UTC) - started_at).total_seconds()),
                status="failed",
                discovered=counts["discovered"],
                new=0,
                updated=0,
                unchanged=0,
                errors=counts["errors"] + 1,
                error_summary=f"{type(exc).__name__}: {exc}",
                classification_counts=dict(class_counts),
                exclusion_reasons=dict(reasons),
            )
            fail_session.add(fail_run)
            if fresh_source is not None:
                fresh_source.status = "failed"
                fresh_source.failure_count = (fresh_source.failure_count or 0) + 1
                fresh_source.notes = fail_run.error_summary
            await fail_session.commit()
        print(
            f"{source.ats_name:10s} {source.board_token:20s} FAILED {type(exc).__name__}: {exc}"
        )
        return dict(counts | {"errors": counts["errors"] + 1})
    finally:
        await adapter.close()

    run.discovered = counts["discovered"]
    run.new = counts["new"]
    run.updated = counts["updated"]
    run.unchanged = counts["unchanged"]
    run.errors = counts["errors"]
    run.classification_counts = dict(class_counts)
    run.exclusion_reasons = dict(reasons)
    run.finished_at = datetime.now(UTC)
    run.duration_s = int((run.finished_at - started_at).total_seconds())
    await session.commit()

    print(
        f"{source.ats_name:10s} {source.board_token:20s} "
        f"discovered={counts['discovered']:3d} new={counts['new']:2d} "
        f"updated={counts['updated']:2d} unchanged={counts['unchanged']:2d} "
        f"excluded={counts['excluded']:2d} uncertain={counts['uncertain']:2d} "
        f"errors={counts['errors']} status={run.status}"
    )
    if reasons:
        print(f"  reasons: {dict(reasons)}")
    return dict(counts)


async def run_crawler(
    ats: str | None, board_token: str | None, all_enabled: bool, limit: int | None
) -> int:
    stmt = (
        select(Source)
        .options(selectinload(Source.company))
        .where(Source.enabled.is_(True))
    )
    if ats:
        stmt = stmt.where(Source.ats_name == ats)
    if board_token:
        stmt = stmt.where(Source.board_token == board_token)
    stmt = stmt.order_by(Source.ats_name, Source.board_token)
    if limit is not None:
        stmt = stmt.limit(limit)

    async with async_session_factory() as session:
        result = await session.execute(stmt)
        sources = list(result.scalars().all())
    if not sources:
        print(
            "No enabled verified sources matched; run scripts/verify_sources.py first."
        )
        return 1
    print(f"Crawling {len(sources)} verified source(s).")

    totals: Counter[str] = Counter()
    async with async_session_factory() as session:
        fresh = await session.execute(
            select(Source)
            .options(selectinload(Source.company))
            .where(Source.id.in_([source.id for source in sources]))
        )
        sources_fresh = list(fresh.scalars().all())
    for src in sources_fresh:
        async with async_session_factory() as source_session:
            source = (
                await source_session.execute(
                    select(Source)
                    .options(selectinload(Source.company))
                    .where(Source.id == src.id)
                )
            ).scalar_one()
            counts = await crawl_source(source_session, source)
            totals.update(counts)

    print(
        f"TOTAL discovered={totals['discovered']} new={totals['new']} updated={totals['updated']} "
        f"unchanged={totals['unchanged']} excluded={totals['excluded']} "
        f"uncertain={totals['uncertain']} errors={totals['errors']}"
    )
    return 0 if totals["errors"] == 0 else 1


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Crawl verified Greenhouse/Lever sources."
    )
    parser.add_argument(
        "--all-enabled", action="store_true", help="crawl every enabled verified source"
    )
    parser.add_argument(
        "--ats", choices=[ATS_GREENHOUSE, ATS_LEVER], help="limit to one ATS"
    )
    parser.add_argument("--board-token", help="limit to one board token")
    parser.add_argument("--limit", type=int, help="limit the number of sources")
    args = parser.parse_args()
    if not (args.all_enabled or args.ats or args.board_token):
        parser.error("use --all-enabled, --ats, or --board-token")
    raise SystemExit(
        asyncio.run(
            run_crawler(args.ats, args.board_token, args.all_enabled, args.limit)
        )
    )


if __name__ == "__main__":
    main()
