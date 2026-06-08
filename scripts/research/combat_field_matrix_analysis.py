# tests/combat_field_matrix_analysis.py

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fellowship_parser.parser import FellowshipLogParser


REPORT_WIDTH = 120

COMBAT_EVENTS = {
    "ABILITY_DAMAGE",
    "ABILITY_HEAL",
    "ABILITY_PERIODIC_DAMAGE",
    "ABILITY_PERIODIC_HEAL",
    "SWING_DAMAGE",
    "ABILITY_LIFESTEAL_HEAL",
    "EVENT_INVALID",
}


def safe_get(obj: Any, key: str, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)

    return getattr(obj, key, default)


def extract_timestamp(event):
    value = (
        safe_get(event, "time")
        or safe_get(event, "timestamp")
        or safe_get(event, "ts")
        or 0.0
    )

    try:
        if hasattr(value, "timestamp"):
            return float(value.timestamp())

        return float(value)

    except Exception:
        return 0.0


def load_hero_catalog():
    path = ROOT / "docs" / "heroinfo.json"

    if not path.exists():
        return {}

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_indexes(catalog):
    ability_names = {}
    effect_names = {}
    ability_owner = {}

    heroes = catalog.get("heroes", {})

    if isinstance(heroes, dict):
        hero_iter = heroes.values()
    else:
        hero_iter = heroes

    for hero in hero_iter:
        if not isinstance(hero, dict):
            continue

        hero_name = (
            hero.get("hero_name")
            or hero.get("name")
        )

        abilities = hero.get("abilities", {})

        if isinstance(abilities, dict):
            ability_iter = abilities.values()
        else:
            ability_iter = abilities

        for ab in ability_iter:
            if not isinstance(ab, dict):
                continue

            ab_id = (
                ab.get("id")
                or ab.get("ability_id")
            )

            ab_name = (
                ab.get("name")
                or ab.get("ability_name")
            )

            if ab_id is not None:
                ability_names[int(ab_id)] = ab_name
                ability_owner[int(ab_id)] = hero_name

            effects = ab.get("effects", [])

            if isinstance(effects, dict):
                effects = effects.values()

            for eff in effects:
                if not isinstance(eff, dict):
                    continue

                eff_id = eff.get("id")
                eff_name = eff.get("name")

                if eff_id is not None:
                    effect_names[int(eff_id)] = eff_name

    return {
        "ability_names": ability_names,
        "effect_names": effect_names,
        "ability_owner": ability_owner,
    }


@dataclass
class ModifierTransition:
    modifier_type: int
    old_value: float
    new_value: float
    delta: float

    timestamp: float

    event_name: str

    ability_id: Any
    ability_name: str | None

    effect_id: Any
    effect_name: str | None

    source_ability_id: Any

    local_lineage_id: Any
    root_lineage_id: Any

    entity_guid: str | None
    entity_name: str | None


class CombatFieldMatrixAnalyzer:
    def __init__(
        self,
        logfile: str,
        output: str | None = None,
    ):
        self.logfile = logfile

        default_output = Path("outputs/combat_field_matrix_report.txt")
        default_output.parent.mkdir(parents=True, exist_ok=True)
        self.output = str(Path(output) if output else default_output)

        self.catalog = load_hero_catalog()
        self.indexes = build_indexes(self.catalog)

        self.total_events = 0
        self.combat_events = 0

        self.last_modifier_values = {}

        self.transitions: list[ModifierTransition] = []

        self.modifier_ranges = defaultdict(list)
        self.modifier_deltas = defaultdict(list)

        self.modifier_event_correlations = defaultdict(Counter)
        self.modifier_ability_correlations = defaultdict(Counter)
        self.modifier_effect_correlations = defaultdict(Counter)

        self.modifier_lineage_correlations = defaultdict(Counter)

        self.modifier_increment_counter = Counter()
        self.modifier_decrement_counter = Counter()
        self.modifier_reset_counter = Counter()

        self.field_entropy = {}
        self.field_stability = {}

        self.bounded_ranges = {}

        self.pairwise_modifier_correlation = defaultdict(Counter)

        self.auxiliary_payloads = Counter()
        self.unknown_ints = Counter()

        self.lineage_change_patterns = Counter()

    def resolve_ability(self, ability_id):
        if ability_id is None:
            return None

        try:
            return self.indexes["ability_names"].get(
                int(ability_id)
            )
        except Exception:
            return None

    def resolve_effect(self, effect_id):
        if effect_id is None:
            return None

        try:
            return self.indexes["effect_names"].get(
                int(effect_id)
            )
        except Exception:
            return None

    def process_event(self, event):
        self.total_events += 1

        event_name = safe_get(
            event,
            "event_name",
            "UNKNOWN",
        )

        if event_name not in COMBAT_EVENTS:
            return

        self.combat_events += 1

        timestamp = extract_timestamp(event)

        source_guid = safe_get(event, "source_guid")
        source_name = safe_get(event, "source_name")

        effect_id = safe_get(event, "effect_id")
        effect_name = self.resolve_effect(effect_id)

        ability_id = safe_get(event, "ability_id")
        ability_name = self.resolve_ability(ability_id)

        source_ability_id = safe_get(
            event,
            "source_ability_id",
        )

        local_lineage_id = safe_get(
            event,
            "local_lineage_id",
        )

        root_lineage_id = safe_get(
            event,
            "root_lineage_id",
        )

        unknown_int = safe_get(event, "unknown_int")

        if unknown_int is not None:
            self.unknown_ints[unknown_int] += 1

        aux_payload = safe_get(
            event,
            "auxiliary_damage_payload",
        )

        if aux_payload is not None:
            self.auxiliary_payloads[aux_payload] += 1

        modifiers = (
            safe_get(event, "source_modifier_snapshot")
            or []
        )

        parsed_modifiers = []

        for mod in modifiers:
            mod_type = (
                safe_get(mod, "modifier_type")
            )

            mod_value = (
                safe_get(mod, "value")
            )

            if mod_type is None:
                continue

            try:
                mod_type = int(mod_type)
                mod_value = float(mod_value)
            except Exception:
                continue

            parsed_modifiers.append(
                (mod_type, mod_value)
            )

            self.modifier_ranges[
                mod_type
            ].append(mod_value)

        for mod_type, mod_value in parsed_modifiers:
            key = (
                source_guid,
                mod_type,
            )

            prev = self.last_modifier_values.get(key)

            if prev is not None:
                delta = mod_value - prev

                transition = ModifierTransition(
                    modifier_type=mod_type,
                    old_value=prev,
                    new_value=mod_value,
                    delta=delta,
                    timestamp=timestamp,
                    event_name=event_name,
                    ability_id=ability_id,
                    ability_name=ability_name,
                    effect_id=effect_id,
                    effect_name=effect_name,
                    source_ability_id=source_ability_id,
                    local_lineage_id=local_lineage_id,
                    root_lineage_id=root_lineage_id,
                    entity_guid=source_guid,
                    entity_name=source_name,
                )

                self.transitions.append(
                    transition
                )

                self.modifier_deltas[
                    mod_type
                ].append(delta)

                self.modifier_event_correlations[
                    mod_type
                ][event_name] += 1

                self.modifier_ability_correlations[
                    mod_type
                ][
                    (
                        ability_id,
                        ability_name,
                    )
                ] += 1

                self.modifier_effect_correlations[
                    mod_type
                ][
                    (
                        effect_id,
                        effect_name,
                    )
                ] += 1

                self.modifier_lineage_correlations[
                    mod_type
                ][
                    (
                        local_lineage_id,
                        root_lineage_id,
                    )
                ] += 1

                if delta > 0:
                    self.modifier_increment_counter[
                        mod_type
                    ] += 1

                elif delta < 0:
                    self.modifier_decrement_counter[
                        mod_type
                    ] += 1

                if (
                    prev >= 90
                    and mod_value <= 10
                ):
                    self.modifier_reset_counter[
                        mod_type
                    ] += 1

            self.last_modifier_values[
                key
            ] = mod_value

        modifier_types = sorted(
            x[0]
            for x in parsed_modifiers
        )

        for a in modifier_types:
            for b in modifier_types:
                if a == b:
                    continue

                self.pairwise_modifier_correlation[
                    a
                ][b] += 1

        if (
            local_lineage_id is not None
            and root_lineage_id is not None
        ):
            if (
                local_lineage_id
                != root_lineage_id
            ):
                self.lineage_change_patterns[
                    (
                        local_lineage_id,
                        root_lineage_id,
                    )
                ] += 1

    def compute_statistics(self):
        for mod_type, values in (
            self.modifier_ranges.items()
        ):
            if not values:
                continue

            unique_values = len(
                set(round(v, 2) for v in values)
            )

            total = len(values)

            entropy = (
                math.log2(unique_values)
                if unique_values > 0
                else 0
            )

            self.field_entropy[
                mod_type
            ] = entropy

            if total > 1:
                try:
                    stdev = statistics.stdev(
                        values
                    )

                    self.field_stability[
                        mod_type
                    ] = stdev

                except Exception:
                    self.field_stability[
                        mod_type
                    ] = 0

            self.bounded_ranges[
                mod_type
            ] = (
                min(values),
                max(values),
            )

    def generate_hypotheses(self):
        lines = []

        for mod_type in sorted(
            self.modifier_ranges.keys()
        ):
            minv, maxv = self.bounded_ranges.get(
                mod_type,
                (0, 0),
            )

            entropy = self.field_entropy.get(
                mod_type,
                0,
            )

            resets = self.modifier_reset_counter.get(
                mod_type,
                0,
            )

            increments = (
                self.modifier_increment_counter.get(
                    mod_type,
                    0,
                )
            )

            decrements = (
                self.modifier_decrement_counter.get(
                    mod_type,
                    0,
                )
            )

            hypothesis = []

            if maxv <= 5:
                hypothesis.append(
                    "charge-like"
                )

            if resets > 25:
                hypothesis.append(
                    "spender-resource"
                )

            if increments > decrements * 2:
                hypothesis.append(
                    "builder-like"
                )

            if decrements > increments * 2:
                hypothesis.append(
                    "consumption-like"
                )

            if entropy < 3:
                hypothesis.append(
                    "low-entropy-state"
                )

            if not hypothesis:
                hypothesis.append(
                    "unknown-stateful-field"
                )

            lines.append(
                f"type {mod_type}: "
                + ", ".join(hypothesis)
            )

        return lines

    def write_report(self):
        self.compute_statistics()

        lines = []

        lines.append(
            "=" * REPORT_WIDTH
        )

        lines.append(
            "COMBAT FIELD MATRIX ANALYSIS"
        )

        lines.append(
            "=" * REPORT_WIDTH
        )

        lines.append("")

        lines.append(
            f"Logfile: {self.logfile}"
        )

        lines.append(
            f"Total events: {self.total_events}"
        )

        lines.append(
            f"Combat events: {self.combat_events}"
        )

        lines.append(
            f"Modifier transitions: {len(self.transitions)}"
        )

        lines.append("")

        lines.append(
            "MODIFIER RANGES"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.bounded_ranges.keys()
        ):
            minv, maxv = self.bounded_ranges[
                mod_type
            ]

            lines.append(
                f"type {mod_type}: "
                f"min={minv:.2f} "
                f"max={maxv:.2f}"
            )

        lines.append("")

        lines.append(
            "MODIFIER ENTROPY"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type, entropy in sorted(
            self.field_entropy.items()
        ):
            lines.append(
                f"type {mod_type}: "
                f"{entropy:.4f}"
            )

        lines.append("")

        lines.append(
            "RESET SIGNATURES"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type, count in (
            self.modifier_reset_counter.most_common()
        ):
            lines.append(
                f"type {mod_type}: "
                f"{count}"
            )

        lines.append("")

        lines.append(
            "MODIFIER EVENT CORRELATIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.modifier_event_correlations.keys()
        ):
            lines.append(
                f"type {mod_type}"
            )

            for (
                event_name,
                count,
            ) in self.modifier_event_correlations[
                mod_type
            ].most_common(10):

                lines.append(
                    f"  {count:>8} "
                    f"{event_name}"
                )

            lines.append("")

        lines.append(
            "MODIFIER ABILITY CORRELATIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.modifier_ability_correlations.keys()
        ):
            lines.append(
                f"type {mod_type}"
            )

            for (
                item,
                count,
            ) in self.modifier_ability_correlations[
                mod_type
            ].most_common(15):

                lines.append(
                    f"  {count:>8} "
                    f"{item}"
                )

            lines.append("")

        lines.append(
            "PAIRWISE MODIFIER CORRELATIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.pairwise_modifier_correlation.keys()
        ):
            lines.append(
                f"type {mod_type}"
            )

            for (
                other,
                count,
            ) in self.pairwise_modifier_correlation[
                mod_type
            ].most_common(10):

                lines.append(
                    f"  paired with type {other}: "
                    f"{count}"
                )

            lines.append("")

        lines.append(
            "UNKNOWN INT DISTRIBUTION"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for value, count in (
            self.unknown_ints.most_common(50)
        ):
            lines.append(
                f"{count:>8}  {value}"
            )

        lines.append("")

        lines.append(
            "AUXILIARY PAYLOAD DISTRIBUTION"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for value, count in (
            self.auxiliary_payloads.most_common(50)
        ):
            lines.append(
                f"{count:>8}  {value}"
            )

        lines.append("")

        lines.append(
            "LINEAGE CHANGE PATTERNS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for item, count in (
            self.lineage_change_patterns.most_common(50)
        ):
            lines.append(
                f"{count:>8}  {item}"
            )

        lines.append("")

        lines.append(
            "AUTOMATIC HYPOTHESES"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        lines.extend(
            self.generate_hypotheses()
        )

        Path(self.output).write_text(
            "\n".join(lines),
            encoding="utf-8",
        )

        print(
            f"Report written to: {self.output}"
        )

    def run(self):
        parser = FellowshipLogParser()

        for event in parser.parse_file(
            self.logfile
        ):
            self.process_event(event)

        self.write_report()


def main():
    ap = argparse.ArgumentParser()

    ap.add_argument(
        "logfile",
        nargs="?",
        default="sample_logs/combatlog.txt",
    )

    ap.add_argument(
        "--output",
    )

    args = ap.parse_args()

    analyzer = CombatFieldMatrixAnalyzer(
        logfile=args.logfile,
        output=args.output,
    )

    analyzer.run()


if __name__ == "__main__":
    main()