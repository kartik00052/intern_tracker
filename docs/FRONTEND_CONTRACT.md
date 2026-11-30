# Frontend Contract (frozen frontend, backend must match)

Source of truth: `frontend/src/lib/api.js`, `frontend/src/data/*.js`, `frontend/src/views/*.jsx`,
`frontend/src/components/*.jsx` (read-only). All IDs are strings in the frontend; backend UUIDs are
serialized as strings. Timestamps are ISO-8601 with `Z`/offset. `null` is the only allowed
"not stated" marker (frontend renders `NotStated`); never `""`, `0`, `"N/A"`, `"null"`.

## 1. Data-access functions (exact signatures and return shapes)

| Function | Call signature | Return |
|---|---|---|
| `getOverview()` | none | `Overview` (below) |
| `listInternships({ q, filters, sort, page, pageSize })` | defaults `q=''`, `filters={}`, `sort='newest'`, `page=1`, `pageSize=10`; frontend clamps page size 1..100 | `{ items: Internship[], total: int, page: int, pageSize: int, totalPages: int, facets: Facets }` |
| `getInternship(id)` | `id: string` | `Internship | null` |
| `listCompanies({ q, ats, sort })` | defaults `q=''`, `ats=''`, `sort='name'` | `Company[]` (decorated) |
| `getCompany(id)` | `id: string` | `(Company + { internships: Internship[] }) | null` |
| `getPipeline()` | none | `Pipeline` (below) |
| `listCrawlRuns()` | none | `CrawlRun[]` newest-first by `started_at` |

## 2. Internship object (every field the UI reads)

| Field | Type | Null? | UI use / notes |
|---|---|---|---|
| `id` | string (UUID) | no | row key, deep link, saved ledger |
| `company_id` | string (UUID) | no | grouping |
| `company_name` | string | no | row, drawer, CSV |
| `title` | string | no | row, drawer, search |
| `normalized_title` | string \| null | yes | search only; backend normalizes whitespace/Unicode |
| `location` | string \| null | yes | row, drawer, facets `loc:` |
| `city` | string \| null | yes | facets `city:`, location filter |
| `country` | string \| null | yes | location filter; explicit text only |
| `remote` | boolean | no | "remote only" filter, tag |
| `employment_type` | string \| null | yes | always `"Internship"` for published records |
| `stipend_min` | number \| null | yes | formatStipend, min filter, CSV |
| `stipend_max` | number \| null | yes | formatStipend, max filter, CSV |
| `currency` | string \| null | yes | `INR`/`USD` if stated; else null |
| `duration_months` | number \| null | yes | facet, filter, `formatDuration`; null unless literal |
| `deadline` | `YYYY-MM-DD` \| null | yes | sort `deadline`, hasDeadline filter, CSV |
| `posted_at` | ISO datetime \| null | yes | postedWithin filter; never invented by Greenhouse |
| `discovered_at` | ISO datetime | no | sort `newest`, timeline, sparkline |
| `last_verified_at` | ISO datetime \| null | yes | sort `verified`, drawer |
| `status` | enum string | no | UI accepts `live \| redirected \| closed \| dead`; backend internal `active \| closed \| dead \| redirected`, serialized as `active→live` |
| `ats` | enum string | no | `greenhouse \| lever \| ashby \| smartrecruiters \| generic` (Stage 1: greenhouse/lever) |
| `apply_url` | string (https) | no | apply link, "copy link", CSV "Source URL" |
| `skills` | string[] | no (`[]` allowed) | search, drawer, skill facets; `null` internally → serialized `[]` |
| `experience` | string \| null | yes | drawer; null unless literally stated |
| `source_records` | SourceRecord[] | no (`[]` allowed) | provenance drawer |
| `content_hash` | string \| null | yes | dedup drawer, searchable |
| `duplicate_count` | integer | no | merged-source count (= number of source records in Stage 1) |
| `normalized_title`, `ats`, `status`, `id`, skills are read by `searchable()` | | | full-text search target also includes description |

### SourceRecord (inside `source_records`)

| Field | Type | Null? | Notes |
|---|---|---|---|
| `source` | string | no | serialized ATS name / adapter (e.g. `greenhouse`) |
| `ats_job_id` | string \| null | yes | original ATS job id |
| `url` | string | no | source URL (JSON endpoint / posting URL) |
| `discovered_at` | ISO datetime | no | provenance timestamp (`first_seen_at`) |
| `field_provenance` | object<string,string> | no (`{}` allowed) | maps field name → extraction source token |

### LinkCheck (attached at `internship.link_check`; absent → `null`)

| Field | Type | Null? |
|---|---|---|
| `internship_id` | string | no |
| `http_status` | integer \| null | yes (0 allowed for network failure) |
| `latency_ms` | integer \| null | yes |
| `redirect_to` | string \| null | yes |
| `checked_at` | ISO datetime | no |
| `history` | `{ status: integer\|null, checked_at: ISO datetime }[]` | no (`[]` allowed) |

Stage 1: no link checks are performed; `link_check` is `null`. Stage 3 will populate it.

## 3. Company object (decorated)

`id` (string UUID), `name` (string), `domain` (string|null), `careers_url` (string|null),
`ats` (enum, same ATS set), `last_crawled_at` (ISO datetime|null),
`open_roles` (integer = count of internships with serialized status `live`),
`sample_roles` (integer = same count in Stage 1), `spark` (integer[10] discovery counts per
7-day bucket, oldest→newest). `getCompany` adds `internships: Internship[]` sorted by
`discovered_at` desc. `listCompanies` search tokenizes `name domain ats`; sort keys:
`name` (A–Z), `roles` (open_roles desc), `crawled` (last_crawled_at desc).

## 4. CrawlRun object

`id` (string UUID), `adapter` (enum ATS name), `target` (string, board/company label),
`started_at` (ISO datetime), `duration_s` (integer ≥0), `status` (enum `success|partial|failed`;
frontend `StatusDot` also understands `running`), `discovered` (int), `new` (int),
`errors` (int), `error_detail` (string|null). Pipeline page reads exactly these; extra DB
fields (`updated`, `unchanged`, `finished_at`) are not required by the UI.

## 5. Facets (`facets` on list response)

`locations`, `cities`, `ats`, `statuses`, `skills`, `duration`: arrays of
`{ value: string|number, label: string, count: int }`. `locations.value` prefixed `loc:`,
`cities.value` prefixed `city:`, `duration.value` is a number. Only non-null values counted.
`skills` capped at 18 by count desc then label A–Z.

## 6. Overview object

`liveCount` int, `totalRecords` int, `verifiedAt` ISO datetime|null,
`lastCrawlAt` ISO datetime|null, `discovered24h` int, `discovered7d` int,
`newCompanies7d` int, `medianVerifyMinutes` number, `discovery` array of 30
`{ date: YYYY-MM-DD, label: 'Mon DD', discovered: int, published: int }`,
`atsBreakdown` array of `{ ats, count, share: number }` (always all 5 ATS values),
`linkHealth` array of `{ status, label, count, percent: number }` (always all 4 statuses),
`stages` array of `{ key, name, description, count, discarded }` (6 keys:
discover/crawl/extract/normalize/verify/publish), `newIds` string[],
`newArrivals: Internship[]`.

## 7. Pipeline object

`stages` (same as Overview), `discovered` int, `discarded` int, `published` int,
`lastCrawlAt` ISO datetime|null.

## 8. Filters / search / sort / pagination (frontend → API)

`q`: free text; frontend fuzzy-matches id, title, normalized_title, company_name, location,
city, country, ats, status, skills; backend uses Postgres full-text on
title/company/skills/description (backend may be stricter than fuzzy client matching).

`filters` keys sent by `listInternships`:
- `location`: string|string[], values may start `loc:` or `city:`, else match location/city/country
- `remote`: boolean
- `ats`: string|string[]
- `status`: string|string[] (`live|redirected|closed|dead`)
- `stipendMin`, `stipendMax`: number|null (compare against `stipend_max`/`stipend_min`)
- `duration`: number|number[] (months)
- `postedWithin`: `''|24|24h|7|7d|30|30d` → hours 24/168/720
- `skills`: string|string[] (ALL must be present, case-insensitive)
- `hasDeadline`: boolean
- `stipendStated`: boolean

Deep-link query keys (URL hash): `q`, `location`, `remote=1`, `ats`, `status`,
`stipendMin`, `stipendMax`, `duration`, `postedWithin`, `skills`, `hasDeadline=1`,
`stipendStated=1`, `sort`; company page uses `q`, `ats`, `sort`, `internship`.

Sort keys: `newest` (discovered_at desc), `deadline` (nulls last, id tie-break),
`stipend_desc` (max ?? min desc, nulls last), `company` (company_name then title),
`verified` (last_verified_at desc). Pagination `page` (1-based, clamped) and `pageSize`
(1..100, default 10); response echoes `page`, `pageSize`, `totalPages = max(1, ceil(total/pageSize))`.

## 9. CSV export columns (Saved view)

`Record ID, Title, Company, Location, Stipend, Status, Deadline, Source URL, Note`
(last column is browser-local user note; backend never supplies it).

## 10. Fields backend cannot truthfully provide in Stage 1 → serialized as null/[]

| Field | Serialized value | Reason |
|---|---|---|
| `skills` | `[]` | no reliable structured skill list from Greenhouse/Lever Stage 1 APIs; rich extraction is Prompt 2 |
| `experience` | `null` | not a structured ATS field; rich extraction is Prompt 2 |
| `duration_months` | `null` | only literal "N months" text would qualify; Stage 1 cannot assert it from structured fields |
| `stipend_min/max/currency` | `null` | Greenhouse/Lever APIs in Stage 1 expose no salary field; Lever salary object only if literally provided |
| `deadline` | `null` | no structured deadline in these APIs |
| `posted_at` | `null` for Greenhouse | only `updated_at` is provided, which is not a publish date; Lever `createdAt` is used |
| `link_check` | `null` | link verification is Prompt 3 |
| `ats` values `ashby/smartrecruiters/generic` | no records | adapters not built until Prompt 2; facets still list all five |
| status `redirected` | no records | requires link checks (Prompt 3) |
| `verifiedAt`, `medianVerifyMinutes` | `null`/0 | no link checks yet; `is_verified=false` in Stage 1 |
| `careers_url`, `domain` on company | null if unverified | only verified endpoint/company info is stored |

## 11. Endpoint mapping (Stage 1)

- `getOverview` → `GET /api/v1/overview` (Prompt 3 adds stats endpoints; Stage 1 contract test
  validates the list/detail/company/crawl-run shapes and the null fields above)
- `listInternships` → `GET /api/v1/internships`
- `getInternship` → `GET /api/v1/internships/{id}`
- `listCompanies` → `GET /api/v1/companies`
- `getCompany` → `GET /api/v1/companies/{id}`
- `getPipeline` → `GET /api/v1/pipeline`
- `listCrawlRuns` → `GET /api/v1/crawl-runs`
- `GET /api/v1/health` → `{ status: 'ok'|'error', database: 'ok'|'error' }`
