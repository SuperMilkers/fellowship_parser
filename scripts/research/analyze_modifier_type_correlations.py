from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re


TARGET_EVENTS = {
    "ABILITY_DAMAGE",
    "ABILITY_HEAL",
}

LIST_TUPLE_RE = re.compile(
    r"\(([^,()]+),([^,()]+),([^,()]+)\)"
)

CRIT_RESULTS = {
    "CriticalStrike",
    "GrievousCriticalStrike",
}


RESULTS = {
    "Hit",
    "CriticalStrike",
    "GrievousCriticalStrike",
    "Block",
    "Miss",
    "Dodge",
    "Parry",
    "Immune",
    "None",
}


def safe_get(parts, index, default=""):
    if index < len(parts):
        return parts[index]
    return default


def safe_float(value, default=None):
    try:
        return float(value)
    except Exception:
        return default


def safe_int(value, default=None):
    try:
        return int(float(value))
    except Exception:
        return default


def parse_modifier_payload(raw: str):
    if not raw or raw == "[]":
        return []

    parsed = []

    for match in LIST_TUPLE_RE.finditer(raw):
        type_raw, current_raw, maximum_raw = match.groups()

        parsed.append(
            {
                "type": safe_int(type_raw),
                "current": safe_float(current_raw),
                "maximum": safe_float(maximum_raw),
            }
        )

    return parsed


class ModifierCorrelationAnalyzer:

    def __init__(self):
        self.total_events = 0
        self.valid_events = 0

        self.modifier_type_counts = Counter()
        self.modifier_type_by_effect = defaultdict(Counter)
        self.modifier_type_by_ability = defaultdict(Counter)
        self.modifier_type_by_result = defaultdict(Counter)

        self.modifier_current_values = defaultdict(list)
        self.modifier_max_values = defaultdict(list)
        self.modifier_percentages = defaultdict(list)

        self.modifier_damage_correlations = defaultdict(list)
        self.modifier_crit_correlations = defaultdict(list)
        self.modifier_resource_patterns = defaultdict(list)

        self.modifier_examples = defaultdict(list)
        self.modifier_progressions = defaultdict(list)

        self.type4_progressions = []
        self.type5_stack_patterns = []
        self.type2_resource_patterns = []

        self.source_modifier_presence = Counter()
        self.target_modifier_presence = Counter()

    def process_line(self, line: str):
        line = line.rstrip("\n")

        if not line:
            return

        parts = line.split("|")

        if len(parts) < 30:
            return

        event_name = safe_get(parts, 1)

        if event_name not in TARGET_EVENTS:
            return

        self.total_events += 1

        result = safe_get(parts, 15)

        if result not in RESULTS:
            return

        self.valid_events += 1

        row = {
            "timestamp": safe_get(parts, 0),
            "event": event_name,
            "source_guid": safe_get(parts, 2),
            "source_name": safe_get(parts, 3),
            "effect_id": safe_int(safe_get(parts, 4)),
            "effect_name": safe_get(parts, 5).strip('"'),
            "source_ability_id": safe_int(safe_get(parts, 6)),
            "damage_amount": safe_float(safe_get(parts, 11)),
            "result": result,
            "source_modifiers_raw": safe_get(parts, 22),
            "target_modifiers_raw": safe_get(parts, 29),
            "source_modifiers": parse_modifier_payload(safe_get(parts, 22)),
            "target_modifiers": parse_modifier_payload(safe_get(parts, 29)),
        }

        self.record_modifiers(row, side="source")
        self.record_modifiers(row, side="target")

    def record_modifiers(self, row: dict, side: str):

        if side == "source":
            modifiers = row["source_modifiers"]
            raw_payload = row["source_modifiers_raw"]
            self.source_modifier_presence[len(modifiers)] += 1
        else:
            modifiers = row["target_modifiers"]
            raw_payload = row["target_modifiers_raw"]
            self.target_modifier_presence[len(modifiers)] += 1

        for modifier in modifiers:
            modifier_type = modifier["type"]
            current = modifier["current"]
            maximum = modifier["maximum"]

            self.modifier_type_counts[modifier_type] += 1

            effect_key = f"{row['effect_name']} ({row['effect_id']})"
            ability_key = str(row["source_ability_id"])

            self.modifier_type_by_effect[modifier_type][effect_key] += 1
            self.modifier_type_by_ability[modifier_type][ability_key] += 1
            self.modifier_type_by_result[modifier_type][row["result"]] += 1

            if current is not None:
                self.modifier_current_values[modifier_type].append(current)

            if maximum is not None:
                self.modifier_max_values[modifier_type].append(maximum)

            if current is not None and maximum not in (None, 0):
                percentage = (current / maximum) * 100.0
                self.modifier_percentages[modifier_type].append(percentage)

            if row["damage_amount"] is not None:
                self.modifier_damage_correlations[modifier_type].append(
                    {
                        "modifier_current": current,
                        "modifier_maximum": maximum,
                        "damage": row["damage_amount"],
                        "result": row["result"],
                    }
                )

            self.modifier_crit_correlations[modifier_type].append(
                {
                    "is_crit": row["result"] in CRIT_RESULTS,
                    "current": current,
                    "maximum": maximum,
                    "damage": row["damage_amount"],
                }
            )

            self.modifier_resource_patterns[modifier_type].append(
                {
                    "current": current,
                    "maximum": maximum,
                    "payload": raw_payload,
                }
            )

            if len(self.modifier_examples[modifier_type]) < 100:
                self.modifier_examples[modifier_type].append(
                    {
                        "timestamp": row["timestamp"],
                        "side": side,
                        "source_name": row["source_name"],
                        "effect_name": row["effect_name"],
                        "source_ability_id": row["source_ability_id"],
                        "damage": row["damage_amount"],
                        "result": row["result"],
                        "modifier": modifier,
                        "payload": raw_payload,
                    }
                )

            progression_key = (
                modifier_type,
                row["source_guid"],
            )

            self.modifier_progressions[progression_key].append(
                {
                    "timestamp": row["timestamp"],
                    "effect_name": row["effect_name"],
                    "damage": row["damage_amount"],
                    "result": row["result"],
                    "current": current,
                    "maximum": maximum,
                }
            )

            if modifier_type == 4:
                self.type4_progressions.append(
                    {
                        "timestamp": row["timestamp"],
                        "effect_name": row["effect_name"],
                        "current": current,
                        "maximum": maximum,
                        "damage": row["damage_amount"],
                        "result": row["result"],
                    }
                )

            if modifier_type == 5:
                self.type5_stack_patterns.append(
                    {
                        "timestamp": row["timestamp"],
                        "effect_name": row["effect_name"],
                        "current": current,
                        "maximum": maximum,
                        "damage": row["damage_amount"],
                    }
                )

            if modifier_type == 2:
                self.type2_resource_patterns.append(
                    {
                        "timestamp": row["timestamp"],
                        "effect_name": row["effect_name"],
                        "current": current,
                        "maximum": maximum,
                        "percentage": (
                            (current / maximum) * 100.0
                            if maximum not in (None, 0)
                            else None
                        ),
                    }
                )

    def summarize_numeric(self, values):
        numeric = [value for value in values if value is not None]

        if not numeric:
            return {
                "count": 0,
                "min": None,
                "avg": None,
                "max": None,
            }

        return {
            "count": len(numeric),
            "min": min(numeric),
            "avg": sum(numeric) / len(numeric),
            "max": max(numeric),
        }

    def summarize_modifier_type(self, modifier_type):

        crit_rows = self.modifier_crit_correlations[modifier_type]

        crit_count = sum(
            1
            for row in crit_rows
            if row["is_crit"]
        )

        noncrit_count = sum(
            1
            for row in crit_rows
            if not row["is_crit"]
        )

        return {
            "modifier_type": modifier_type,
            "count": self.modifier_type_counts[modifier_type],
            "current_values": self.summarize_numeric(
                self.modifier_current_values[modifier_type]
            ),
            "maximum_values": self.summarize_numeric(
                self.modifier_max_values[modifier_type]
            ),
            "percentages": self.summarize_numeric(
                self.modifier_percentages[modifier_type]
            ),
            "top_effects": self.modifier_type_by_effect[modifier_type].most_common(25),
            "top_abilities": self.modifier_type_by_ability[modifier_type].most_common(25),
            "results": self.modifier_type_by_result[modifier_type].most_common(),
            "crit_rate": {
                "crit_count": crit_count,
                "noncrit_count": noncrit_count,
                "crit_rate": (
                    crit_count / (crit_count + noncrit_count)
                    if (crit_count + noncrit_count) > 0
                    else None
                ),
            },
            "damage_correlations": self.modifier_damage_correlations[modifier_type][:250],
            "examples": self.modifier_examples[modifier_type],
        }

    def summarize_progressions(self):
        payload = []

        for (modifier_type, source_guid), rows in sorted(
            self.modifier_progressions.items(),
            key=lambda item: len(item[1]),
            reverse=True,
        )[:100]:

            currents = [
                row["current"]
                for row in rows
                if row["current"] is not None
            ]

            payload.append(
                {
                    "modifier_type": modifier_type,
                    "source_guid": source_guid,
                    "row_count": len(rows),
                    "current_summary": self.summarize_numeric(currents),
                    "samples": rows[:25],
                }
            )

        return payload

    def summarize(self):
        return {
            "total_events": self.total_events,
            "valid_events": self.valid_events,
            "modifier_type_counts": self.modifier_type_counts.most_common(),
            "source_modifier_presence": self.source_modifier_presence.most_common(),
            "target_modifier_presence": self.target_modifier_presence.most_common(),
            "modifier_types": [
                self.summarize_modifier_type(modifier_type)
                for modifier_type, _count
                in self.modifier_type_counts.most_common()
            ],
            "progressions": self.summarize_progressions(),
            "type4_progressions": self.type4_progressions[:500],
            "type5_stack_patterns": self.type5_stack_patterns[:500],
            "type2_resource_patterns": self.type2_resource_patterns[:500],
        }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "logfile",
        type=Path,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/modifier_type_correlations.json"),
    )

    args = parser.parse_args()

    analyzer = ModifierCorrelationAnalyzer()

    with open(args.logfile, "r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            analyzer.process_line(line)

    payload = analyzer.summarize()

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    print(f"Wrote analysis -> {args.output}")
    print()
    print(f"Total Events: {payload['total_events']}")
    print(f"Valid Events: {payload['valid_events']}")
    print()
    print("Modifier Types:")

    for modifier_type, count in payload["modifier_type_counts"]:
        print(f"  Type {modifier_type}: {count}")


if __name__ == "__main__":
    main()
