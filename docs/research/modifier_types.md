Modifier Types

Summary

* The modifier_snapshot payload appears as a list of tuples with structure (resource_type, current_value, max_value).
* Observed modifier types currently include: 1, 2, 3, 4, 5, 6, and 7.
* Resource meanings are hero-dependent. The same numeric type can represent different mechanics on different heroes, so no global enum should be assumed from a single hero's data.

Key findings

* Type 1: primary resource bucket for mana-based heroes.
* Type 2: hero-specific class resource bucket.
* Type 3: hero-specific secondary resource telemetry.
* Type 4: Spirit resource telemetry with strong evidence across multiple heroes.
* Type 5: stack/charge style resource behavior with low integer values.
* Type 6: unresolved resource bucket.
* Type 7: stagger telemetry, with current validation tying `RESOURCE_CHANGED` packets to Aeona.

ResourceTypes (hero mapping)

General

* 7 — Stagger

Aeona (Hero ID 24)

* 1 — Mana
* 7 — Stagger

Ardeos

* 2 — Cinders

Elarion

* 2 — Focus

Helena

* 3 — Toughness

Mara

* 2 — Energy
* 3 — Combo Points (validation pending)

Meiko

* 4 — Spirit (strong hypothesis)
* Stone Shield orb count appears to be tracked through buff state rather than modifier snapshots.
* Type 4 should not be treated as a Stone Shield-specific resource.

Rime

* 2 — Anima

Sylvie

* 1 — Mana
* 3 — Butterflies (validation pending)

Tariq

* 2 — Fury

Vigour

* 1 — Mana
* 3 — Runes

Xavian

* 1 — Mana

Runtime observations

* Xavian validation confirmed that type 1 reductions precisely matched documented mana costs. Shining Halo consumed 218 mana and was immediately followed by a matching type 1 reduction.
* Spirit refund mechanics restored type 1 values for Xavian, reinforcing the interpretation of type 1 as mana for that hero.
* Type 4 snapshots have been observed behaving consistently with Spirit telemetry. Values frequently normalize around 100 and can exceed 100 when Spirit cap increases are present.
* Xavian modifier snapshots contained values such as (4,85.36,130.00), matching independently verified Spirit maximums obtained through Spirit-increasing effects.
* Type 3 values appear hero-dependent and should not be generalized globally.
* Type 5 values are usually small integers and resemble charge/stack systems.
* Type 7 values commonly range from tens of thousands to several hundred thousand and frequently serialize with max_value = -1.00.
* The current evidence suggests that modifier snapshots represent hero-specific telemetry streams rather than a globally consistent resource enum.

Example payloads

* [(3,0.00,49946.17),(4,100.00,100.00)]
* [(2,75.28,100.00),(4,46.22,100.00)]
* [(5,3.00,4.00)]
* [(7,90098.98,-1.00)]
* [(7,242099.19,-1.00)]
* [(4,85.36,130.00)]

Type 7 validation evidence

* Type 7 `RESOURCE_CHANGED` events were only observed in logs containing Aeona.
* All observed `RESOURCE_CHANGED` events using resource ID 7 were sourced by Aeona.
* Aeona’s Restore Continuity (ability ID 1973) directly modified type 7 values on affected players.
* Type 7 modifier snapshots decreased immediately following Restore Continuity casts by amounts matching associated `RESOURCE_CHANGED` events.
* Players carrying large type 7 values subsequently experienced `ABILITY_PERIODIC_DAMAGE` events from ability ID 2696 (Stagger).
* Type 7 values appear to represent accumulated deferred damage rather than a traditional spendable resource.
* Searching for type 7 `RESOURCE_CHANGED` events not sourced by Aeona returned no results:
    grep '|RESOURCE_CHANGED|' sample_logs/CombatLog.txt | grep '|7|' | grep -v '"Nuuvv"'

Current unresolved areas

* Exact semantics for resource type 6 remain unknown.
* Validation is still required for Mara combo points.
* Validation is still required for Sylvie butterflies.
* Validation is still required for Meiko’s Spirit and Stone Shield interactions.
* Further packet correlation is needed to determine whether some modifier types serialize both current and predicted values.
* Additional combat logs without Aeona are needed to determine whether type 7 is universally implemented or only serialized when Aeona mechanics are present.
* Additional Meiko combat logs are needed to determine whether Stone Shield uses type 5, buff-only tracking, or another serialization mechanism entirely.

Additional artifacts

* Extracted windows and annotated examples for siegebreaker and other Helena abilities are available under docs/examples/toughness/ and outputs/sample_windows/ for manual review.

References

* Canonical fields: docs/schema/canonical_combat_schema.json
* Original full schema: docs/combat_schema.min.json
