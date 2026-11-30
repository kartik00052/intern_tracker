from app.crawler.pipelines.classification import classify
from app.crawler.pipelines.normalization import normalize
from app.crawler.spiders.base import SourceFetch
from app.crawler.spiders.lever import LeverAdapter


def test_lever_adapter_parses_live_fixture(lever_fetch: SourceFetch) -> None:
    adapter = LeverAdapter()
    raw_job = lever_fetch.raw_jobs[0]

    candidate = adapter.parse_job(lever_fetch, raw_job)

    assert candidate.ats == "lever"
    assert candidate.ats_job_id == "09561ec2-92db-40fb-b9ab-0c82f0ba9a6e"
    assert candidate.title == "Customer Success - Enterprise Engagement Manager"
    assert candidate.department == "Client Solutions"
    assert candidate.location == "Washington, DC"
    assert candidate.employment_type == "Full-time"
    assert candidate.extracted_fields["workplace_type"] == "hybrid"
    assert candidate.extracted_fields["work_mode"] == "hybrid"
    assert candidate.extracted_fields["is_remote"] is True
    assert candidate.application_url == (
        "https://jobs.lever.co/alloy/09561ec2-92db-40fb-b9ab-0c82f0ba9a6e/apply"
    )
    assert "Engagement Manager" in (candidate.description_text or "")
    assert candidate.posted_at is not None
    assert len(candidate.content_hash) == 64
    assert candidate.inferred_fields == {}


def test_lever_manager_role_excluded(lever_fetch: SourceFetch) -> None:
    candidate = LeverAdapter().parse_job(lever_fetch, lever_fetch.raw_jobs[0])

    classification, reasons = classify(candidate)

    assert classification == "excluded"
    assert "senior_or_lead_role" in reasons


def test_lever_normalization_preserves_provenance(lever_fetch: SourceFetch) -> None:
    candidate = LeverAdapter().parse_job(lever_fetch, lever_fetch.raw_jobs[0])
    classification, reasons = classify(candidate)

    normalized = normalize(candidate, classification, reasons)

    assert normalized.work_mode == "hybrid"
    assert normalized.classification == "excluded"
    assert normalized.field_provenance["apply_url"] == "ats:lever.apply_url"
    assert any(
        item.field == "work_mode" and item.method == "extracted"
        for item in normalized.evidence
    )
