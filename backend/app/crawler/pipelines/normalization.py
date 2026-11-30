from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.crawler.spiders.base import JobCandidate
from app.utils.text_normalization import (
    normalize_location,
    normalize_text,
    normalize_title,
)

COUNTRY_ALIASES = {
    "india": "India",
    "united states": "United States",
    "united states of america": "United States",
    "usa": "United States",
    "us": "United States",
    "united kingdom": "United Kingdom",
    "uk": "United Kingdom",
    "canada": "Canada",
    "australia": "Australia",
    "germany": "Germany",
    "france": "France",
    "netherlands": "Netherlands",
    "singapore": "Singapore",
    "ireland": "Ireland",
    "switzerland": "Switzerland",
}


@dataclass
class EvidenceData:
    field: str
    value: str | None
    method: str
    confidence: float
    evidence_text: str | None


@dataclass
class NormalizedInternship:
    company_id: Any
    title: str
    normalized_title: str
    location: str | None
    city: str | None
    country: str | None
    is_remote: bool
    employment_type: str
    work_mode: str | None
    description_text: str | None
    skills: list[str]
    experience: None
    classification: str
    classification_reasons: list[str]
    ats: str
    source_url: str
    apply_url: str
    original_job_id: str
    fetched_at: datetime
    content_hash: str
    discovered_at: datetime
    last_verified_at: None
    status: str
    is_verified: bool
    needs_reverification: bool
    search_text: str
    field_provenance: dict[str, str]
    evidence: list[EvidenceData] = field(default_factory=list)


def split_location(location: str | None) -> tuple[str | None, str | None]:
    clean = normalize_location(location)
    if not clean:
        return None, None
    parts = [part.strip() for part in clean.split(",") if part.strip()]
    country = None
    for part in reversed(parts):
        key = part.lower().strip()
        if key in COUNTRY_ALIASES:
            country = COUNTRY_ALIASES[key]
            break
    city = None
    if country and parts:
        candidate = parts[0]
        if "remote" not in candidate.lower():
            city = candidate
    return city, country


def normalize(
    candidate: JobCandidate,
    classification: str,
    reasons: list[str],
) -> NormalizedInternship:
    title = normalize_title(candidate.title) or ""
    location = normalize_location(candidate.location)
    city, country_from_location = split_location(location)
    country = country_from_location
    is_remote = bool(
        candidate.extracted_fields.get("is_remote")
        or candidate.inferred_fields.get("is_remote")
    )
    work_mode = candidate.extracted_fields.get(
        "work_mode"
    ) or candidate.inferred_fields.get("work_mode")
    evidence: list[EvidenceData] = []

    for key in ("is_remote", "work_mode"):
        if (
            key in candidate.extracted_fields
            and candidate.extracted_fields[key] is not None
        ):
            value = candidate.extracted_fields[key]
            evidence.append(
                EvidenceData(
                    field=key,
                    value=None
                    if value is None
                    else str(value).lower()
                    if isinstance(value, bool)
                    else str(value),
                    method="extracted",
                    confidence=1.0,
                    evidence_text=f"ats:{candidate.ats}.{key}",
                )
            )
        elif key in candidate.inferred_fields:
            value = candidate.inferred_fields[key]
            evidence_text = candidate.inferred_fields.get("evidence_text")
            evidence.append(
                EvidenceData(
                    field=key,
                    value=None
                    if value is None
                    else str(value).lower()
                    if isinstance(value, bool)
                    else str(value),
                    method="inferred",
                    confidence=0.7,
                    evidence_text=evidence_text
                    if isinstance(evidence_text, str)
                    else None,
                )
            )

    confidence = (
        0.9
        if classification == "internship"
        else 0.6
        if classification == "uncertain"
        else 0.8
    )
    evidence.append(
        EvidenceData(
            field="classification",
            value=classification,
            method="inferred",
            confidence=confidence,
            evidence_text=", ".join(reasons) or None,
        )
    )

    provenance = {
        "title": f"ats:{candidate.ats}.title",
        "location": f"ats:{candidate.ats}.location",
        "department": f"ats:{candidate.ats}.department",
        "apply_url": f"ats:{candidate.ats}.apply_url",
        "ats_job_id": f"ats:{candidate.ats}.id",
    }
    description_text = normalize_text(candidate.description_text)
    search_text = " ".join(
        part
        for part in (
            normalize_text(candidate.company_name),
            title,
            location,
            normalize_text(candidate.department),
            description_text,
        )
        if part
    ).lower()

    return NormalizedInternship(
        company_id=candidate.company_id,
        title=title,
        normalized_title=title,
        location=location,
        city=city,
        country=country,
        is_remote=is_remote,
        employment_type="Internship",
        work_mode=work_mode,
        description_text=description_text,
        skills=[],
        experience=None,
        classification=classification,
        classification_reasons=reasons,
        ats=candidate.ats,
        source_url=candidate.source_url,
        apply_url=candidate.application_url,
        original_job_id=candidate.ats_job_id,
        fetched_at=candidate.fetched_at,
        content_hash=candidate.content_hash,
        discovered_at=candidate.fetched_at,
        last_verified_at=None,
        status="active",
        is_verified=False,
        needs_reverification=True,
        search_text=search_text,
        field_provenance=provenance,
        evidence=evidence,
    )
