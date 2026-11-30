# WORKFLOW.md — Internship Intelligence Engine: Backend Build Rules

> Give this file to your coding agent **with every prompt**. It is the rulebook. Prompts say *what to build*; this file says *how to work* and *what counts as done*.
> Order: `WORKFLOW.md` → `PROMPT_1` → gate → `PROMPT_2` → gate → `PROMPT_3` → final gate.

---

## 1. MISSION
Build a backend that ingests **real, verifiable internship listings** from legitimate public sources and serves them to the **existing React frontend** through one unified API. Every record must be traceable to a live source, with provenance and verification status.

**Not the mission:** scraping "the entire internet", scraping LinkedIn, demo/fake data, redesigning the frontend.

---

## 2. GOLDEN RULES (violating any one = task failed)

### Data truth
1. **No fake data. Ever.** No seed internships, no Faker, no lorem, no "sample" rows, no hand-typed listings. The database contains only records produced by a real fetch from a real source.
2. **Missing means `null`.** Stipend, deadline, duration, eligibility, graduation year: if the source does not state it, store `null` and the UI shows "Not disclosed". Never default, never guess, never use `0`, `""`, `"N/A"`.
3. **Inference ≠ fact.** Anything derived by rules/ML (domain, role category, skills not explicitly listed, fresher-eligible) is stored in `extraction_evidence` with `method = "inferred"` and a confidence. Only text found in the source is `method = "extracted"`.
4. **Provenance on every record:** `source_url`, `application_url`, `ats_name`, `original_job_id`, `fetched_at`, and a `content_hash` of the raw payload. Raw payloads are kept (`raw_snapshots`) so any value can be re-derived and audited.
5. **"Verified" has one meaning:** the listing was fetched from the source's official public endpoint in this run **and** the application URL returned an acceptable HTTP status (2xx, or a followed redirect that still resolves on the same ATS/company domain). Everything else is `unverified`.
6. **A failed fetch never closes a job.** Keep the last known state, mark `needs_reverification`, retry later. Only a source-confirmed removal/closed signal (job absent from a successful full listing, or explicit closed status/410) moves a job to `closed`.
7. **Source IDs must be proven.** Never invent a Greenhouse/Lever/Ashby board token. A source enters the registry only after a live request returns HTTP 200 with the expected JSON shape. Failed candidates are logged and dropped.

### Engineering
8. **The frontend is frozen.** Do not change components, CSS, layout, copy or behavior. The backend adapts to the frontend's data contract, not the reverse (see Section 4). The only permitted frontend change is replacing the internals of the single data-access file (`src/lib/api.js` or equivalent) plus an API base URL env var, and only in Prompt 3.
9. **Use the existing backend structure** (`backend/app/...`, `uv`, Alembic, SQLAlchemy 2, FastAPI, Pydantic v2, HTTPX, Tenacity, selectolax/lxml). Do not restructure the repo or swap frameworks.
10. **Public, permitted access only.** Official public ATS endpoints first. Respect robots.txt, rate limits and site terms. No login bypass, CAPTCHA bypass, Cloudflare evasion, or scraping behind auth. No LinkedIn/Indeed scraping.
11. **SSRF-safe by default.** Every outbound URL passes the safe-fetch layer (scheme allowlist, DNS resolution check blocking private/loopback/link-local/metadata IPs, redirect re-validation, timeout, max response size).
12. **Secrets stay out of git.** `.env` only; `.env.example` has placeholders. No keys in code, logs, or fixtures.
13. **Small, reversible steps.** One feature per commit. Migrations are additive and reversible. Never edit an applied migration.
14. **Tests prove behavior.** Adapters are tested against **recorded real responses** (saved from live calls, secrets-free) as fixtures. Fixtures are test-only, never loaded into the production database.

---

## 3. WORKING METHOD (follow for every task)
1. **Read** the relevant existing code and this file. State your plan in ≤10 lines.
2. **Verify assumptions with live calls** (a real HTTP request, a real DB query) before coding against them.
3. **Implement the smallest slice** that can be run end-to-end.
4. **Run it for real**: execute the command, show the real output.
5. **Test + lint:** `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`.
6. **Audit the data** with `scripts/audit_data.py` (Section 6).
7. **Update `PROGRESS.md`** (Section 8). Then commit.
8. **Stop at the gate.** Do not start the next prompt until the gate passes.

If blocked (source down, endpoint changed, ambiguous requirement): do not fake or skip silently. Log it in `PROGRESS.md` under *Blockers*, choose the safest conservative behavior, and continue with what is unblocked.

---

## 4. FRONTEND CONTRACT LOCK
Before writing API code, the agent must open the frontend and extract, into `docs/FRONTEND_CONTRACT.md`:
- Every function in the data-access file (e.g. `getOverview`, `listInternships`, `getInternship`, `listCompanies`, `getCompany`, `getPipeline`, `listCrawlRuns`) with exact argument and return shapes.
- Every field the UI reads on internship, company, crawl run, link check, provenance and overview objects (names, types, nullability, enums such as `status` and `ats`).
- Every filter, sort option, pagination parameter and CSV export column the UI uses.

Then the API **serializers** produce exactly those shapes. If the backend's internal model differs, translate in the serializer layer. Add a **contract test** that validates real API responses against the shapes in `FRONTEND_CONTRACT.md`. If the UI needs a field the backend cannot truthfully supply, return `null`; do not fabricate and do not change the UI.

---

## 5. STAGES AND GATES

### Stage 1 — Foundation + first real vertical slice (Prompt 1)
Deliverables: DB + migrations, source registry with verified boards, Greenhouse + Lever adapters, internship classifier v1, normalize/store pipeline, core API endpoints, CLI crawl, tests.
**Gate 1 (all must pass):**
- [ ] `uv run alembic upgrade head` on a clean DB succeeds; `alembic downgrade -1` and upgrade again succeeds.
- [ ] ≥ 2 distinct ATS providers each have ≥ 3 live-verified sources in the registry (counts reported, not assumed).
- [ ] A real crawl stores records; `audit_data.py` reports **0** records without `source_url`, `application_url`, `original_job_id`, `fetched_at`.
- [ ] 0 non-internship roles in the sample review of 30 random stored records (agent prints them with their source links for manual review).
- [ ] `GET /api/v1/internships` and `/{id}` return real data matching the frontend contract (contract test green).
- [ ] No mock/seed data in DB or code paths.

### Stage 2 — Multi-source + intelligence (Prompt 2)
Deliverables: Ashby, SmartRecruiters, Workable adapters; JSON-LD generic extractor; Playwright fallback; safe-fetch/robots/rate limit; skills/domain/stipend/duration/eligibility extraction with evidence; dedup; lifecycle.
**Gate 2:**
- [ ] ≥ 4 ATS providers working with live-verified sources.
- [ ] Extraction precision spot-check: 50 random records reviewed (printed with source links); stipend/deadline/duration present only when literally in source text; report error count.
- [ ] Dedup: no merges across different companies; no merges of different job IDs unless application URL or content hash matches; report groups found.
- [ ] SSRF tests pass (private IP, redirect-to-internal, DNS rebinding simulation, oversize body, slow response).
- [ ] robots.txt honored for generic pages (test with a disallowed path).

### Stage 3 — Verification, scheduling, analytics, integration, production (Prompt 3)
Deliverables: link verifier, lifecycle, scheduler/workers, stats endpoints, CSV export, source health, protected crawl trigger, frontend data-layer swap, Docker, monitoring, deployment notes.
**Gate 3 (final):**
- [ ] Frontend runs against the real API with **no visual or behavioral change**; every view loads real data; no `undefined`/`NaN`/`null` strings in the UI.
- [ ] Every chart value equals a DB aggregate (agent proves with SQL vs API vs UI).
- [ ] Scheduled crawl runs twice; second run is incremental (unchanged records not duplicated; changes written to history).
- [ ] Dead-link and closed-job transitions verified with real examples.
- [ ] `docker compose up` brings up API + worker + Postgres (+ Redis) and passes the health check.
- [ ] Manual crawl endpoint rejects requests without the admin key.
- [ ] `uv run pytest` green; `audit_data.py` all PASS.

---

## 6. DATA QUALITY AUDIT (`scripts/audit_data.py`, built in Stage 1, extended later)
Exit code 1 on any FAIL. Prints counts and offending IDs.

| Check | Rule |
|---|---|
| Provenance | Every internship has `source_url`, `application_url`, `ats`, `original_job_id`, `fetched_at`, `content_hash` |
| URL validity | `https://` only; no localhost/example.com/placeholder; parseable |
| Nulls | No `""`, `0`, `"N/A"`, `"TBD"`, `"null"` used as missing |
| Money | `stipend_min <= stipend_max`; currency present iff amount present; period present iff amount present |
| Dates | `posted_at <= discovered_at <= last_verified_at <= now`; `deadline` parseable |
| Enums | `status`, `ats`, `work_mode` within allowed sets |
| Internship purity | Title/type rules satisfied; flags false positives such as "Internal", "International", "Interns" in unrelated contexts |
| Evidence | Every inferred field has an `extraction_evidence` row with `method` and `confidence` |
| Dedup | No duplicate `(ats, original_job_id)`; no duplicate `content_hash` outside a group |
| Referential | All FKs resolve; every `source_record` points to a real internship |
| Freshness | % records verified in the last 7 days (reported, not failed) |
| Registry | Every enabled source has a last successful 200 within N days |

Also report: records per ATS, per country, per domain, % with stipend stated, % with deadline stated, % verified, % unverified.

---

## 7. INTERNSHIP DEFINITION (classifier v1, conservative)
A posting is an internship only if at least one **positive signal** holds **and** no **negative signal**:
- **Positive:** title matches `\b(intern|internship|interns|trainee|apprentice|co-?op|summer analyst|research intern)\b`; or the ATS exposes employment type/commitment = intern; or the department/team/label explicitly says internship/early-careers-intern.
- **Negative:** title matches `\b(internal|international|internet|internship (coordinator|program manager|lead)|intern(ship)? mentor)\b` without a positive structured signal; senior/lead/manager/director roles; recruiter/people-ops roles about running internships.
- Ambiguous → store as `classification = "uncertain"`, do **not** publish to the API.
Log every excluded posting count with the reason per run.

---

## 8. PROGRESS LOG (`PROGRESS.md`, update after every task)
```
## <date> — <task>
- What changed (files)
- Commands run + real output (trimmed)
- Data results (counts from audit_data.py)
- Blockers / decisions
- Next step
```
Keep a **Source Registry Ledger** table: `ats | board_token | company | HTTP status | jobs seen | internships found | verified_on`.

---

## 9. SOURCE POLICY
- **Tier 1 (build first):** Greenhouse Job Board API, Lever Postings API, Ashby public job board API (respect `listedOnly`/unlisted rules), SmartRecruiters Posting API, Workable public widget/API.
- **Tier 2:** company career pages with schema.org `JobPosting` JSON-LD, then semantic HTML. Playwright only if static fetch has no content and robots/terms allow.
- **Tier 3 (later, only if officially permitted):** public feeds/government/university portals.
- **Never:** login-gated pages, LinkedIn scraping, CAPTCHA/anti-bot bypass, paid-data scraping against terms.
- Default politeness: 1–5 req/s per domain with jitter, honest `User-Agent` with contact email, exponential backoff, max retries 3, response cap (e.g. 5 MB), timeout 20 s.
- Opt-out: a `source.enabled=false` flag and a documented takedown path.

---

## 10. TARGET COVERAGE (guide, not data to fabricate)
Domains: AI/GenAI, ML, Data Engineering, Data Analytics, Backend (Python/Java), Software Engineering, Cloud/DevOps, Cybersecurity, QA/SDET, Product/Design, Business.
Priority geography: India-wide + remote; Delhi NCR (Noida, Greater Noida, Ghaziabad, Gurugram, Delhi); then global remote.
Candidate companies for the registry must be **tested live** before being kept; the agent seeds the registry from a CSV of *candidates* and keeps only those that verify.

---

## 11. FORBIDDEN
- Inserting any manually written or generated internship row.
- Changing frontend UI/UX/CSS/components/text.
- Scraping LinkedIn/Indeed/Glassdoor or bypassing protections.
- Marking anything `verified` without the Section 2 rule.
- Silent `except: pass`, swallowed errors, or fixtures leaking into production data.
- Hardcoding board tokens without live verification.
- Committing `.env`, tokens, or raw dumps with personal data.
- Skipping a gate.

---

## 12. COMMANDS CHEAT-SHEET (PowerShell, from `backend/`)
```powershell
uv sync
Copy-Item .env.example .env
uv run alembic upgrade head
uv run python scripts/verify_sources.py --candidates data/candidate_sources.csv
uv run python scripts/run_crawler.py --all-enabled
uv run python scripts/audit_data.py
uv run pytest -q
uv run ruff check . ; uv run ruff format --check .
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

---

## 13. FINAL HANDOFF CHECKLIST
- [ ] Gate 1, 2, 3 all passed with evidence in `PROGRESS.md`
- [ ] `docs/FRONTEND_CONTRACT.md` and contract tests present
- [ ] `README.md`: setup, env vars, how to add a source, how to run a crawl, how to run the audit
- [ ] `docs/ADDING_A_SOURCE.md` (adapter template + verification steps)
- [ ] Final real-data report: counts per ATS/domain/country, % verified, known limitations



opencode -s ses_dd29c3163ffe0gRFu3g113FKRE