# Coordinates & Facing

Summary
- Many combat packets include a triplet of floats representing world-space position and facing: `(x, y, facing_radians)` for both source and target.

Confidence: confirmed

Key findings
- Source: `source_x` (idx17), `source_y` (idx18), `source_facing` (idx19).
- Target: `target_x` (idx24), `target_y` (idx25), `target_facing` (idx26).
- Values behave like stable world-space coordinates; facing clusters around expected radian boundaries (0, π/2, π, 2π).

Practical notes
- Coordinates produce realistic distances and movement trajectories; useful for spatial analysis, encounter replay, and distance-based heuristics.
- Facing is in radians and can be discretized for directional analytics.

Validation
- Visualize packet coordinates from sample logs (see `tests/sample_logs/combatlog_sample.txt`) to confirm movement and facing patterns.

References
- Shared structure: `docs/schema/canonical_combat_schema.json` -> `position_triplet`.
