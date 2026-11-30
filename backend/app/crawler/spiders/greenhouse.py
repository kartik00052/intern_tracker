from datetime import UTC, datetime
from typing import Any

from app.crawler.spiders.base import (
    ATS_GREENHOUSE,
    BaseSourceAdapter,
    CompanyTarget,
    JobCandidate,
    SourceFetch,
)
from app.utils.text import clean_text, html_to_text, sha256_json

GREENHOUSE_JOBS_URL = (
    "https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true"
)


class GreenhouseAdapter(BaseSourceAdapter):
    ats_name = ATS_GREENHOUSE

    def board_url(self, token: str) -> str:
        return GREENHOUSE_JOBS_URL.format(token=token)

    async def discover_jobs(self, target: CompanyTarget) -> SourceFetch:
        url = target.base_url or self.board_url(target.board_token)
        client = await self._get_client()
        response = await client.get(url)
        if response.status_code != 200:
            raise RuntimeError(
                f"Greenhouse returned HTTP {response.status_code} for {target.board_token}"
            )
        payload = response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
            raise TypeError("unexpected Greenhouse response shape")
        fetched_at = datetime.now(UTC)
        return SourceFetch(
            source_id=target.source_id,
            company_id=target.company_id,
            company_name=target.company_name,
            url=url,
            payload=payload,
            payload_text=response.text,
            content_hash=sha256_json(payload),
            fetched_at=fetched_at,
            http_status=response.status_code,
            size_bytes=len(response.content),
        )

    def parse_job(self, fetch: SourceFetch, raw_job: dict[str, Any]) -> JobCandidate:
        title = clean_text(raw_job.get("title")) or ""
        identifier = raw_job.get("id")
        source_url = clean_text(raw_job.get("absolute_url")) or fetch.url
        location_obj = raw_job.get("location")
        location = None
        if isinstance(location_obj, dict):
            location = clean_text(location_obj.get("name"))
        departments = raw_job.get("departments")
        department = None
        if isinstance(departments, list) and departments:
            first = departments[0]
            if isinstance(first, dict):
                department = clean_text(first.get("name"))
        content_html = clean_text(raw_job.get("content"))
        text = html_to_text(content_html)
        combined = f"{title} {location or ''}".lower()
        is_remote = "remote" in combined or "anywhere" in combined
        work_mode = (
            "remote" if is_remote else "hybrid" if "hybrid" in combined else "on_site"
        )
        return JobCandidate(
            source_id=fetch.source_id,
            company_id=fetch.company_id,
            company_name=fetch.company_name,
            ats=self.ats_name,
            ats_job_id=str(identifier) if identifier is not None else "",
            source_url=source_url,
            application_url=source_url,
            title=title,
            location=location,
            department=department,
            employment_type=clean_text(raw_job.get("employment_type")),
            description_html=content_html,
            description_text=text,
            content_hash=sha256_json(raw_job),
            fetched_at=fetch.fetched_at,
            extracted_fields={
                "title": title,
                "ats_job_id": str(identifier) if identifier is not None else None,
                "location": location,
                "department": department,
                "absolute_url": source_url,
                "updated_at": raw_job.get("updated_at"),
            },
            inferred_fields={
                "is_remote": is_remote,
                "work_mode": work_mode,
                "evidence_text": f"{title} {location or ''}".strip(),
            },
        )
