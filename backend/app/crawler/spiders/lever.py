from datetime import UTC, datetime
from typing import Any

from app.crawler.spiders.base import (
    ATS_LEVER,
    BaseSourceAdapter,
    CompanyTarget,
    JobCandidate,
    SourceFetch,
)
from app.utils.text import clean_text, html_to_text, sha256_json

LEVER_POSTINGS_URL = "https://api.lever.co/v0/postings/{token}?mode=json"


class LeverAdapter(BaseSourceAdapter):
    ats_name = ATS_LEVER

    def board_url(self, token: str) -> str:
        return LEVER_POSTINGS_URL.format(token=token)

    async def discover_jobs(self, target: CompanyTarget) -> SourceFetch:
        url = target.base_url or self.board_url(target.board_token)
        client = await self._get_client()
        response = await client.get(url)
        if response.status_code != 200:
            raise RuntimeError(
                f"Lever returned HTTP {response.status_code} for {target.board_token}"
            )
        payload = response.json()
        if not isinstance(payload, list) or not all(
            isinstance(item, dict) for item in payload
        ):
            raise ValueError("unexpected Lever response shape")
        return SourceFetch(
            source_id=target.source_id,
            company_id=target.company_id,
            company_name=target.company_name,
            url=url,
            payload=payload,
            payload_text=response.text,
            content_hash=sha256_json(payload),
            fetched_at=datetime.now(UTC),
            http_status=response.status_code,
            size_bytes=len(response.content),
        )

    def parse_job(self, fetch: SourceFetch, raw_job: dict[str, Any]) -> JobCandidate:
        title = clean_text(raw_job.get("text")) or ""
        identifier = raw_job.get("id")
        categories = (
            raw_job.get("categories")
            if isinstance(raw_job.get("categories"), dict)
            else {}
        )
        location = clean_text(categories.get("location"))
        all_locations = categories.get("allLocations")
        if location is None and isinstance(all_locations, list) and all_locations:
            location = clean_text(all_locations[0])
        department = clean_text(categories.get("department")) or clean_text(
            categories.get("team")
        )
        employment_type = clean_text(categories.get("commitment"))
        workplace_type = clean_text(raw_job.get("workplaceType"))
        source_url = clean_text(raw_job.get("hostedUrl")) or fetch.url
        application_url = clean_text(raw_job.get("applyUrl")) or source_url
        created_at = raw_job.get("createdAt")
        posted_at = None
        if isinstance(created_at, (int, float)):
            posted_at = datetime.fromtimestamp(created_at / 1000, tz=UTC)
        description = clean_text(raw_job.get("descriptionPlain")) or html_to_text(
            clean_text(raw_job.get("description"))
        )
        combined = f"{title} {location or ''}".lower()
        explicit_remote = workplace_type in {"remote", "hybrid"}
        inferred_remote = "remote" in combined or "anywhere" in combined
        is_remote = explicit_remote or inferred_remote
        work_mode = (
            workplace_type
            if workplace_type in {"remote", "hybrid", "on-site"}
            else None
        )
        if work_mode is None and inferred_remote:
            work_mode = "remote"
        return JobCandidate(
            source_id=fetch.source_id,
            company_id=fetch.company_id,
            company_name=fetch.company_name,
            ats=self.ats_name,
            ats_job_id=str(identifier) if identifier is not None else "",
            source_url=source_url,
            application_url=application_url,
            title=title,
            location=location,
            department=department,
            employment_type=employment_type,
            posted_at=posted_at,
            description_html=clean_text(raw_job.get("description")),
            description_text=description,
            content_hash=sha256_json(raw_job),
            fetched_at=fetch.fetched_at,
            extracted_fields={
                "text": title,
                "ats_job_id": str(identifier) if identifier is not None else None,
                "location": location,
                "department": department,
                "team": clean_text(categories.get("team")),
                "commitment": employment_type,
                "workplace_type": workplace_type,
                "is_remote": is_remote if explicit_remote else None,
                "work_mode": work_mode if explicit_remote else None,
                "country": raw_job.get("country"),
                "created_at": created_at,
                "hosted_url": source_url,
                "apply_url": application_url,
            },
            inferred_fields=(
                {
                    "is_remote": True,
                    "work_mode": "remote",
                    "evidence_text": f"{title} {location or ''}".strip(),
                }
                if inferred_remote and not explicit_remote
                else {}
            ),
        )
