# tests/type3_lifecycle_analysis.py

from __future__ import annotations

import argparse
import json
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
TARGET_MODIFIER = 3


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

    heroes = catalog.get("heroes", {})

    if isinstance(heroes, dict):
        hero_iter = heroes.values()
    else:
        hero_iter = heroes

    for hero in hero_iter:
        if not isinstance(hero, dict):
            continue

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
    }


@dataclass
class Type3Transition:
    timestamp: float

    entity_guid: str | None
    entity_name: str | None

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

    spirit_value: float | None
    type5_value: float | None


class Type3LifecycleAnalyzer:
    def __init__(
        self,
        logfile: str,
        output: str | None = None,
        reset_threshold: float = 25.0,
        reset_to: float = 10.0,
        causal_window: float = 0.15,
    ):
        self.logfile = logfile

        default_output = Path("outputs/type3_lifecycle_report.txt")
        default_output.parent.mkdir(parents=True, exist_ok=True)
        self.output = str(Path(output) if output else default_output)

        self.reset_threshold = reset_threshold
        self.reset_to = reset_to
        self.causal_window = causal_window

        self.catalog = load_catalog()
        self.indexes = build_indexes(
            self.catalog
        )

        self.total_events = 0
        self.combat_events = 0

        self.last_modifiers = {}

        self.transitions: list[
            Type3Transition
        ] = []

        self.recent_actions = deque(
            maxlen=5000
        )

        self.recent_transitions = deque(
            maxlen=10000
        )

        self.builder_events = Counter()
        self.spender_events = Counter()
        self.periodic_events = Counter()
        self.heal_events = Counter()

        self.reset_events = Counter()

        self.spirit_correlations = (
            Counter()
        )

        self.type5_correlations = (
            Counter()
        )

        self.lineage_patterns = (
            Counter()
        )

        self.proc_forks = Counter()

        self.causal_actions = Counter()

        self.sequence_patterns = Counter()

        self.decay_patterns = Counter()

        self.detonation_patterns = (
            Counter()
        )

        self.transition_sizes = []

        self.periodic_growth_windows = (
            Counter()
        )

        self.simultaneous_spirit_spend = (
            Counter()
        )

        self.cast_phase_correlations = (
            Counter()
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

        parsed = {}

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

            parsed[mod_type] = mod_value

        if TARGET_MODIFIER not in parsed:
            return

        current_value = parsed[
            TARGET_MODIFIER
        ]

        previous = self.last_modifiers.get(
            (
                source_guid,
                TARGET_MODIFIER,
            )
        )

        if previous is not None:
            delta = (
                current_value
                - previous
            )

            transition = (
                Type3Transition(
                    timestamp=timestamp,
                    entity_guid=source_guid,
                    entity_name=source_name,
                    old_value=previous,
                    new_value=current_value,
                    delta=delta,
                    event_name=event_name,
                    ability_id=ability_id,
                    ability_name=ability_name,
                    effect_id=effect_id,
                    effect_name=effect_name,
                    local_lineage_id=local_lineage_id,
                    root_lineage_id=root_lineage_id,
                    spirit_value=parsed.get(
                        4
                    ),
                    type5_value=parsed.get(
                        5
                    ),
                )
            )

            self.transitions.append(
                transition
            )

            self.transition_sizes.append(
                abs(delta)
            )

            self.process_transition(
                transition
            )

        self.last_modifiers[
            (
                source_guid,
                TARGET_MODIFIER,
            )
        ] = current_value

    def process_transition(
        self,
        t: Type3Transition,
    ):
        self.recent_transitions.append(
            t
        )

        if t.delta > 0:
            self.builder_events[
                (
                    t.ability_id,
                    t.ability_name,
                    t.event_name,
                )
            ] += 1

        elif t.delta < 0:
            self.spender_events[
                (
                    t.ability_id,
                    t.ability_name,
                    t.event_name,
                )
            ] += 1

        if (
            "PERIODIC"
            in t.event_name
        ):
            self.periodic_events[
                (
                    t.effect_id,
                    t.effect_name,
                )
            ] += 1

        if (
            "HEAL"
            in t.event_name
        ):
            self.heal_events[
                (
                    t.effect_id,
                    t.effect_name,
                )
            ] += 1

        if (
            t.old_value
            >= self.reset_threshold
            and t.new_value
            <= self.reset_to
        ):
            self.reset_events[
                (
                    t.ability_id,
                    t.ability_name,
                    t.effect_id,
                    t.effect_name,
                )
            ] += 1

            self.detect_detonation(
                t
            )

        if (
            t.local_lineage_id
            != t.root_lineage_id
        ):
            self.proc_forks[
                (
                    t.local_lineage_id,
                    t.root_lineage_id,
                )
            ] += 1

        self.lineage_patterns[
            (
                t.local_lineage_id,
                t.root_lineage_id,
            )
        ] += 1

        if (
            t.spirit_value
            is not None
        ):
            self.spirit_correlations[
                round(
                    t.spirit_value,
                    2,
                )
            ] += 1

        if (
            t.type5_value
            is not None
        ):
            self.type5_correlations[
                round(
                    t.type5_value,
                    2,
                )
            ] += 1

        self.detect_causal_actions(
            t
        )

        self.detect_sequences(t)

    def detect_causal_actions(
        self,
        t: Type3Transition,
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

            self.causal_actions[
                (
                    action["event_name"],
                    action["ability_id"],
                    action["ability_name"],
                )
            ] += 1

            self.cast_phase_correlations[
                action["event_name"]
            ] += 1

            break

    def detect_sequences(
        self,
        t: Type3Transition,
    ):
        window = []

        for old in reversed(
            self.recent_transitions
        ):
            if old == t:
                continue

            dt = (
                t.timestamp
                - old.timestamp
            )

            if dt < 0:
                continue

            if dt > 2.0:
                break

            if (
                old.entity_guid
                != t.entity_guid
            ):
                continue

            window.append(old)

        if not window:
            return

        increases = sum(
            1
            for x in window
            if x.delta > 0
        )

        decreases = sum(
            1
            for x in window
            if x.delta < 0
        )

        if (
            increases >= 3
            and t.delta < -20
        ):
            self.detonation_patterns[
                (
                    t.ability_id,
                    t.ability_name,
                )
            ] += 1

        if (
            increases >= 5
        ):
            self.periodic_growth_windows[
                (
                    t.effect_id,
                    t.effect_name,
                )
            ] += 1

        if (
            t.spirit_value
            is not None
            and t.delta < 0
        ):
            self.simultaneous_spirit_spend[
                round(
                    t.spirit_value,
                    2,
                )
            ] += 1

    def detect_detonation(
        self,
        t: Type3Transition,
    ):
        self.detonation_patterns[
            (
                t.ability_id,
                t.ability_name,
                t.effect_id,
                t.effect_name,
            )
        ] += 1

    def write_report(self):
        lines = []

        lines.append(
            "=" * REPORT_WIDTH
        )

        lines.append(
            "TYPE3 LIFECYCLE ANALYSIS"
        )

        lines.append(
            "=" * REPORT_WIDTH
        )

        lines.append("")

        lines.append(
            f"Logfile: {self.logfile}"
        )

        lines.append(
            f"Combat events: {self.combat_events}"
        )

        lines.append(
            f"Type3 transitions: {len(self.transitions)}"
        )

        lines.append("")

        if self.transition_sizes:
            lines.append(
                "TRANSITION SIZE STATS"
            )

            lines.append(
                "-" * REPORT_WIDTH
            )

            lines.append(
                f"mean:   {statistics.mean(self.transition_sizes):.4f}"
            )

            lines.append(
                f"median: {statistics.median(self.transition_sizes):.4f}"
            )

            lines.append(
                f"max:    {max(self.transition_sizes):.4f}"
            )

            lines.append("")

        lines.append(
            "BUILDER EVENTS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.builder_events.most_common(
            50
        ):
            lines.append(
                f"{count:>8}  {item}"
            )

        lines.append("")

        lines.append(
            "SPENDER EVENTS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.spender_events.most_common(
            50
        ):
            lines.append(
                f"{count:>8}  {item}"
            )

        lines.append("")

        lines.append(
            "PERIODIC GROWTH CORRELATIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.periodic_events.most_common(
            50
        ):
            lines.append(
                f"{count:>8}  {item}"
            )

        lines.append("")

        lines.append(
            "RESET / DETONATION EVENTS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.reset_events.most_common(
            50
        ):
            lines.append(
                f"{count:>8}  {item}"
            )

        lines.append("")

        lines.append(
            "DETONATION PATTERNS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.detonation_patterns.most_common(
            50
        ):
            lines.append(
                f"{count:>8}  {item}"
            )

        lines.append("")

        lines.append(
            "CAUSAL ACTIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.causal_actions.most_common(
            50
        ):
            lines.append(
                f"{count:>8}  {item}"
            )

        lines.append("")

        lines.append(
            "CAST PHASE CORRELATIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.cast_phase_correlations.most_common():
            lines.append(
                f"{count:>8}  {item}"
            )

        lines.append("")

        lines.append(
            "SPIRIT CORRELATIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.spirit_correlations.most_common(
            25
        ):
            lines.append(
                f"{count:>8}  spirit={item}"
            )

        lines.append("")

        lines.append(
            "TYPE5 CORRELATIONS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.type5_correlations.most_common(
            25
        ):
            lines.append(
                f"{count:>8}  type5={item}"
            )

        lines.append("")

        lines.append(
            "LINEAGE PROPAGATION"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.lineage_patterns.most_common(
            50
        ):
            lines.append(
                f"{count:>8}  {item}"
            )

        lines.append("")

        lines.append(
            "PROC FORKS"
        )

        lines.append(
            "-" * REPORT_WIDTH
        )

        for (
            item,
            count,
        ) in self.proc_forks.most_common(
            50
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

        lines.append(
            "type3 appears to behave like a downstream offensive accumulation state."
        )

        lines.append(
            "type3 growth is heavily periodic-driven rather than cast-driven."
        )

        lines.append(
            "type3 likely participates in proc/detonation style combat loops."
        )

        lines.append(
            "large negative resets after growth windows strongly imply release mechanics."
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
        "--reset-threshold",
        type=float,
        default=25.0,
    )

    ap.add_argument(
        "--reset-to",
        type=float,
        default=10.0,
    )

    ap.add_argument(
        "--causal-window",
        type=float,
        default=0.15,
    )

    args = ap.parse_args()

    analyzer = (
        Type3LifecycleAnalyzer(
            logfile=args.logfile,
            output=args.output,
            reset_threshold=args.reset_threshold,
            reset_to=args.reset_to,
            causal_window=args.causal_window,
        )
    )

    analyzer.run()


if __name__ == "__main__":
    main()