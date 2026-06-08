# tests/helena_toughness_validation.py

from __future__ import annotations

import argparse
import statistics
import sys

from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fellowship_parser.parser import FellowshipLogParser


HELENA_ABILITIES = {
    974: "Charge",
    977: "Shield Slam",
    979: "Shockwave",
    980: "Measured Strike",
    984: "Shields Up",
    973: "Iron Wall",
    975: "Hold the Line",
    985: "Shield Throw",
    1515: "Siegebreaker",
}

TARGET_MODIFIER = 3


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
        from fellowship_parser.parser import FellowshipLogParser


        return float(value)

    except Exception:
        return 0.0


class HelenaToughnessValidator:
    def __init__(
        self,
        logfile: str,
        output: str | None = None,
    ):
        self.logfile = logfile

        default_output = Path(
            "outputs/helena_toughness_report.txt"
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

        self.last_modifier = {}

        self.damage_events = []
        self.positive_events = []
        self.negative_events = []

        self.damage_correlations = Counter()

        self.ability_positive = Counter()
        self.ability_negative = Counter()

        self.block_correlations = Counter()

        self.recent_damage = deque(
            maxlen=5000
        )

        self.recent_abilities = deque(
            maxlen=5000
        )

        self.transition_sizes = []

        self.player_names = Counter()

    def parse_modifiers(
        self,
        modifiers,
    ):
        parsed = {}

        for mod in modifiers or []:
            try:
                mod_type = int(
                    safe_get(
                        mod,
                        "modifier_type",
                    )
                )

                mod_value = float(
                    safe_get(
                        mod,
                        "value",
                    )
                )

                parsed[
                    mod_type
                ] = mod_value

            except Exception:
                continue

        return parsed

    def process_event(self, event):
        event_name = safe_get(
            event,
            "event_name",
            "UNKNOWN",
        )

        timestamp = extract_timestamp(
            event
        )

        source_guid = safe_get(
            event,
            "source_guid",
        )

        source_name = safe_get(
            event,
            "source_name",
        )

        target_guid = safe_get(
            event,
            "target_guid",
        )

        target_name = safe_get(
            event,
            "target_name",
        )

        ability_id = safe_get(
            event,
            "ability_id",
        )

        effect_id = safe_get(
            event,
            "effect_id",
        )

        amount = (
            safe_get(
                event,
                "primary_amount",
                0,
            )
            or 0
        )

        modifiers = self.parse_modifiers(
            safe_get(
                event,
                "source_modifier_snapshot",
                [],
            )
        )

        if (
            TARGET_MODIFIER
            not in modifiers
        ):
            return

        current = modifiers[
            TARGET_MODIFIER
        ]

        key = (
            source_guid,
            TARGET_MODIFIER,
        )

        previous = (
            self.last_modifier.get(
                key
            )
        )

        self.player_names[
            source_name
        ] += 1

        if (
            ability_id
            in HELENA_ABILITIES
        ):
            self.recent_abilities.append(
                {
                    "timestamp": timestamp,
                    "ability_id": ability_id,
                    "ability_name": HELENA_ABILITIES[
                        ability_id
                    ],
                    "source_guid": source_guid,
                    "source_name": source_name,
                }
            )

        if (
            event_name
            in {
                "ABILITY_DAMAGE",
                "ABILITY_PERIODIC_DAMAGE",
                "SWING_DAMAGE",
            }
        ):
            self.recent_damage.append(
                {
                    "timestamp": timestamp,
                    "target_guid": target_guid,
                    "target_name": target_name,
                    "amount": amount,
                    "ability_id": ability_id,
                    "effect_id": effect_id,
                }
            )

        if previous is not None:
            delta = (
                current - previous
            )

            self.transition_sizes.append(
                abs(delta)
            )

            if delta > 0:
                self.positive_events.append(
                    (
                        source_name,
                        ability_id,
                        delta,
                    )
                )

                if (
                    ability_id
                    in HELENA_ABILITIES
                ):
                    self.ability_positive[
                        HELENA_ABILITIES[
                            ability_id
                        ]
                    ] += 1

            elif delta < 0:
                self.negative_events.append(
                    (
                        source_name,
                        ability_id,
                        delta,
                    )
                )

                if (
                    ability_id
                    in HELENA_ABILITIES
                ):
                    self.ability_negative[
                        HELENA_ABILITIES[
                            ability_id
                        ]
                    ] += 1

                self.correlate_damage(
                    timestamp,
                    source_guid,
                    source_name,
                    delta,
                )

        self.last_modifier[
            key
        ] = current

    def correlate_damage(
        self,
        timestamp,
        source_guid,
        source_name,
        delta,
    ):
        for dmg in reversed(
            self.recent_damage
        ):
            dt = (
                timestamp
                - dmg["timestamp"]
            )

            if dt < 0:
                continue

            if dt > 0.20:
                break

            if (
                dmg["target_guid"]
                != source_guid
            ):
                continue

            self.damage_correlations[
                (
                    dmg["ability_id"],
                    dmg["effect_id"],
                )
            ] += 1

            self.damage_events.append(
                {
                    "target": source_name,
                    "damage_amount": dmg[
                        "amount"
                    ],
                    "delta": delta,
                    "ability_id": dmg[
                        "ability_id"
                    ],
                    "effect_id": dmg[
                        "effect_id"
                    ],
                }
            )

            break

    def write_report(self):
        lines = []

        lines.append(
            "=" * 120
        )

        lines.append(
            "HELENA TOUGHNESS VALIDATION"
        )

        lines.append(
            "=" * 120
        )

        lines.append("")

        lines.append(
            f"Logfile: {self.logfile}"
        )

        lines.append("")

        lines.append(
            "MOST ACTIVE PLAYER NAMES"
        )

        lines.append(
            "-" * 120
        )

        for (
            name,
            count,
        ) in self.player_names.most_common(
            20
        ):
            lines.append(
                f"{count:>8}  {name}"
            )

        lines.append("")

        if self.transition_sizes:
            lines.append(
                "TYPE3 TRANSITION STATS"
            )

            lines.append(
                "-" * 120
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
            "POSITIVE TYPE3 GENERATORS"
        )

        lines.append(
            "-" * 120
        )

        for (
            name,
            count,
        ) in self.ability_positive.most_common():
            lines.append(
                f"{count:>8}  {name}"
            )

        lines.append("")

        lines.append(
            "NEGATIVE TYPE3 CORRELATIONS"
        )

        lines.append(
            "-" * 120
        )

        for (
            name,
            count,
        ) in self.ability_negative.most_common():
            lines.append(
                f"{count:>8}  {name}"
            )

        lines.append("")

        lines.append(
            "DAMAGE -> TYPE3 REDUCTION CORRELATIONS"
        )

        lines.append(
            "-" * 120
        )

        for (
            item,
            count,
        ) in self.damage_correlations.most_common(
            50
        ):
            lines.append(
                f"{count:>8}  {item}"
            )

        lines.append("")

        lines.append(
            "SAMPLE DAMAGE CORRELATIONS"
        )

        lines.append(
            "-" * 120
        )

        for row in self.damage_events[
            :50
        ]:
            lines.append(
                f"target={row['target']} "
                f"dmg={row['damage_amount']} "
                f"type3_delta={row['delta']:.2f} "
                f"ability={row['ability_id']} "
                f"effect={row['effect_id']}"
            )

        lines.append("")

        lines.append(
            "AUTOMATIC HYPOTHESES"
        )

        lines.append(
            "-" * 120
        )

        lines.append(
            "If incoming damage strongly correlates with negative type3 deltas,"
        )

        lines.append(
            "then modifier type3 is likely Helena Toughness."
        )

        lines.append(
            "Positive deltas from Shield Slam / Shields Up strongly support"
        )

        lines.append(
            "Toughness generation semantics."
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
        "--output"
    )

    args = ap.parse_args()

    analyzer = (
        HelenaToughnessValidator(
            logfile=args.logfile,
            output=args.output,
        )
    )

    analyzer.run()


if __name__ == "__main__":
    main()