# Modifier Types

Summary
- The `modifier_snapshot` payload appears as a list of tuples with structure `(resource_type, current_value, max_value)`.
- Observed resource types currently include: 1, 2, 3, 4, 5, 6, and 7.

Key findings
- Type 1: unresolved resource bucket; observed on some heroes but semantics remain unknown.
- Type 2: active class resource bucket (mana/energy/rage style resource behavior).
- Type 3: hero-specific secondary resource telemetry; observed behaving like toughness/shields on some heroes and combo-point or class-specific mechanics on others.
- Type 4: Spirit resource used for ultimate-style abilities; commonly normalized to 100.
- Type 5: stack/charge style resource behavior with low integer values.
- Type 6: unresolved resource bucket.
- Type 7: stagger-style telemetry observed on stagger-capable effects and abilities.

ResourceTypes (canonical mapping)
- `1` — Unknown / unresolved resource bucket
- `2` — Primary class resource
- `3` — Hero-specific secondary resource bucket (commonly toughness/shield telemetry, but can represent combo-point or class-specific mechanics depending on hero)
- `4` — Spirit resource
- `5` — Charges / stack-like resources
- `6` — Unknown / unresolved resource bucket
- `7` — Stagger

Runtime observations
- Type 4 Spirit snapshots are observed across cast/channel/damage packet families and frequently behave like a normalized 0-100 ultimate meter.
- Type 3 values appear hero-dependent; some heroes use it for toughness/shield-style telemetry while others use it for class-specific mechanics such as combo-point style systems.
- Type 5 values are usually small integers and resemble charge/stack systems.
- Type 7 appears tied to stagger-capable abilities/effects.
- Example payloads:
  - `[(3,0.00,49946.17),(4,100.00,100.00)]`
  - `[(2,75.28,100.00),(4,46.22,100.00)]`
  - `[(5,3.00,4.00)]`

Recent validation (scripts/research)
- Runs of `scripts/research/modifier_reset_detector.py` over `sample_logs/combatlog.txt` identified thousands of abrupt type-4 resets/spends associated with casts, channels, or effect applications.
- These resets strongly reinforce the interpretation of type 4 as Spirit/ultimate resource telemetry.
- Multiple combat log investigations support type 3 behaving as a hero-specific secondary resource bucket with differing semantics across heroes.

Current unresolved areas
- Exact semantics for resource types 1 and 6 remain unknown.
- Additional validation is still needed for heroes with non-standard resource systems.
- Type 5 may represent charges, combo points, stacks, or hero-specific counters depending on class implementation.
- Further packet correlation is needed to determine whether some resource types serialize both current and predicted values.

Additional artifacts
- Extracted windows and annotated examples for siegebreaker and other Helena abilities are available under `docs/examples/toughness/` and `outputs/sample_windows/` (use these for manual review).

How to validate
- Correlate type-4 sudden drops with nearby ability casts that conceptually spend an ultimate.
- Compare modifier snapshots immediately before and after channel/cast packets.

References
- Canonical fields: [docs/schema/canonical_combat_schema.json](docs/schema/canonical_combat_schema.json)
- Original full schema: [docs/combat_schema.min.json](docs/combat_schema.min.json)
