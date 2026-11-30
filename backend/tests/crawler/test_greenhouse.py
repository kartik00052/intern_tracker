import copy
from typing import Any

from app.crawler.pipelines.classification import classify
from app.crawler.pipelines.normalization import normalize
from app.crawler.spiders.base import SourceFetch
from app.crawler.spiders.greenhouse import GreenhouseAdapter


def test_greenhouse_adapter_parses_live_fixture(greenhouse_fetch: SourceFetch) -> None:
    adapter = GreenhouseAdapter()
    raw_job = greenhouse_fetch.raw_jobs[0]

    candidate = adapter.parse_job(greenhouse_fetch, raw_job)

    assert candidate.ats == "greenhouse"
    assert candidate.ats_job_id == "7909563002"
    assert candidate.title == "Account Executive, Corporate"
    assert candidate.department == "Sales"
    assert candidate.location == "London, United Kingdom"
    assert candidate.application_url == (
        "https://job-boards.greenhouse.io/airtable/jobs/7909563002"
    )
    assert "hybrid role based in London" in (candidate.description_text or "")
    assert len(candidate.content_hash) == 64
    assert candidate.inferred_fields["work_mode"] == "on_site"


def test_greenhouse_classification_is_conservative(
    greenhouse_fetch: SourceFetch,
) -> None:
    adapter = GreenhouseAdapter()
    candidate = adapter.parse_job(greenhouse_fetch, greenhouse_fetch.raw_jobs[0])

    classification, reasons = classify(candidate)

    assert classification == "uncertain"
    assert reasons == ["no_positive_signal"]


def test_greenhouse_senior_role_excluded(
    greenhouse_fetch: SourceFetch, greenhouse_payload: dict[str, Any]
) -> None:
    senior_job = copy.deepcopy(greenhouse_payload["jobs"][0])
    senior_job["title"] = "Senior Account Executive, Corporate"
    candidate = GreenhouseAdapter().parse_job(greenhouse_fetch, senior_job)

    classification, reasons = classify(candidate)

    assert classification == "excluded"
    assert "senior_or_lead_role" in reasons


def test_normalization_keeps_missing_fields_null(greenhouse_fetch: SourceFetch) -> None:
    adapter = GreenhouseAdapter()
    candidate = adapter.parse_job(greenhouse_fetch, greenhouse_fetch.raw_jobs[0])
    classification, reasons = classify(candidate)

    normalized = normalize(candidate, classification, reasons)

    assert normalized.classification == "uncertain"
    assert normalized.skills == []
    assert normalized.experience is None
    assert normalized.is_verified is False
    assert normalized.last_verified_at is None
    assert normalized.needs_reverification is True
    assert normalized.field_provenance["apply_url"] == "ats:greenhouse.apply_url"
    assert any(
        item.field == "classification" and item.method == "inferred"
        for item in normalized.evidence
    )
