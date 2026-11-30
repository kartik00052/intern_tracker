# Open Source Research (Phase A)

Date: 2026-12-01. Licenses checked from raw LICENSE files. No code copied; patterns only. No board tokens copied into registry without live verification.

| Repository (exact URL) | Purpose | License (as found) | Maintenance | Useful patterns | Decision | Reason | Impact |
|---|---|---|---|---|---|---|---|
| https://github.com/mherzog4/job-boards | Public ATS board discovery/aggregation | MIT (LICENSE, Copyright 2026 Matt Herzog) | Active-looking catalog; treat as discovery hint only | Provider/board-token catalog shape; separation of provider identifiers | Research only | Board tokens are unverified hints; may be stale/wrong; cannot import directly | No deps; may inform candidate CSV only after live verification |
| https://github.com/Mersetti/ats-job-board-apis | ATS job board API references | MIT (LICENSE, Copyright 2026 Mersetti) | Reference repo; verify endpoints before use | Endpoint patterns per provider; response-shape notes | Research only | Documentation/reference, not runtime dependency; endpoints must be confirmed against official docs | No deps; informs B2 adapter research |
| https://github.com/danielhagever/job-board-apis | Job board API collection | MIT (LICENSE, Copyright 2026 danielhagever) | Reference repo | Provider endpoint inventory | Research only | Same as above; no direct data import | No deps |
| https://github.com/ggambhirdev/shelf | Internship aggregation/filtering app | Apache-2.0 (LICENSE) | Project/app, not library | Incremental ingestion, normalization/dedup architecture ideas, internship filtering | Research only | App-level codebase; copying would be substantial; architecture ideas only | No deps; informs dedup/lifecycle design notes |
| https://github.com/rspeer/python-ftfy | Unicode/text repair | Apache-2.0 (LICENSE.txt, Copyright 2023 Robyn Speer) | Mature, widely used | `fix_text` for mojibake/Unicode cleanup | **Adopted (already in pyproject)** | Already installed; useful for real malformed text; safe when applied to normalized fields only, never raw snapshots | Use in `app/utils/text_normalization.py`; add tests |
| https://github.com/rushter/selectolax | Fast HTML parser | MIT (LICENSE, Copyright 2018-2026 Artem Golubin) | Actively maintained | Lexbor/Modest parsing; CSS selectors | **Retained** | Already used; lexbor backend appropriate | No change unless measurable issue |
| https://esco.ec.europa.eu/en/use-esco/use-esco-services-api | ESCO taxonomy/API | Public service; check terms/attribution before integration | Official EU service | Skill/occupation taxonomy identifiers | Research only (design in A6) | Licensing/attribution and offline cache need design; no runtime integration now | Docs only; possible additive migration later |

## Candidate libraries evaluated

| Candidate | Possible use | License (checked) | Decision | Reason | Impact |
|---|---|---|---|---|---|
| `ftfy` | Unicode repair | Apache-2.0 | Adopted (existing dep) | Already present; apply conservatively to normalized text | `app/utils/text_normalization.py` |
| `extruct` | JSON-LD/microdata JobPosting extraction | BSD-3-Clause (LICENSE) | Deferred to Phase B (evaluate) | Useful for B3; add only if hand-rolled JSON-LD parsing proves fragile on real pages | Possible B3 dependency/use; already in pyproject, keep unused until justified |
| `price-parser` | Stipend amount/currency parsing | MIT (PyPI/common) | Rejected for now | Current scope has no stated stipends in Stage 1 data; regex + evidence is simpler; revisit when real stipend text appears | None |
| `dateparser` | Deadline/posted-date parsing | BSD-3-Clause | Deferred | Only for explicit full dates; risky for ambiguous dates; use stdlib/strict parsing first | None now |
| `courlan` / `url-normalize` + `tldextract` | Canonical URL/domain handling | Apache/MIT/BSD (verify before add) | Rejected for now | Current `urlparse` + safe_http covers needs; add only with demonstrated gap | None |
| `rapidfuzz` | Fuzzy company-name checks | MIT | Retained (existing dep) | Already installed; candidate flagging only, no auto-merge | Future dedup safeguards |
| `trafilatura` | Description extraction from messy HTML | GPLv3+ (verify pinned version before adoption) | **Rejected** | GPLv3 is incompatible with permissive copying/integration goals for this project; selectolax/html_to_text sufficient now | None |
| Scrapy | Crawl orchestration | BSD-3-Clause | Rejected | HTTPX + selectolax + async adapters sufficient; avoid framework swap | None |

## Rejected by policy

| Repository/library | Reason |
|---|---|
| JobSpy-style LinkedIn/Indeed/Glassdoor scrapers | Violates WORKFLOW/public-access policy; no bypass/scraping of restricted sources |
| Stealth/anti-bot/proxy-rotation tooling | Violates ethical crawling/robots policy |
| Any unlicensed code for copying | License unclear; no substantial code copying |

## Notes
- Reference repos may inform *candidate* discovery only. Every candidate must pass live verification before entering `sources` as verified/enabled.
- Raw snapshots are immutable; normalization outputs are stored separately.
