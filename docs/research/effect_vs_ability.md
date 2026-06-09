# Effect ID vs Source Ability ID

Summary
- Packets separate `effect_id/effect_name` (the applied aura/effect) from `source_ability_id` (the originating cast ability).
- In refreshed effect packets, the trailing `source_ability_id/source_ability_name` pair is best read as refresh-trigger ability metadata, not secondary effect metadata.

Confidence: confirmed for separation; strong_hypothesis for some attribution semantics

Key findings
- `effect_id` (idx4) represents the applied effect/aura definition and is frequently reused across DOT/HOT ticks.
- `effect_name` (idx5) is the human-readable name of that effect/aura.
- `source_ability_id` (idx6) likely identifies the cast or ability that created the effect; useful for connecting displayed ability to applied aura.

Notes
- Use `effect_id` for DOT/HOT attribution and `source_ability_id` to reconstruct which cast produced the aura.
- There are cases where `effect_name` differs from the originating ability name.
- The packet-level source/target distinction still matters: effect source is the applier, effect target is the recipient.

References
- See canonical schema: `docs/schema/canonical_combat_schema.json`.
- Full historical notes in `docs/combat_schema.min.json`.
