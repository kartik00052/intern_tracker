# Progress — Internship Intelligence Engine

## Current status

**Gate 1: PASS (Prompt 1 complete).** Prompt 2/3 work has not started.

## Prompt 1 / Gate 1 summary

Built the real-data vertical slice for official public ATS sources:

`verified source -> fetch -> classify -> normalize -> store -> API -> frontend contract`

### Scope delivered
- Frozen frontend contract: `docs/FRONTEND_CONTRACT.md`
- SQLAlchemy 2.0 models + Alembic initial migration (`0001_initial`)
- Safe outbound HTTP client (`safe_http.py`) with SSRF/DNS/private-IP/redirect/size/timeout/rate-limit guards
- Source registry verification CLI and recorded rejects
- Greenhouse and Lever official JSON adapters
- Deterministic classifier v1 with reason codes and evidence
- Conservative normalization with field provenance and extraction evidence
- Idempotent repository upsert by `(source_id, ats_job_id)`
- FastAPI routes matching the frozen frontend contract
- Crawl and audit CLIs
- Recorded real API fixtures and pytest suite

### Out of scope (intentionally not done)
- Ashby / SmartRecruiters / Workable adapters
- Playwright / JS rendering
- Celery / Redis / distributed queue
- Deduplication groups / fuzzy cross-source dedup
- Link health verification / freshness updates
- Prompt 2 rich extraction (skills, experience, stipend, deadline, duration)
- Prompt 3 verification/scoring/alerts
- Frontend changes

## Gate 1 evidence

### Environment
- OS: Windows (`win32`)
- Python: `3.12.13` (`uv run python --version`)
- DB: isolated local PostgreSQL, `127.0.0.1:5433`, trust auth, user `postgres`
- DB names: `internships`, `internships_test`
- Windows async fix: `WindowsSelectorEventLoopPolicy` in `alembic/env.py`, `tests/conftest.py`, and crawl scripts

### Commands run

```powershell
# migrations
uv run alembic upgrade head
uv run alembic current
uv run alembic downgrade -1
uv run alembic upgrade head

# quality
uv run ruff format .
uv run ruff check . --fix
uv run ruff check .
uv run ruff format --check .

# tests
uv run pytest -q

# source verification
uv run python scripts/verify_sources.py

# crawl
uv run python scripts/run_crawler.py --all-enabled

# audit
uv run python scripts/audit_data.py --sample 30
```

### Results

| Check | Result |
|---|---|
| `alembic upgrade head` | PASS |
| `alembic current` | `0001_initial (head)` |
| `alembic downgrade -1` / `upgrade head` | PASS |
| `ruff check .` | All checks passed |
| `ruff format --check .` | 74 files already formatted |
| `pytest -q` | **46 passed** |
| API contract smoke (ASGI) | 200 for `/api/v1/health`, `/overview`, `/pipeline`, `/internships`, `/companies`, `/crawl-runs` |

## Source registry (verified / rejected)

Registry files:
- Candidates: `backend/data/candidate_sources.csv`
- Rejected: `backend/data/rejected_sources.csv`

### Verified
- **36 sources enabled** total
- **Greenhouse: 12**
- **Lever: 24**

### Notable rejects
- `stripe` (Greenhouse) — `ResponseTooLargeError: response exceeded 5242880 bytes`
- `databricks` (Greenhouse) — `ResponseTooLargeError: response exceeded 5242880 bytes`
- Multiple guessed company tokens — HTTP 404 / not a valid public board endpoint

## Live crawl evidence

Command: `uv run python scripts/run_crawler.py --all-enabled`

| Metric | Value |
|---:|---:|
| Sources crawled | 36 |
| Postings discovered | 2416 |
| Internships stored (classification=internship) | 76 |
| Excluded | 1589 |
| Uncertain | 751 |
| Crawl errors | 0 |

### Stored internships by ATS

| ATS | Count |
|---|---:|
| Greenhouse | 56 |
| Lever | 20 |

### Stored internships by country (Stage 1 parsed)

| Country | Count |
|---|---:|
| unknown | 64 |
| United States | 11 |
| India | 1 |

## Audit evidence

Command: `uv run python scripts/audit_data.py --sample 30`

| Audit check | Result | Notes |
|---|---|---|
| Provenance | PASS | `source_records`, `apply_url`, `ats_job_id`, provenance present |
| URL validity | PASS | apply/source URLs valid https |
| Null markers | PASS | no empty-string/`N/A` markers in audited fields |
| Money | PASS | no unstated money values; Stage 1 stipend fields null |
| Dates | PASS | no invented dates |
| Enums | PASS | valid classification/status/ATS values |
| Purity | PASS | no excluded/senior/people-ops in stored internships; honors `structured_intern_signal` |
| Evidence | PASS | inferred fields have `extraction_evidence` with `method=inferred` |
| Dedup | PASS | idempotent upsert by `(source_id, ats_job_id)`; rerun unchanged |
| Registry stale | PASS | verified sources within freshness window |
| Freshness | **0/76 verified in last 7 days** | **Expected at Stage 1** — no link checks / `last_verified_at` not populated |

## Manual review sample (30 random stored internships)

Seed: `random.seed(1)` over `GET /api/v1/internships?page=1&pageSize=100` (ASGI contract query).

| ID | Company | Title | Apply URL |
|---|---|---|---|
| adf1e1db-408d-40c7-9143-5448c38236b1 | Zoox | Supply Chain AI Intern [Summer 2027] | https://jobs.lever.co/zoox/1a41e141-7e0b-4474-b4eb-bf89032bd7a8/apply |
| aa83558a-8ac4-4208-a878-7dbb5fe579cb | Figma | PhD Intern, Software Engineer - Interaction Design (2027) | https://boards.greenhouse.io/figma/jobs/6241542004?gh_jid=6241542004 |
| 1838b5ca-2672-47a5-9599-2c416597af93 | Zoox | Industrial Design Intern [Summer 2027] | https://jobs.lever.co/zoox/23867c45-d2df-4f87-86ff-244c864614cd/apply |
| 8ba85ed5-5b1c-434f-a58e-4c1983b61a17 | Pinterest | Machine Learning Intern 2027 (Zurich) | https://www.pinterestcareers.com/jobs/?gh_jid=8214757 |
| 3e050486-3323-407e-8df4-2c10e49eb501 | Zoox | Software Engineer Intern, Software Platforms & Product [Summer 2027] | https://jobs.lever.co/zoox/88f6cb68-1534-44af-80db-10e43c203520/apply |
| 3fb163f4-597e-4af2-86c5-cb5f7bf74d39 | Coinbase | Strategic Sourcing Intern | https://www.coinbase.com/careers/positions/8376084?gh_jid=8376084 |
| 76873cd7-79bf-4be7-923c-624969ee814d | Coinbase | Policy Intern | https://www.coinbase.com/careers/positions/8175556?gh_jid=8175556 |
| 00a66fbe-2306-4aa5-aaff-58bfdf58a869 | Coinbase | Security Engineer Intern | https://www.coinbase.com/careers/positions/8415869?gh_jid=8415869 |
| 67bc1d53-ad82-4b6d-8ab3-33b49d6aa85a | Coinbase | Accounting Intern | https://www.coinbase.com/careers/positions/8173991?gh_jid=8173991 |
| e6e177cf-78bd-4241-91bb-60e629972f2b | Robinhood | Corporate Finance Intern (Summer 2027) | https://boards.greenhouse.io/robinhood/jobs/8357464?t=gh_src=&gh_jid=8357464 |
| f689fca3-41b6-4fa4-80cc-538b23e34958 | Zoox | Process Improvement Intern (L) [Summer 2027] | https://jobs.lever.co/zoox/7ff6f68a-52bd-48ab-87d4-029bcc43fa9f/apply |
| 2e3081e4-e2ee-4654-a649-6627f9f953ad | Coinbase | Software Engineer Intern | https://www.coinbase.com/careers/positions/8168315?gh_jid=8168315 |
| eb9bd27a-615d-4ed2-b146-1ba73b8247a9 | Zoox | Feature Integration Intern [Summer 2027] | https://jobs.lever.co/zoox/2e4e91c3-f127-4c5b-9291-b93b8a340a2f/apply |
| 573af136-f39b-4d20-a53f-9b2ef00714d2 | Figma | PhD Intern, Data Science (2027) | https://boards.greenhouse.io/figma/jobs/6200626004?gh_jid=6200626004 |
| d55a9668-d5e3-4f96-aeeb-7c7987e4160b | Coinbase | Institutional Operations Intern | https://www.coinbase.com/careers/positions/8175569?gh_jid=8175569 |
| f9c4d7dc-5f63-4881-8816-7056706497fe | MongoDB | 2027 - Summer Software Engineer Intern, Dublin | https://www.mongodb.com/careers/job/?gh_jid=8267099 |
| 987a5a3c-aba1-4986-bf86-7e90ebbc95b8 | Robinhood | Investment Analyst MBA Intern, Robinhood Ventures (Summer 2027) | https://boards.greenhouse.io/robinhood/jobs/8198187?t=gh_src=&gh_jid=8198187 |
| 1ef99e01-6422-4c50-b13a-583bf269c4f2 | Pinterest | Sales Analytics Intern 2027 (USA) | https://www.pinterestcareers.com/jobs/?gh_jid=8214783 |
| 1444e310-3a37-4146-94ed-c4e97966a454 | Figma | Early Career, Inside Sales Representative (2027) | https://boards.greenhouse.io/figma/jobs/6174190004?gh_jid=6174190004 |
| 2ee6515c-f6b5-4d05-8de0-7f349753b438 | Coinbase | Analytics Engineer Intern | https://www.coinbase.com/careers/positions/8175471?gh_jid=8175471 |
| 4df36e70-54b0-4972-8a65-8e0d250429ce | Zoox | AI Engineering Intern, Operational Safety [Summer 2027] | https://jobs.lever.co/zoox/0168ad29-2fd8-4c91-865c-b9fff8aa30c1/apply |
| 18e4076d-de4b-49d8-9198-dc4fa28f462d | Pinterest | Strategy & Operations Intern 2027 (USA) | https://www.pinterestcareers.com/jobs/?gh_jid=8334878 |
| 61633436-b73b-4de3-b16d-7ad9f711a73c | Robinhood | People Partner Intern (Summer 2027) | https://boards.greenhouse.io/robinhood/jobs/8197614?t=gh_src=&gh_jid=8197614 |
| d6b925d8-e131-4017-9981-8daf6bec6443 | Figma | Software Engineer Intern (Summer 2027) | https://boards.greenhouse.io/figma/jobs/6143238004?gh_jid=6143238004 |
| 86683e20-7aa9-4ab3-b0a4-7b3c8659d628 | Groww | Content - Intern | https://job-boards.eu.greenhouse.io/groww/jobs/5049076101 |
| a3db7e8d-24b8-4efe-be85-2487228ab092 | Zoox | Service Designer Intern [Summer 2027] | https://jobs.lever.co/zoox/9fdd6600-099c-45e3-beab-f0ec7dbc296a/apply |
| d50462e7-8a0f-4fa6-b190-be1f6dbb32e2 | Pinterest | Product Design Intern (USA) | https://www.pinterestcareers.com/jobs/?gh_jid=8350814 |
| 18002200-bd01-49c2-b960-be5f886a500e | Zoox | Hardware Engineer Intern, Vehicle Development [Summer 2027] | https://jobs.lever.co/zoox/0accbf9e-9b09-4733-b495-fb6dce13ba62/apply |
| fa4e2612-6227-46bd-98ba-d87bba02c86b | MongoDB | 2027 - AI and People Transformation Intern, NYC | https://www.mongodb.com/careers/job/?gh_jid=8346138 |
| 8077710d-6810-4d47-a5ab-b92791659762 | Zoox | Data Science Intern [Summer 2027] | https://jobs.lever.co/zoox/85c6aec7-8da2-445d-9c4d-812365dbce97/apply |

## Known Stage 1 limitations (expected)

- `skills=[]`, `experience=null`, `duration_months=null`, `stipend_min/max/currency=null`, `deadline=null` — rich extraction is Prompt 2.
- Greenhouse `posted_at=null` (API gives `updated_at`, not publish date); Lever uses `createdAt`.
- `last_verified_at=null`, `is_verified=false`, `link_check=null`, freshness `0/76` — link verification is Prompt 3.
- `status` is stored as internal enum but serialized to frontend contract (`active -> live`).
- Location/country parsing is conservative; unknown fields remain `null`.
- Background uvicorn smoke via external HTTP had a Windows/async quirk; ASGI contract smoke passed for all required endpoints.

## Next phase (after Gate 1 approval)

**Prompt 2 only after Gate 1 passes**: Ashby/SmartRecruiters adapters, richer extraction, stronger normalization, dedup improvements, scoring hooks — per `workflow.md`.
