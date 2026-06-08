from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json


TARGET_EVENTS = {
    "ABILITY_DAMAGE",
    "ABILITY_HEAL",
}

FIELD_INDICES = {
    "idx17": 17,
    "idx18": 18,
    "idx24": 24,
    "idx25": 25,
}


def safe_get(parts, index, default=""):
    if index < len(parts):
        return parts[index]
    return default


def safe_float(value):
    try:
        return float(value)
    except Exception:
        return None


def safe_int_from_float(value):
    parsed = safe_float(value)

    if parsed is None:
        return None

    return int(parsed)


def actor_type(guid: str) -> str:
    if guid.startswith("Player-"):
        return "player"

    if guid.startswith("Npc-"):
        return "npc"

    if guid.startswith("Environment-"):
        return "environment"

    if not guid:
        return "unknown"

    return "other"


def summarize_values(values):
    numeric = [value for value in values if value is not None]

    if not numeric:
        return {
            "count": 0,
            "unique_count": 0,
            "min": None,
            "avg": None,
            "max": None,
            "top_values": [],
        }

    counts = Counter(numeric)

    return {
        "count": len(numeric),
        "unique_count": len(counts),
        "min": min(numeric),
        "avg": sum(numeric) / len(numeric),
        "max": max(numeric),
        "top_values": counts.most_common(20),
    }


def summarize_deltas(values):
    numeric = [value for value in values if value is not None]

    deltas = []

    for previous, current in zip(numeric, numeric[1:]):
        deltas.append(abs(current - previous))

    if not deltas:
        return {
            "count": 0,
            "min_delta": None,
            "avg_delta": None,
            "max_delta": None,
            "top_deltas": [],
        }

    counts = Counter(round(delta, 6) for delta in deltas)

    return {
        "count": len(deltas),
        "min_delta": min(deltas),
        "avg_delta": sum(deltas) / len(deltas),
        "max_delta": max(deltas),
        "top_deltas": counts.most_common(20),
    }


class CoordinateFieldAnalyzer:

    def __init__(self):
        self.total_events = 0
        self.valid_events = 0

        self.field_values = defaultdict(list)
        self.field_values_by_source_type = defaultdict(lambda: defaultdict(list))
        self.field_values_by_target_type = defaultdict(lambda: defaultdict(list))

        self.tuples = []
        self.samples_by_effect = defaultdict(list)
        self.samples_by_source = defaultdict(list)
        self.samples_by_target = defaultdict(list)

    def process_line(self, line: str):
        line = line.strip()

        if not line:
            return

        parts = line.split("|")

        if len(parts) < 26:
            return

        event_name = safe_get(parts, 1)

        if event_name not in TARGET_EVENTS:
            return

        self.total_events += 1

        source_guid = safe_get(parts, 2)
        source_name = safe_get(parts, 3)
        target_guid = safe_get(parts, 12)
        target_name = safe_get(parts, 13)

        effect_id = safe_get(parts, 4)
        effect_name = safe_get(parts, 5)
        source_ability_id = safe_get(parts, 6)
        result = safe_get(parts, 15)

        values = {
            field_name: safe_float(safe_get(parts, index))
            for field_name, index in FIELD_INDICES.items()
        }

        if all(value is None for value in values.values()):
            return

        self.valid_events += 1

        source_kind = actor_type(source_guid)
        target_kind = actor_type(target_guid)

        for field_name, value in values.items():
            self.field_values[field_name].append(value)
            self.field_values_by_source_type[field_name][source_kind].append(value)
            self.field_values_by_target_type[field_name][target_kind].append(value)

        raw_tuple = {
            "timestamp": safe_get(parts, 0),
            "event": event_name,
            "source_guid": source_guid,
            "source_name": source_name,
            "source_type": source_kind,
            "target_guid": target_guid,
            "target_name": target_name,
            "target_type": target_kind,
            "effect_id": effect_id,
            "effect_name": effect_name,
            "source_ability_id": source_ability_id,
            "result": result,
            "idx17": values["idx17"],
            "idx18": values["idx18"],
            "idx24": values["idx24"],
            "idx25": values["idx25"],
            "idx17_hex": self.hex_value(values["idx17"]),
            "idx18_hex": self.hex_value(values["idx18"]),
            "idx24_hex": self.hex_value(values["idx24"]),
            "idx25_hex": self.hex_value(values["idx25"]),
        }

        self.tuples.append(raw_tuple)

        effect_key = f"{effect_name} ({effect_id})"

        if len(self.samples_by_effect[effect_key]) < 10:
            self.samples_by_effect[effect_key].append(raw_tuple)

        if len(self.samples_by_source[source_guid]) < 10:
            self.samples_by_source[source_guid].append(raw_tuple)

        if len(self.samples_by_target[target_guid]) < 10:
            self.samples_by_target[target_guid].append(raw_tuple)

    def hex_value(self, value):
        int_value = safe_int_from_float(value)

        if int_value is None:
            return None

        return hex(int_value)

    def summarize_by_type(self, mapping):
        payload = {}

        for field_name, by_type in mapping.items():
            payload[field_name] = {}

            for kind, values in by_type.items():
                payload[field_name][kind] = summarize_values(values)

        return payload

    def build_entity_delta_summary(self, sample_mapping):
        payload = []

        for guid, rows in sorted(
            sample_mapping.items(),
            key=lambda item: len(item[1]),
            reverse=True,
        )[:50]:
            per_field = {}

            for field_name in FIELD_INDICES:
                per_field[field_name] = summarize_deltas(
                    [row[field_name] for row in rows]
                )

            first = rows[0]

            payload.append(
                {
                    "guid": guid,
                    "name": first.get("source_name") or first.get("target_name"),
                    "row_count_sampled": len(rows),
                    "field_deltas": per_field,
                    "samples": rows[:5],
                }
            )

        return payload

    def summarize(self):
        return {
            "total_events": self.total_events,
            "valid_events": self.valid_events,
            "field_summary": {
                field_name: summarize_values(values)
                for field_name, values in self.field_values.items()
            },
            "field_summary_by_source_type": self.summarize_by_type(
                self.field_values_by_source_type
            ),
            "field_summary_by_target_type": self.summarize_by_type(
                self.field_values_by_target_type
            ),
            "samples_by_effect": dict(
                sorted(
                    self.samples_by_effect.items(),
                    key=lambda item: len(item[1]),
                    reverse=True,
                )[:50]
            ),
            "source_delta_samples": self.build_entity_delta_summary(
                self.samples_by_source
            ),
            "target_delta_samples": self.build_entity_delta_summary(
                self.samples_by_target
            ),
            "first_250_tuples": self.tuples[:250],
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
        default=Path("outputs/coordinate_field_analysis.json"),
    )

    args = parser.parse_args()

    analyzer = CoordinateFieldAnalyzer()

    with open(args.logfile, "r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            analyzer.process_line(line)

    payload = analyzer.summarize()

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    print(f"Wrote analysis -> {args.output}")
    print()
    print(f"Total Events:  {payload['total_events']}")
    print(f"Valid Events:  {payload['valid_events']}")

    for field_name, summary in payload["field_summary"].items():
        print(
            f"{field_name}: count={summary['count']} "
            f"unique={summary['unique_count']} "
            f"min={summary['min']} "
            f"avg={summary['avg']} "
            f"max={summary['max']}"
        )


if __name__ == "__main__":
    main()