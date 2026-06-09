# Research validation scripts

This folder contains focused research and validation scripts used to empirically decode Fellowship combat log structures, packet semantics, combat telemetry, equipment serialization, resource systems, and progression payloads.

The scripts reuse the repository's `FellowshipLogParser` and related helpers to validate assumptions directly against captured combat logs.

## Principles

- Each script targets a specific combat-log hypothesis or serialization structure.
- Scripts produce reproducible evidence from real packet data.
- Findings remain conservative until validated across multiple logs and heroes.
- Validation notes are written into `docs/research/*.md` and promoted into canonical schema mappings only after repeated confirmation.
- Scripts support arbitrary combat logs through command-line arguments.

## Current research areas

- Resource and modifier systems
- Spirit generation/spending telemetry
- Toughness/shield telemetry
- Equipment tuple decoding
- Upgrade progression serialization
- Weapon trait and weapon ability payloads
- Talent id mapping
- Gem power aggregation
- Sparse auxiliary payload analysis
- Damage mitigation and absorb telemetry
- Combat packet field correlation

## Available scripts

- `value_distribution.py`
  - Counts and clusters observed values for a field or tuple index.

- `hp_delta_correlation.py`
  - Correlates combat packets against observed HP/toughness changes.

- `sparse_field_inspector.py`
  - Identifies rare, sparse, or sentinel-style payload fields.

- `modifier_reset_detector.py`
  - Detects abrupt resource resets/spends such as Spirit consumption events.

- `event_pair_correlation.py`
  - Computes conditional event correlations within configurable windows.

- `modifier_spend_detector.py`
  - Correlates modifier/resource drops against casts, channels, and effects.

- `modifier_generation_rate.py`
  - Estimates generation sources and rates for combat resources.

- `resource_lifecycle_tracker.py`
  - Reconstructs resource timelines and lifecycle telemetry across encounters.

- `analyze_equipment.py`
  - Extracts and compares equipment tuple structures, rarity bands, upgrade states, and modifier templates.

## Current confirmed findings

- Type 4 resources behave like Spirit/ultimate telemetry and commonly normalize to 100.
- Type 3 resources behave like toughness/shield-style defensive telemetry on multiple heroes.
- Resource IDs are not globally semantic across heroes; current validation supports hero-specific mappings, including Aeona-linked type 7 Stagger telemetry.
- `COMBATANT_INFO` contains:
  - talent id arrays
  - gem power totals
  - serialized equipment tuples
  - weapon progression / trait payloads
  - active effect payloads
- Gem power ordering is:
  - `[Red, Purple, Yellow, Green, Blue, White]`
- Equipment tuples currently appear shaped as:
  - `(item_id, item_level, rarity_id, upgrade_track_bucket, item_system_flags, current_upgrade_level, modifier_template_id, bonuses)`
- Bonus stat ids currently identified:
  - `1 = stamina`
  - `2 = strength`
  - `3 = intellect`
  - `4 = agility`
  - `10 = crit`
  - `14 = haste`
  - `15 = expertise`
  - `23 = spirit`
  - `26 = armor`

## Remaining unresolved areas

- Exact semantics for some resource types.
- Full decoding of weapon progression tuple semantics.
- Socket/enhancement template serialization.
- Auxiliary payload fields used by rare mechanics.
- Damage mitigation and absorb payload correlations.
- Hero-specific combat resource behavior.
