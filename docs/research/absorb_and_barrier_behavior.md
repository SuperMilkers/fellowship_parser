# Absorb and Barrier Behavior

This document will collect evidence for absorb/barrier application, expiration, and interactions with damage/heal events.

Use `scripts/research/extract_windows.py --criterion nonzero_absorb` to produce example windows under `tests/sample_windows/nonzero_absorb`.

Planned sections
- How absorbs appear in `target_absorb_or_shield` and event sequences.
- Examples and annotated packet windows.
- Guidance for schema updates and confidence.

Initial artifacts
- Extracted windows and annotated examples for Helena ability interactions (Shields Up, Shield Slam, Hold the Line, Iron Wall) are available under `docs/examples/toughness/` and `tests/sample_windows/`.
- Use `scripts/research/hp_delta_correlation.py` and `scripts/research/sparse_field_inspector.py` to correlate absorb values with observed HP deltas and to inspect sparsity.
