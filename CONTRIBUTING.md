# Contributing

Welcome thanks for contributing research and schema improvements.

Principles
- Keep machine-readable schema canonical and concise (`docs/schema/canonical_combat_schema.json`).
- Put long-form analysis and evidence in `docs/research/` and link to it from the canonical schema via `notes_ref`.
- Use confidence tags (`confirmed`, `strong_hypothesis`, `weak_hypothesis`, `unknown`).

Workflow
1. Reproduce data in `sample_logs` or add examples there.
2. Add research notes to `docs/research/<topic>.md` and reference them from the canonical JSON.
3. Update `docs/schema/*` pages for human-facing summaries.
4. Open a PR with concise changes and include tests or example logs when possible.

Naming
- Fields: use `snake_case` and `idx` indices for packet fields.
- Files: `docs/research/*` for analysis; `docs/schema/*` for reference docs.

How to add findings safely
- Avoid editing `docs/schema/canonical_combat_schema.json` with long notes; instead add `notes_ref` to a research doc.
- If unsure, add to `docs/research/unresolved_fields.md` and request review.
