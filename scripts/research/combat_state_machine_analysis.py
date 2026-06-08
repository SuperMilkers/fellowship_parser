# tests/combat_state_machine_analysis.py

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

ACTION_EVENTS = {
    "ABILITY_CAST_START",
    "ABILITY_CAST_SUCCESS",
    "ABILITY_CAST_FAIL",
    "ABILITY_CHANNEL_START",
    "ABILITY_CHANNEL_SUCCESS",
    "ABILITY_CHANNEL_FAIL",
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


def load_catalog():
    path = ROOT / "docs" / "heroinfo.json"

    if not path.exists():
        return {}

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def build_indexes(catalog):
    abilities = {}
    effects = {}
    owners = {}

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

        raw_abilities = hero.get(
            "abilities",
            {},
        )

        if isinstance(raw_abilities, dict):
            raw_abilities = (
                raw_abilities.values()
            )

        for ab in raw_abilities:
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
                abilities[int(ab_id)] = ab_name
                owners[int(ab_id)] = hero_name

            raw_effects = ab.get(
                "effects",
                [],
            )

            if isinstance(raw_effects, dict):
                raw_effects = (
                    raw_effects.values()
                )

            for eff in raw_effects:
                if not isinstance(eff, dict):
                    continue

                eff_id = eff.get("id")
                eff_name = eff.get("name")

                if eff_id is not None:
                    effects[int(eff_id)] = eff_name

    return {
        "abilities": abilities,
        "effects": effects,
        "owners": owners,
    }


@dataclass
class StateTransition:
    timestamp: float

    entity_guid: str | None
    entity_name: str | None

    modifier_type: int

    old_value: float
    new_value: float
    delta: float

    event_name: str

    ability_id: Any
    ability_name: str | None

    effect_id: Any
    effect_name: str | None

    local_lineage_id: Any
    root_lineage_id: Any


class CombatStateMachineAnalyzer:
    def __init__(
        self,
        logfile: str,
        output: str | None = None,
        causal_window: float = 0.05,
    ):
        self.logfile = logfile

        default_output = Path(
            "outputs/combat_state_machine_report.txt"
        )

        default_output.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.output = str(
            Path(output)
            if output
            else default_output
        )

        self.causal_window = causal_window

        self.catalog = load_catalog()
        self.indexes = build_indexes(
            self.catalog
        )

        self.total_events = 0
        self.combat_events = 0
        self.action_events = 0

        self.last_modifier_values = {}

        self.transitions: list[
            StateTransition
        ] = []

        self.recent_actions = deque(
            maxlen=5000
        )

        self.modifier_transition_ordering = (
            defaultdict(Counter)
        )

        self.modifier_pair_sequences = (
            defaultdict(Counter)
        )

        self.modifier_trigger_correlations = (
            defaultdict(Counter)
        )

        self.lineage_propagation = Counter()

        self.root_lineage_forks = Counter()

        self.lineage_preservation = Counter()

        self.lineage_reset_patterns = (
            Counter()
        )

        self.periodic_correlations = (
            defaultdict(Counter)
        )

        self.damage_correlations = (
            defaultdict(Counter)
        )

        self.heal_correlations = (
            defaultdict(Counter)
        )

        self.cast_phase_correlations = (
            defaultdict(Counter)
        )

        self.transition_timing = (
            defaultdict(list)
        )

        self.builder_patterns = (
            defaultdict(Counter)
        )

        self.spender_patterns = (
            defaultdict(Counter)
        )

        self.charge_patterns = (
            defaultdict(Counter)
        )

        self.causal_chains = Counter()

        self.simultaneous_transitions = (
            defaultdict(Counter)
        )

    def resolve_ability(self, ability_id):
        if ability_id is None:
            return None

        try:
            return self.indexes[
                "abilities"
            ].get(int(ability_id))

        except Exception:
            return None

    def resolve_effect(self, effect_id):
        if effect_id is None:
            return None

        try:
            return self.indexes[
                "effects"
            ].get(int(effect_id))

        except Exception:
            return None

    def process_event(self, event):
        self.total_events += 1

        event_name = safe_get(
            event,
            "event_name",
            "UNKNOWN",
        )

        timestamp = extract_timestamp(
            event
        )

        if event_name in ACTION_EVENTS:
            self.action_events += 1

            self.recent_actions.append(
                {
                    "timestamp": timestamp,
                    "event_name": event_name,
                    "ability_id": safe_get(
                        event,
                        "ability_id",
                    ),
                    "ability_name": self.resolve_ability(
                        safe_get(
                            event,
                            "ability_id",
                        )
                    ),
                    "source_guid": safe_get(
                        event,
                        "source_guid",
                    ),
                    "source_name": safe_get(
                        event,
                        "source_name",
                    ),
                    "local_lineage_id": safe_get(
                        event,
                        "local_lineage_id",
                    ),
                    "root_lineage_id": safe_get(
                        event,
                        "root_lineage_id",
                    ),
                }
            )

        if event_name not in COMBAT_EVENTS:
            return

        self.combat_events += 1

        source_guid = safe_get(
            event,
            "source_guid",
        )

        source_name = safe_get(
            event,
            "source_name",
        )

        ability_id = safe_get(
            event,
            "ability_id",
        )

        ability_name = (
            self.resolve_ability(
                ability_id
            )
        )

        effect_id = safe_get(
            event,
            "effect_id",
        )

        effect_name = (
            self.resolve_effect(
                effect_id
            )
        )

        local_lineage_id = safe_get(
            event,
            "local_lineage_id",
        )

        root_lineage_id = safe_get(
            event,
            "root_lineage_id",
        )

        modifiers = (
            safe_get(
                event,
                "source_modifier_snapshot",
            )
            or []
        )

        parsed = []

        for mod in modifiers:
            mod_type = safe_get(
                mod,
                "modifier_type",
            )

            mod_value = safe_get(
                mod,
                "value",
            )

            if mod_type is None:
                continue

            try:
                mod_type = int(mod_type)
                mod_value = float(
                    mod_value
                )
            except Exception:
                continue

            parsed.append(
                (
                    mod_type,
                    mod_value,
                )
            )

        for mod_type, mod_value in parsed:
            key = (
                source_guid,
                mod_type,
            )

            prev = (
                self.last_modifier_values.get(
                    key
                )
            )

            if prev is not None:
                delta = (
                    mod_value - prev
                )

                transition = (
                    StateTransition(
                        timestamp=timestamp,
                        entity_guid=source_guid,
                        entity_name=source_name,
                        modifier_type=mod_type,
                        old_value=prev,
                        new_value=mod_value,
                        delta=delta,
                        event_name=event_name,
                        ability_id=ability_id,
                        ability_name=ability_name,
                        effect_id=effect_id,
                        effect_name=effect_name,
                        local_lineage_id=local_lineage_id,
                        root_lineage_id=root_lineage_id,
                    )
                )

                self.transitions.append(
                    transition
                )

                self.process_transition(
                    transition
                )

            self.last_modifier_values[
                key
            ] = mod_value

        modifier_types = sorted(
            x[0]
            for x in parsed
        )

        for a in modifier_types:
            for b in modifier_types:
                if a == b:
                    continue

                self.simultaneous_transitions[
                    a
                ][b] += 1

    def process_transition(
        self,
        t: StateTransition,
    ):
        if t.delta > 0:
            self.builder_patterns[
                t.modifier_type
            ][
                (
                    t.ability_id,
                    t.ability_name,
                )
            ] += 1

        elif t.delta < 0:
            self.spender_patterns[
                t.modifier_type
            ][
                (
                    t.ability_id,
                    t.ability_name,
                )
            ] += 1

        if (
            0 <= t.new_value <= 5
            and t.old_value <= 5
        ):
            self.charge_patterns[
                t.modifier_type
            ][
                (
                    t.ability_id,
                    t.ability_name,
                )
            ] += 1

        if (
            t.local_lineage_id
            != t.root_lineage_id
        ):
            self.lineage_propagation[
                t.modifier_type
            ] += 1

        if (
            t.local_lineage_id == 0
            and t.root_lineage_id
            not in (0, None)
        ):
            self.root_lineage_forks[
                t.modifier_type
            ] += 1

        if (
            t.local_lineage_id
            == t.root_lineage_id
        ):
            self.lineage_preservation[
                t.modifier_type
            ] += 1

        if (
            t.old_value >= 90
            and t.new_value <= 10
        ):
            self.lineage_reset_patterns[
                (
                    t.modifier_type,
                    t.local_lineage_id,
                    t.root_lineage_id,
                )
            ] += 1

        if (
            "PERIODIC"
            in t.event_name
        ):
            self.periodic_correlations[
                t.modifier_type
            ][
                (
                    t.effect_id,
                    t.effect_name,
                )
            ] += 1

        elif (
            "HEAL"
            in t.event_name
        ):
            self.heal_correlations[
                t.modifier_type
            ][
                (
                    t.effect_id,
                    t.effect_name,
                )
            ] += 1

        else:
            self.damage_correlations[
                t.modifier_type
            ][
                (
                    t.effect_id,
                    t.effect_name,
                )
            ] += 1

        self.find_causal_actions(t)

    def find_causal_actions(
        self,
        t: StateTransition,
    ):
        for action in reversed(
            self.recent_actions
        ):
            dt = (
                t.timestamp
                - action["timestamp"]
            )

            if dt < 0:
                continue

            if dt > self.causal_window:
                break

            if (
                action["source_guid"]
                != t.entity_guid
            ):
                continue

            self.cast_phase_correlations[
                t.modifier_type
            ][
                action["event_name"]
            ] += 1

            self.transition_timing[
                (
                    t.modifier_type,
                    action["event_name"],
                )
            ].append(dt)

            chain = (
                f"type{t.modifier_type}"
                f" <- "
                f"{action['event_name']}"
            )

            self.causal_chains[
                chain
            ] += 1

            self.modifier_trigger_correlations[
                t.modifier_type
            ][
                (
                    action["ability_id"],
                    action["ability_name"],
                    action["event_name"],
                )
            ] += 1

            break

    def build_hypotheses(self):
        lines = []

        for mod_type in sorted(
            self.cast_phase_correlations.keys()
        ):
            phases = (
                self.cast_phase_correlations[
                    mod_type
                ]
            )

            dominant = (
                phases.most_common(1)
            )

            if not dominant:
                continue

            phase, count = dominant[0]

            hypotheses = []

            if (
                phase
                == "ABILITY_CAST_START"
            ):
                hypotheses.append(
                    "pre-cast resource mutation"
                )

            elif (
                phase
                == "ABILITY_CAST_SUCCESS"
            ):
                hypotheses.append(
                    "cast-resolution spend"
                )

            elif (
                phase
                == "ABILITY_CHANNEL_START"
            ):
                hypotheses.append(
                    "channel activation spend"
                )

            if (
                self.lineage_propagation[
                    mod_type
                ]
                > 1000
            ):
                hypotheses.append(
                    "high lineage propagation"
                )

            if (
                self.root_lineage_forks[
                    mod_type
                ]
                > 500
            ):
                hypotheses.append(
                    "proc-chain capable"
                )

            if (
                self.lineage_preservation[
                    mod_type
                ]
                > self.lineage_propagation[
                    mod_type
                ]
            ):
                hypotheses.append(
                    "stable lineage state"
                )

            if (
                len(
                    self.charge_patterns[
                        mod_type
                    ]
                )
                > 25
            ):
                hypotheses.append(
                    "charge/stack behavior"
                )

            lines.append(
                f"type {mod_type}: "
                + ", ".join(
                    hypotheses
                )
            )

        return lines

    def write_report(self):
        lines = []

        lines.append(
            "=" * REPORT_WIDTH
        )

        lines.append(
            "COMBAT STATE MACHINE ANALYSIS"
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
            f"Action events: {self.action_events}"
        )

        lines.append(
            f"Transitions: {len(self.transitions)}"
        )

        lines.append("")

        lines.append(
            "CAST PHASE CORRELATIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.cast_phase_correlations.keys()
        ):
            lines.append(
                f"type {mod_type}"
            )

            for (
                phase,
                count,
            ) in self.cast_phase_correlations[
                mod_type
            ].most_common(10):

                lines.append(
                    f"  {count:>8} "
                    f"{phase}"
                )

            lines.append("")

        lines.append(
            "TRIGGER ABILITY CORRELATIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.modifier_trigger_correlations.keys()
        ):
            lines.append(
                f"type {mod_type}"
            )

            for (
                item,
                count,
            ) in self.modifier_trigger_correlations[
                mod_type
            ].most_common(15):

                lines.append(
                    f"  {count:>8} "
                    f"{item}"
                )

            lines.append("")

        lines.append(
            "LINEAGE PROPAGATION"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.lineage_propagation.keys()
        ):
            lines.append(
                f"type {mod_type}: "
                f"{self.lineage_propagation[mod_type]}"
            )

        lines.append("")

        lines.append(
            "ROOT LINEAGE FORKS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.root_lineage_forks.keys()
        ):
            lines.append(
                f"type {mod_type}: "
                f"{self.root_lineage_forks[mod_type]}"
            )

        lines.append("")

        lines.append(
            "LINEAGE PRESERVATION"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.lineage_preservation.keys()
        ):
            lines.append(
                f"type {mod_type}: "
                f"{self.lineage_preservation[mod_type]}"
            )

        lines.append("")

        lines.append(
            "BUILDER PATTERNS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.builder_patterns.keys()
        ):
            lines.append(
                f"type {mod_type}"
            )

            for (
                item,
                count,
            ) in self.builder_patterns[
                mod_type
            ].most_common(15):

                lines.append(
                    f"  {count:>8} "
                    f"{item}"
                )

            lines.append("")

        lines.append(
            "SPENDER PATTERNS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.spender_patterns.keys()
        ):
            lines.append(
                f"type {mod_type}"
            )

            for (
                item,
                count,
            ) in self.spender_patterns[
                mod_type
            ].most_common(15):

                lines.append(
                    f"  {count:>8} "
                    f"{item}"
                )

            lines.append("")

        lines.append(
            "CHARGE-LIKE PATTERNS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.charge_patterns.keys()
        ):
            lines.append(
                f"type {mod_type}"
            )

            for (
                item,
                count,
            ) in self.charge_patterns[
                mod_type
            ].most_common(15):

                lines.append(
                    f"  {count:>8} "
                    f"{item}"
                )

            lines.append("")

        lines.append(
            "PERIODIC CORRELATIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.periodic_correlations.keys()
        ):
            lines.append(
                f"type {mod_type}"
            )

            for (
                item,
                count,
            ) in self.periodic_correlations[
                mod_type
            ].most_common(10):

                lines.append(
                    f"  {count:>8} "
                    f"{item}"
                )

            lines.append("")

        lines.append(
            "SIMULTANEOUS MODIFIER TRANSITIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for mod_type in sorted(
            self.simultaneous_transitions.keys()
        ):
            lines.append(
                f"type {mod_type}"
            )

            for (
                other,
                count,
            ) in self.simultaneous_transitions[
                mod_type
            ].most_common(10):

                lines.append(
                    f"  paired with type {other}: "
                    f"{count}"
                )

            lines.append("")

        lines.append(
            "CAUSAL CHAINS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            chain,
            count,
        ) in self.causal_chains.most_common(
            50
        ):
            lines.append(
                f"{count:>8}  {chain}"
            )

        lines.append("")

        lines.append(
            "AUTOMATIC STATE MACHINE HYPOTHESES"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        lines.extend(
            self.build_hypotheses()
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

    ap.add_argument(
        "--causal-window",
        type=float,
        default=0.05,
    )

    args = ap.parse_args()

    analyzer = (
        CombatStateMachineAnalyzer(
            logfile=args.logfile,
            output=args.output,
            causal_window=args.causal_window,
        )
    )

    analyzer.run()


if __name__ == "__main__":
    main()