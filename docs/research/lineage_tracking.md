# Lineage Tracking

Summary
- Two related integer fields (named here `local_lineage_id` and `root_lineage_id`) appear repeatedly and are useful for correlating proc chains and repeated effect applications.

Confidence: strong_hypothesis

Key findings
- `local_lineage_id` (idx14): Often populated on proc-heavy abilities; correlates with immediate trigger chains.
- `root_lineage_id` (idx15): Very stable across repeated ticks and chained effects; likely represents the root originating combat action lineage.
- A separate application-level identifier appears in some variants (e.g., ability-activated idx11 in other packets) that acts as a per-application lineage token — useful for reconstructing parent-child proc graphs.

Observations & uses
- Lineage identifiers aid DOT/HOT attribution and linking modifier-type spends to triggering actions.
- Useful for rebuilding causality graphs: which cast produced which DOT tick and which spender consumed a meter.

How to validate
- Track contiguous packets sharing identical root_lineage_id across time and examine their temporal relationships.
- Use high-cardinality per-application ids together with idx14/15 to reconstruct chains.

References
- See `docs/schema/canonical_combat_schema.json` for field references.
- Deeper original notes available in `docs/combat_schema.min.json`.
