import argparse
import asyncio
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import selectinload

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.crawler.pipelines.classification import (
    FALSE_POSITIVE_RE,
    POSITIVE_TITLE_RE,
    SENIOR_RE,
)
from app.crawler.spiders.base import JobCandidate
from app.db.session import async_session_factory
from app.models.internship import Internship
from app.models.source import Source
from app.models.source_candidate import SourceCandidate

_policy = getattr(asyncio, "WindowsSelectorEventLoopPolicy", None)
if _policy is not None:
    asyncio.set_event_loop_policy(_policy())

BAD_MISSING = {"", "n/a", "tbd", "null", "none"}
ALLOWED_STATUS = {"active", "closed", "dead", "redirected"}
ALLOWED_ATS = {"greenhouse", "lever", "ashby", "smartrecruiters", "generic"}
ALLOWED_WORK_MODE = {None, "remote", "hybrid", "on_site"}
PLACEHOLDER_HOSTS = {"localhost", "example.com", "metadata", "metadata.google.internal"}


def valid_https(value: str | None) -> bool:
    if not value:
        return False
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    return (
        parsed.scheme == "https"
        and host not in PLACEHOLDER_HOSTS
        and not host.startswith("127.")
        and not host.startswith("192.168.")
    )


def sample_job(record: Internship) -> JobCandidate:
    return JobCandidate(
        source_id=record.source_records[0].source_id
        if record.source_records
        else record.id,
        company_id=record.company_id,
        company_name=record.company.name if record.company else "",
        ats=record.ats,
        ats_job_id=record.original_job_id,
        source_url=record.source_url,
        application_url=record.apply_url,
        title=record.title,
    )


async def audit(sample_size: int, registry_days: int) -> int:
    async with async_session_factory() as session:
        result = await session.execute(
            select(Internship).options(
                selectinload(Internship.company),
                selectinload(Internship.source_records),
                selectinload(Internship.evidence),
                selectinload(Internship.link_checks),
            )
        )
        records = list(result.scalars().all())
        source_result = await session.execute(select(Source))
        sources = list(source_result.scalars().all())

    failures: dict[str, list[str]] = defaultdict(list)
    now = datetime.now(UTC)

    for record in records:
        key = str(record.id)
        for field in (
            "source_url",
            "apply_url",
            "ats",
            "original_job_id",
            "fetched_at",
            "content_hash",
        ):
            if getattr(record, field) in (None, ""):
                failures["provenance"].append(f"{key}:{field}")
        for field in ("source_url", "apply_url"):
            if not valid_https(getattr(record, field)):
                failures["url_validity"].append(f"{key}:{field}")
        for field in (
            "title",
            "normalized_title",
            "location",
            "city",
            "country",
            "currency",
            "experience",
        ):
            value = getattr(record, field)
            if isinstance(value, str) and value.strip().lower() in BAD_MISSING:
                failures["null_markers"].append(f"{key}:{field}")
        if (
            record.stipend_min is not None
            and record.stipend_max is not None
            and record.stipend_min > record.stipend_max
        ):
            failures["money"].append(key)
        has_amount = record.stipend_min is not None or record.stipend_max is not None
        if has_amount and (not record.currency or not record.stipend_period):
            failures["money"].append(f"{key}:missing_currency_or_period")
        if (
            record.posted_at
            and record.discovered_at
            and record.posted_at > record.discovered_at
        ):
            failures["dates"].append(key)
        if record.last_verified_at and (
            record.discovered_at > record.last_verified_at
            or record.last_verified_at > now
        ):
            failures["dates"].append(f"{key}:verified_order")
        if record.status not in ALLOWED_STATUS:
            failures["enums"].append(f"{key}:status={record.status}")
        if record.ats not in ALLOWED_ATS:
            failures["enums"].append(f"{key}:ats={record.ats}")
        if record.work_mode not in ALLOWED_WORK_MODE:
            failures["enums"].append(f"{key}:work_mode={record.work_mode}")
        if record.classification == "internship":
            structured_positive = "structured_intern_signal" in (
                record.classification_reasons or []
            )
            positive = bool(
                structured_positive or POSITIVE_TITLE_RE.search(record.title or "")
            )
            negative = bool(
                FALSE_POSITIVE_RE.search(record.title or "")
                or SENIOR_RE.search(record.title or "")
            )
            if not positive or negative:
                failures["purity"].append(key)
        inferred = [item for item in record.evidence if item.method == "inferred"]
        if not any(item.field == "classification" for item in inferred):
            failures["evidence"].append(f"{key}:classification")
        for item in inferred:
            if item.confidence is None or not 0 <= float(item.confidence) <= 1:
                failures["evidence"].append(f"{key}:confidence")

        for source_record in record.source_records:
            if not valid_https(source_record.source_url) or not valid_https(
                source_record.application_url
            ):
                failures["url_validity"].append(f"{key}:source_record")
            if not source_record.ats_job_id:
                failures["provenance"].append(f"{key}:source_record_job_id")

    seen_jobs: dict[tuple[str, str], list[str]] = defaultdict(list)
    hashes: dict[str, list[str]] = defaultdict(list)
    for record in records:
        hashes[record.content_hash].append(str(record.id))
        for source_record in record.source_records:
            seen_jobs[(record.ats, source_record.ats_job_id)].append(str(record.id))
    for key, ids in seen_jobs.items():
        if len(set(ids)) > 1:
            failures["dedup"].append(f"{key}:{ids}")
    for digest, ids in hashes.items():
        if len(set(ids)) > 1:
            failures["dedup"].append(f"content_hash:{digest[:8]}:{ids}")

    stale = [
        f"{source.ats_name}/{source.board_token}"
        for source in sources
        if source.enabled
        and (
            not source.last_success_at
            or now - source.last_success_at > timedelta(days=registry_days)
        )
    ]
    if stale:
        failures["registry_stale"] = stale

    # Quality gap metrics (reported; not all are hard failures)
    missing_desc = [
        str(r.id) for r in records if not (r.description_text or "").strip()
    ]
    short_desc = [
        str(r.id)
        for r in records
        if r.description_text and len(r.description_text.strip()) < 120
    ]
    missing_apply = [str(r.id) for r in records if not r.apply_url]
    missing_source_snapshot = [
        str(r.id)
        for r in records
        if not r.source_records
        or any(sr.raw_snapshot_id is None for sr in r.source_records)
    ]
    if missing_apply:
        failures["missing_apply_url"] = missing_apply
    if missing_source_snapshot:
        failures["source_record_missing_snapshot"] = missing_source_snapshot

    ats_counts = Counter(record.ats for record in records)
    country_counts = Counter(record.country or "unknown" for record in records)
    domain_counts = Counter(
        urlparse(record.apply_url).hostname or "unknown" for record in records
    )

    per_ats: dict[str, dict[str, int]] = {}
    for ats, count in ats_counts.items():
        ats_records = [r for r in records if r.ats == ats]
        per_ats[ats] = {
            "count": count,
            "missing_company": sum(1 for r in ats_records if not r.company_id),
            "missing_title": sum(1 for r in ats_records if not r.title),
            "missing_location": sum(1 for r in ats_records if not r.location),
            "missing_country": sum(1 for r in ats_records if not r.country),
            "missing_description": sum(
                1 for r in ats_records if not (r.description_text or "").strip()
            ),
            "short_description": sum(
                1
                for r in ats_records
                if r.description_text and len(r.description_text.strip()) < 120
            ),
            "missing_apply_url": sum(1 for r in ats_records if not r.apply_url),
            "duplicate_original_ids": 0,
        }
    for (ats, original_id), ids in seen_jobs.items():
        if len(set(ids)) > 1:
            per_ats.setdefault(ats, {"count": 0})["duplicate_original_ids"] = (
                per_ats.get(ats, {}).get("duplicate_original_ids", 0) + len(set(ids))
            )
    candidate_result = await session.execute(select(SourceCandidate))
    candidates = list(candidate_result.scalars().all())
    verified = sum(1 for record in records if record.is_verified)
    fresh = sum(
        1
        for record in records
        if record.last_verified_at
        and now - record.last_verified_at <= timedelta(days=7)
    )

    excluded = sum(1 for r in records if r.classification == "excluded")
    uncertain = sum(1 for r in records if r.classification == "uncertain")
    internships = sum(1 for r in records if r.classification == "internship")
    print(
        f"Internships: {internships} | Uncertain: {uncertain} | Excluded: {excluded} | Sources: {len(sources)} | enabled: {sum(1 for s in sources if s.enabled)}"
    )
    print(f"By ATS: {dict(ats_counts)}")
    print(f"By country: {dict(country_counts)}")
    print(f"By apply domain: {dict(domain_counts)}")
    print(
        f"Stipend stated: {sum(1 for r in records if r.stipend_min is not None or r.stipend_max is not None)} "
        f"| Deadline stated: {sum(1 for r in records if r.deadline is not None)} "
        f"| verified: {verified} | unverified: {len(records) - verified}"
    )
    print(f"Freshness (verified in last 7 days): {fresh}/{len(records)}")
    print(
        f"Quality gaps: missing_description={len(missing_desc)} short_description={len(short_desc)} missing_apply_url={len(missing_apply)} source_record_missing_snapshot={len(missing_source_snapshot)}"
    )
    for ats, stats in sorted(per_ats.items()):
        print(f"  ATS {ats}: {stats}")
    if candidates:
        by_status = Counter(c.status for c in candidates)
        print(f"Candidates: {dict(by_status)}")
    for check in (
        "provenance",
        "url_validity",
        "null_markers",
        "money",
        "dates",
        "enums",
        "purity",
        "evidence",
        "dedup",
        "registry_stale",
        "missing_apply_url",
        "source_record_missing_snapshot",
    ):
        offenders = failures.get(check, [])
        print(f"{check}: {'PASS' if not offenders else 'FAIL'} ({len(offenders)})")
        for offender in offenders[:20]:
            print(f"  {offender}")

    if sample_size:
        print(f"\nManual review sample ({sample_size}):")
        for record in records[:sample_size]:
            sr = record.source_records[0] if record.source_records else None
            print(
                f"  {record.id} | {record.company.name if record.company else ''} | {record.title} | {record.apply_url} | source={sr.source_url if sr else ''}"
            )

    return 1 if failures else 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit stored internship data.")
    parser.add_argument(
        "--sample",
        type=int,
        default=30,
        help="number of stored records to print for manual review",
    )
    parser.add_argument(
        "--registry-days",
        type=int,
        default=7,
        help="maximum allowed source age in days",
    )
    args = parser.parse_args()
    raise SystemExit(asyncio.run(audit(args.sample, args.registry_days)))


if __name__ == "__main__":
    main()
