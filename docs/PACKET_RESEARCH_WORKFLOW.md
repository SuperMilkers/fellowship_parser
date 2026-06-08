# Packet Research Workflow

1. Acquire logs (use capture instructions, sample logs present in `sample_logs`).
2. Parse packets using the parser in this repo and inspect unstable fields.
3. Draft hypotheses in `docs/research/<topic>.md` and include concrete packet examples.
4. Validate by reproducing across multiple encounters and publish results.
5. Update `docs/schema/canonical_combat_schema.json` with `notes_ref` and the appropriate confidence level for any schema-level changes.

Capture tips
- Timestamp packets and keep surrounding context (10 packets before/after) for each sample.
- Save representative examples under `sample_logs` with filenames referencing the hypothesis.
