# Skill Taxonomy Design (Phase A, design only)

## Goal
Normalize extracted skill phrases to a stable taxonomy (ESCO-style) without polluting source-stated facts.

## Data model (proposed, additive)
- `skill_mentions` (source evidence)
  - `id`, `internship_id`, `raw_phrase`, `source_field` (title/description/skills), `evidence_text`, `extraction_method` (`extracted`/`inferred`), `confidence`, `created_at`
- `skill_taxonomy` (reference, cacheable)
  - `taxonomy` (`esco`/`internal`), `taxonomy_id`, `preferred_label`, `alt_labels`, `category`, `version`, `attribution`
- `skill_normalizations`
  - `skill_mention_id`, `taxonomy`, `taxonomy_id`, `normalized_name`, `match_method` (`exact`/`alias`/`fuzzy`/`embedding`/`manual`), `confidence`, `review_status` (`pending`/`approved`/`rejected`), `reviewed_by`, `reviewed_at`

## Rules
- Source-stated skills remain in `internships.skills`/evidence as extracted facts.
- Taxonomy matches are separate; never overwrite raw phrase.
- No auto-merge of low-confidence fuzzy matches into canonical skill filters.
- Human review required before using inferred taxonomy mappings in user-facing filters.
- All mappings carry confidence, method, and evidence.

## ESCO assessment
- ESCO provides occupations/skills taxonomy and API; use only with proper attribution and terms review before runtime dependency.
- Prefer offline/cache snapshot for deterministic behavior and rate-limit safety; store version and attribution.
- Phase A: no integration, no LLM classification. Phase B/C may add additive tables only if needed.

## Migration strategy
- Additive, reversible Alembic migration.
- Backfill by reprocessing stored raw snapshots/descriptions; never invent skills.
- Feature flag/API field can expose normalized skills separately from raw skills.
