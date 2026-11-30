# Extraction Quality Report (Phase A)

Generated: 2026-12-01 after Phase A baseline enhancements (`uv run python scripts/audit_data.py --sample 0`).

## Summary
- Internships (classification=internship): 76
- Uncertain: 0 (stored as internships table rows only when classified internship in current pipeline; uncertain/excluded counted during crawl runs)
- Excluded stored rows: 0
- Sources: 36 (enabled 36)
- By ATS: greenhouse 56, lever 20
- By country: unknown 64, India 1, United States 11
- Stipend stated: 0
- Deadline stated: 0
- Verified: 0 / Unverified: 76
- Freshness (verified in last 7 days): 0/76 (expected Stage 1, no link verification)

## Audit checks (all PASS)
| Check | Result | Offenders |
|---|---|---:|
| provenance | PASS | 0 |
| url_validity | PASS | 0 |
| null_markers | PASS | 0 |
| money | PASS | 0 |
| dates | PASS | 0 |
| enums | PASS | 0 |
| purity | PASS | 0 |
| evidence | PASS | 0 |
| dedup | PASS | 0 |
| registry_stale | PASS | 0 |
| missing_apply_url | PASS | 0 |
| source_record_missing_snapshot | PASS | 0 |

## Quality gaps
| Metric | Count |
|---|---:|
| missing_description | 0 |
| short_description (<120 chars) | 0 |
| missing_apply_url | 0 |
| source_record_missing_snapshot | 0 |

## Per-ATS summary
| ATS | count | missing_company | missing_title | missing_location | missing_country | missing_description | short_description | missing_apply_url | duplicate_original_ids |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| greenhouse | 56 | 0 | 0 | 0 | 44 | 0 | 0 | 0 | 0 |
| lever | 20 | 0 | 0 | 0 | 20 | 0 | 0 | 0 | 0 |

## Known gaps / risks
- Country parsing is conservative; 64 records remain unknown. No geocoding.
- Skills/experience/stipend/deadline/duration remain null by Stage 1 design.
- Link verification not implemented (Prompt/Phase C).
- Audit currently reports uncertain/excluded as stored-row counts; crawl-run reason counts remain the authoritative source for exclusion reasons.
- Raw snapshots exist for source records; ensure all future adapters preserve snapshots and evidence.

## Actions taken in Phase A
- Added text normalization module (`app/utils/text_normalization.py`) using `ftfy` for Unicode repair; raw snapshots untouched.
- Added source candidate model/service/CLI with candidate-vs-verified separation and rejection cooldown.
- Extended audit with per-ATS completeness metrics and quality-gap checks.
