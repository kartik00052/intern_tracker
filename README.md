# Internship Intelligence Engine

High-throughput, ethical, source-grounded internship discovery and aggregation platform. The system discovers internships from official public ATS endpoints, normalizes and stores them with provenance, and serves a frozen frontend contract through FastAPI.

> **Current status: Gate 1 PASS (Prompt 1 complete).** Real-data vertical slice is working end-to-end for Greenhouse + Lever. Prompt 2/3 work has not started.

---

## What this project does

- **ATS-first ingestion** — official public Greenhouse and Lever JSON endpoints (Stage 1).
- **Deterministic pipeline** — `verified source -> fetch -> classify -> normalize -> store -> API`.
- **Provenance-first storage** — every internship keeps `source_records` with source URL, ATS job id, discovery time, and field provenance.
- **Zero-hallucination policy** — missing fields are `null`; no invented stipends, deadlines, posted dates, or skills.
- **Idempotent upserts** — reruns update by `(source_id, ats_job_id)` without duplicating rows.
- **Auditability** — raw snapshots, crawl runs, extraction evidence, and audit CLI checks.
- **Frozen frontend contract** — backend responses match `docs/FRONTEND_CONTRACT.md`.

---

## Gate 1 snapshot

| Metric | Value |
|---|---:|
| Verified sources | 36 (12 Greenhouse, 24 Lever) |
| Postings discovered (live crawl) | 2416 |
| Internships stored | 76 (56 Greenhouse, 20 Lever) |
| Excluded | 1589 |
| Uncertain | 751 |
| Crawl errors | 0 |
| Pytest | 46 passed |
| Ruff | pass |
| Audit checks | pass (freshness 0/76 expected at Stage 1) |

See [`PROGRESS.md`](PROGRESS.md) for full evidence, commands, rejects, and the 30-item manual review sample.

---

## Architecture (Stage 1)

```mermaid
flowchart LR
    A[Source Registry\ncandidate_sources.csv] --> B[verify_sources.py]
    B --> C[Verified Sources DB]
    C --> D[run_crawler.py]
    D --> E[Safe HTTP Client]
    E --> F[Greenhouse / Lever Adapters]
    F --> G[Raw Snapshots]
    F --> H[Classifier v1]
    H -->|internship| I[Normalization + Evidence]
    H -->|excluded/uncertain| J[Audit / Counts]
    I --> K[(PostgreSQL)]
    K --> L[FastAPI /api/v1]
    L --> M[Frontend Contract]
    K --> N[audit_data.py]
```

### Core components

| Area | Path | Purpose |
|---|---|---|
| API | `backend/app/api/routes/` | Contract routes: internships, companies, crawl-runs, overview, pipeline, health |
| Adapters | `backend/app/crawler/spiders/` | Greenhouse/Lever official JSON adapters |
| Pipelines | `backend/app/crawler/pipelines/` | Classification, normalization, evidence |
| Repository | `backend/app/repositories/internship_repo.py` | Idempotent upsert, search/filter/facets |
| Models | `backend/app/models/` | Company, Source, Internship, SourceRecord, RawSnapshot, ExtractionEvidence, CrawlRun, LinkCheck |
| Safety | `backend/app/utils/safe_http.py` | SSRF/private-IP/redirect/size/timeout/rate-limit guards |
| Scripts | `backend/scripts/` | `verify_sources.py`, `run_crawler.py`, `audit_data.py` |
| Contract | `docs/FRONTEND_CONTRACT.md` | Frozen frontend data contract |
| Tests | `backend/tests/` | Recorded fixtures, classifier, adapters, repo idempotency, API routes, safe HTTP |

---

## Tech stack

| Layer | Tech |
|---|---|
| Language | Python 3.12 |
| API | FastAPI |
| ORM / Migrations | SQLAlchemy 2.0 (async) + Alembic |
| Database | PostgreSQL (local isolated instance for dev/test) |
| HTTP | httpx + tenacity |
| HTML parsing | selectolax (lexbor) |
| Validation | Pydantic v2 / pydantic-settings |
| Package manager | uv |
| Lint/format | Ruff |
| Tests | pytest + pytest-asyncio + httpx ASGITransport |

---

## Repository layout

```text
internship-intelligence/
├── backend/
│   ├── alembic/                  # migrations
│   ├── app/
│   │   ├── api/routes/           # FastAPI endpoints
│   │   ├── core/                 # settings/config
│   │   ├── crawler/pipelines/    # classification, normalization
│   │   ├── crawler/spiders/      # greenhouse, lever adapters
│   │   ├── db/                   # session/base
│   │   ├── models/               # SQLAlchemy models
│   │   ├── repositories/         # DB access/upsert/search
│   │   ├── schemas/              # Pydantic schemas
│   │   └── utils/                # safe_http, text helpers
│   ├── data/                     # candidate/rejected source registries
│   ├── scripts/                  # verify_sources, run_crawler, audit_data
│   ├── tests/                    # unit + contract + recorded fixtures
│   └── .env.example
├── docs/
│   └── FRONTEND_CONTRACT.md      # frozen frontend contract
├── frontend/                     # existing frontend (read-only for backend work)
├── workflow.md                   # project rulebook / gates
├── PROGRESS.md                   # Gate 1 evidence and status
└── README.md
```

---

## Local setup (Windows / PowerShell)

### Prerequisites
- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL 16+ (local install or your own instance)

### 1) Install dependencies

```powershell
cd backend
uv sync
```

### 2) Configure environment

```powershell
Copy-Item .env.example .env
```

Set at minimum:

```env
DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5433/internships
TEST_DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:5433/internships_test
CRAWLER_USER_AGENT=InternshipIntelBot/1.0 (+contact)
```

> Use `127.0.0.1` (not `localhost`) on Windows for async psycopg stability.

### 3) Run migrations

```powershell
uv run alembic upgrade head
uv run alembic current
```

### 4) Verify sources

```powershell
uv run python scripts/verify_sources.py
```

Reads `backend/data/candidate_sources.csv`, writes rejects to `backend/data/rejected_sources.csv`, and upserts verified Company/Source rows.

### 5) Crawl

```powershell
# all enabled verified sources
uv run python scripts/run_crawler.py --all-enabled

# single source
uv run python scripts/run_crawler.py --ats greenhouse --board-token figma
uv run python scripts/run_crawler.py --ats lever --board-token zoox
```

### 6) Audit

```powershell
uv run python scripts/audit_data.py --sample 30
```

Checks provenance, URL validity, null markers, money/date hallucinations, enum validity, purity, evidence, dedup/idempotency signals, registry staleness, and freshness.

### 7) Run API

```powershell
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 8) Tests and lint

```powershell
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

---

## API endpoints (Stage 1)

| Method | Endpoint | Contract purpose |
|---|---|---|
| GET | `/api/v1/health` | Health + DB status |
| GET | `/api/v1/internships` | Search/filter/sort/paginate internships + facets |
| GET | `/api/v1/internships/{id}` | Internship detail |
| GET | `/api/v1/companies` | Company list (decorated) |
| GET | `/api/v1/companies/{id}` | Company detail + internships |
| GET | `/api/v1/crawl-runs` | Crawl run history |
| GET | `/api/v1/overview` | Dashboard overview |
| GET | `/api/v1/pipeline` | Pipeline stats |

Contract details and nullability rules: [`docs/FRONTEND_CONTRACT.md`](docs/FRONTEND_CONTRACT.md).

---

## Data integrity rules

- **No fake data.** No seeds, no placeholder rows in production DB.
- **Null means unknown.** Never use `""`, `"N/A"`, `0`, or `"unknown"` as fake values.
- **Provenance required.** Every stored internship has source records and apply URL provenance.
- **Evidence required for inferred fields.** Inferred values include `extraction_evidence` with `method="inferred"`.
- **Conservative classification.** Only clear internship signals are stored as internships; ambiguous cases become `uncertain`.
- **Idempotent ingestion.** Same ATS job rerun should not create duplicates.

---

## Known Stage 1 limitations

These are expected and documented in `PROGRESS.md`:

- `skills=[]`, `experience=null`, `duration_months=null`, `stipend_min/max/currency=null`, `deadline=null`.
- Greenhouse `posted_at=null` because public API exposes `updated_at`, not publish date.
- `last_verified_at=null`, `is_verified=false`, `link_check=null`; freshness is `0/76` until link verification exists.
- Location/country parsing is conservative.
- Only Greenhouse + Lever adapters are enabled.

---

## Roadmap

| Phase | Status | Scope |
|---|---|---|
| **Gate 1 / Prompt 1** | **PASS** | GH/Lever vertical slice, contract API, audit, tests |
| Prompt 2 | Next | Ashby/SmartRecruiters, richer extraction, normalization, dedup improvements |
| Prompt 3 | Planned | Link verification, freshness, scoring, alerts, hardening |
| Frontend integration | Planned | Connect existing frontend to live contract API |

---

## Ethical crawling

- Use official public ATS endpoints first.
- Respect rate limits and backoff; default polite per-domain throttling.
- Send honest User-Agent.
- No login/captcha/paywall bypass.
- No LinkedIn scraping.
- Store raw snapshots and provenance for auditability.

---

## Contributing / dev workflow

```powershell
cd backend
uv sync
uv run ruff check .
uv run ruff format .
uv run pytest -q
```

Before opening a PR, run the audit against a populated DB and include evidence for any crawler/parser changes.

## License

MIT (see [`LICENSE`](LICENSE) if present).
