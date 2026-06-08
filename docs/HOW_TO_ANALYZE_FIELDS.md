# How to Analyze Fields

Quick guide for contributors performing field analysis.

1. Capture reproducible logs (see PACKET_RESEARCH_WORKFLOW.md).
2. Identify non-zero / non-default values and collect contextual packets before/after.
3. Correlate with known events (casts, effects, resource changes).
4. Use visualization (plots, maps) for spatial or temporal patterns.
5. When confident, add a concise entry to `docs/research/<topic>.md` and set an explicit confidence level.
6. Add examples to `sample_logs` for automated validation.

Tip: Keep the canonical JSON minimal — long-form evidence belongs in research docs.
