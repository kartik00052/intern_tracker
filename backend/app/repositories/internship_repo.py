import math
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.crawler.pipelines.normalization import NormalizedInternship
from app.models.extraction_evidence import ExtractionEvidence
from app.models.internship import Internship
from app.models.source_record import SourceRecord
from app.schemas.internship import InternshipSearchParams

STATUS_TO_INTERNAL = {
    "live": "active",
    "redirected": "redirected",
    "closed": "closed",
    "dead": "dead",
}
POSTED_WITHIN_HOURS = {"24": 24, "24h": 24, "7": 168, "7d": 168, "30": 720, "30d": 720}


def listify(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if value is None or value == "":
        return []
    return [value]


class InternshipRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, internship_id: uuid.UUID) -> Internship | None:
        stmt = (
            select(Internship)
            .options(
                selectinload(Internship.company),
                selectinload(Internship.source_records).selectinload(
                    SourceRecord.source
                ),
                selectinload(Internship.link_checks),
            )
            .where(Internship.id == internship_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def upsert(
        self,
        source_id: uuid.UUID,
        normalized: NormalizedInternship,
        raw_snapshot_id: uuid.UUID,
    ) -> tuple[Internship, str]:
        stmt = (
            select(SourceRecord)
            .options(selectinload(SourceRecord.internship))
            .where(
                SourceRecord.source_id == source_id,
                SourceRecord.ats_job_id == normalized.original_job_id,
            )
        )
        result = await self.session.execute(stmt)
        source_record = result.scalar_one_or_none()
        now = normalized.fetched_at or datetime.now()
        changed = False

        if source_record is not None:
            internship = source_record.internship
            changed = internship.content_hash != normalized.content_hash
            fields = {
                "title": normalized.title,
                "normalized_title": normalized.normalized_title,
                "location": normalized.location,
                "city": normalized.city,
                "country": normalized.country,
                "is_remote": normalized.is_remote,
                "work_mode": normalized.work_mode,
                "description_text": normalized.description_text,
                "skills": normalized.skills,
                "experience": normalized.experience,
                "classification": normalized.classification,
                "classification_reasons": normalized.classification_reasons,
                "source_url": normalized.source_url,
                "apply_url": normalized.apply_url,
                "content_hash": normalized.content_hash,
                "search_text": normalized.search_text,
                "fetched_at": normalized.fetched_at,
                "status": "active",
                "needs_reverification": True,
                "updated_at": now,
            }
            for key, value in fields.items():
                setattr(internship, key, value)
            source_record.source_url = normalized.source_url
            source_record.application_url = normalized.apply_url
            source_record.last_seen_at = now
            source_record.field_provenance = normalized.field_provenance
            source_record.raw_snapshot_id = raw_snapshot_id
            action = "updated" if changed else "unchanged"
        else:
            internship = Internship(
                company_id=normalized.company_id,
                title=normalized.title,
                normalized_title=normalized.normalized_title,
                location=normalized.location,
                city=normalized.city,
                country=normalized.country,
                is_remote=normalized.is_remote,
                employment_type=normalized.employment_type,
                work_mode=normalized.work_mode,
                domain=None,
                description_text=normalized.description_text,
                skills=normalized.skills,
                experience=normalized.experience,
                classification=normalized.classification,
                classification_reasons=normalized.classification_reasons,
                stipend_min=None,
                stipend_max=None,
                currency=None,
                stipend_period=None,
                duration_months=None,
                duration_text=None,
                deadline=None,
                posted_at=None,
                ats=normalized.ats,
                source_url=normalized.source_url,
                apply_url=normalized.apply_url,
                original_job_id=normalized.original_job_id,
                fetched_at=normalized.fetched_at,
                content_hash=normalized.content_hash,
                search_text=normalized.search_text,
                discovered_at=normalized.discovered_at,
                last_verified_at=normalized.last_verified_at,
                status=normalized.status,
                is_verified=normalized.is_verified,
                needs_reverification=normalized.needs_reverification,
            )
            self.session.add(internship)
            await self.session.flush()
            source_record = SourceRecord(
                internship_id=internship.id,
                source_id=source_id,
                ats_job_id=normalized.original_job_id,
                source_url=normalized.source_url,
                application_url=normalized.apply_url,
                raw_snapshot_id=raw_snapshot_id,
                field_provenance=normalized.field_provenance,
                first_seen_at=now,
                last_seen_at=now,
            )
            self.session.add(source_record)
            action = "new"

        await self.session.flush()
        await self.session.execute(
            delete(ExtractionEvidence).where(
                ExtractionEvidence.internship_id == internship.id
            )
        )
        for item in normalized.evidence:
            self.session.add(
                ExtractionEvidence(
                    internship_id=internship.id,
                    field=item.field,
                    value=item.value,
                    method=item.method,
                    confidence=item.confidence,
                    evidence_text=item.evidence_text,
                )
            )
        await self.session.flush()
        return internship, action

    async def search(
        self, params: InternshipSearchParams
    ) -> tuple[list[Internship], int, dict[str, list[dict[str, Any]]]]:
        stmt = (
            select(Internship)
            .options(
                selectinload(Internship.company),
                selectinload(Internship.source_records).selectinload(
                    SourceRecord.source
                ),
                selectinload(Internship.link_checks),
            )
            .where(Internship.classification == "internship")
        )
        result = await self.session.execute(stmt)
        records = list(result.scalars().all())

        tokens = (params.q or "").strip().lower().split()
        selected_locations = [str(value) for value in listify(params.location)]
        selected_ats = [str(value) for value in listify(params.ats)]
        selected_statuses = [
            STATUS_TO_INTERNAL.get(str(value), str(value))
            for value in listify(params.status)
        ]
        selected_skills = [str(value).lower() for value in listify(params.skills)]
        selected_durations = [
            int(value) for value in listify(params.duration) if str(value).isdigit()
        ]
        posted_hours = POSTED_WITHIN_HOURS.get(str(params.postedWithin))
        now = datetime.now()

        filtered: list[Internship] = []
        for record in records:
            searchable = " ".join(
                part
                for part in (
                    str(record.id),
                    record.title,
                    record.normalized_title,
                    record.company.name if record.company else None,
                    record.location,
                    record.city,
                    record.country,
                    record.ats,
                    record.status,
                    *record.skills,
                )
                if part
            ).lower()
            if any(token not in searchable for token in tokens):
                continue
            if selected_locations and not any(
                (value.startswith("loc:") and record.location == value[4:])
                or (value.startswith("city:") and record.city == value[5:])
                or record.location == value
                or record.city == value
                or record.country == value
                for value in selected_locations
            ):
                continue
            if params.remote and not record.is_remote:
                continue
            if selected_ats and record.ats not in selected_ats:
                continue
            if selected_statuses and record.status not in selected_statuses:
                continue
            if selected_durations and record.duration_months not in selected_durations:
                continue
            if selected_skills and not all(
                any(str(skill).lower() == wanted for skill in record.skills)
                for wanted in selected_skills
            ):
                continue
            if params.hasDeadline and not record.deadline:
                continue
            if (
                params.stipendStated
                and record.stipend_min is None
                and record.stipend_max is None
            ):
                continue
            if params.stipendMin is not None and (
                record.stipend_max is None
                or float(record.stipend_max) < float(params.stipendMin)
            ):
                continue
            if params.stipendMax is not None and (
                record.stipend_min is None
                or float(record.stipend_min) > float(params.stipendMax)
            ):
                continue
            if posted_hours and (
                not record.posted_at
                or (now - record.posted_at).total_seconds() > posted_hours * 3600
            ):
                continue
            filtered.append(record)

        facets = self._build_facets(filtered)
        filtered.sort(key=self._sort_key(params.sort), reverse=params.sort == "newest")
        page_size = max(1, min(100, params.pageSize or 10))
        total = len(filtered)
        total_pages = max(1, math.ceil(total / page_size))
        page = max(1, min(total_pages, params.page or 1))
        items = filtered[(page - 1) * page_size : page * page_size]
        return items, total, facets

    def _build_facets(
        self, records: list[Internship]
    ) -> dict[str, list[dict[str, Any]]]:
        locations = sorted({record.location for record in records if record.location})
        cities = sorted({record.city for record in records if record.city})
        ats_values = ["greenhouse", "lever", "ashby", "smartrecruiters", "generic"]
        statuses = ["live", "redirected", "closed", "dead"]

        def facet(
            values: list[Any], selector: Any, prefix: str = ""
        ) -> list[dict[str, Any]]:
            counts: dict[Any, int] = {}
            for record in records:
                value = selector(record)
                if value is None or value == "":
                    continue
                counts[value] = counts.get(value, 0) + 1
            return [
                {
                    "value": f"{prefix}{value}",
                    "label": str(value),
                    "count": counts[value],
                }
                for value in values
                if counts.get(value)
            ]

        skill_counts: dict[str, int] = {}
        for record in records:
            for skill in record.skills or []:
                key = str(skill)
                skill_counts[key] = skill_counts.get(key, 0) + 1
        top_skills = sorted(skill_counts, key=lambda key: (-skill_counts[key], key))[
            :18
        ]
        durations = sorted(
            {
                record.duration_months
                for record in records
                if record.duration_months is not None
            }
        )

        skills_facet = [
            {"value": skill, "label": skill, "count": skill_counts[skill]}
            for skill in top_skills
            if skill_counts.get(skill)
        ]
        return {
            "locations": facet(locations, lambda record: record.location, "loc:"),
            "cities": facet(cities, lambda record: record.city, "city:"),
            "ats": facet(ats_values, lambda record: record.ats),
            "statuses": facet(
                statuses,
                lambda record: "live" if record.status == "active" else record.status,
            ),
            "skills": skills_facet,
            "duration": facet(durations, lambda record: record.duration_months),
        }

    def _sort_key(self, sort: str) -> Any:
        if sort == "deadline":
            return lambda record: (
                record.deadline is None,
                record.deadline or "",
                str(record.id),
            )
        if sort == "stipend_desc":
            return lambda record: (
                record.stipend_max is None and record.stipend_min is None,
                -float(record.stipend_max or record.stipend_min or 0),
                str(record.id),
            )
        if sort == "company":
            return lambda record: (
                record.company.name if record.company else "",
                record.title,
            )
        if sort == "verified":
            return lambda record: (
                record.last_verified_at is None,
                -(
                    record.last_verified_at.timestamp()
                    if record.last_verified_at
                    else 0
                ),
            )
        return lambda record: record.discovered_at
