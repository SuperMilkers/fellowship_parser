

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json


TARGET_EVENTS = {
    "ABILITY_DAMAGE",
    "ABILITY_HEAL",
}


def safe_get(parts, index, default=""):
    if index < len(parts):
        return parts[index]
    return default


class FieldAnalyzer:

    def __init__(self):

        self.event_counts = Counter()

        self.by_ability = defaultdict(
            lambda: {
                "event_count": 0,
                "field_6": Counter(),
                "field_7": Counter(),
                "field_8": Counter(),
                "field_9": Counter(),
                "field_10": Counter(),
                "field_13": Counter(),
                "field_14": Counter(),
                "field_15": Counter(),
                "field_21": Counter(),
                "field_22": Counter(),
                "damage_types": Counter(),
                "results": Counter(),
                "targets": Counter(),
                "sources": Counter(),
            }
        )

    def process_line(self, line: str):

        line = line.strip()

        if not line:
            return

        parts = line.split("|")

        if len(parts) < 3:
            return

        event_name = safe_get(parts, 1)

        if event_name not in TARGET_EVENTS:
            return

        self.event_counts[event_name] += 1

        ability_id = safe_get(parts, 4)
        ability_name = safe_get(parts, 5)

        ability_key = f"{ability_name} ({ability_id})"

        bucket = self.by_ability[ability_key]

        bucket["event_count"] += 1

        source_name = safe_get(parts, 3)
        target_name = safe_get(parts, 11)

        bucket["sources"][source_name] += 1
        bucket["targets"][target_name] += 1

        tracked_fields = {
            "field_6": 6,
            "field_7": 7,
            "field_8": 8,
            "field_9": 9,
            "field_10": 10,
            "field_13": 13,
            "field_14": 14,
            "field_15": 15,
            "field_21": 21,
            "field_22": 22,
        }

        for field_name, index in tracked_fields.items():
            value = safe_get(parts, index)

            if value:
                bucket[field_name][value] += 1

        damage_type = safe_get(parts, 12)
        result = safe_get(parts, 13)

        if damage_type:
            bucket["damage_types"][damage_type] += 1

        if result:
            bucket["results"][result] += 1

    def summarize(self):

        payload = {
            "event_counts": dict(self.event_counts),
            "abilities": {},
        }

        for ability_name, data in sorted(
            self.by_ability.items(),
            key=lambda x: x[1]["event_count"],
            reverse=True,
        ):

            payload["abilities"][ability_name] = {
                "event_count": data["event_count"],
                "damage_types": data["damage_types"].most_common(10),
                "results": data["results"].most_common(10),
                "field_6": data["field_6"].most_common(10),
                "field_7": data["field_7"].most_common(10),
                "field_8": data["field_8"].most_common(10),
                "field_9": data["field_9"].most_common(10),
                "field_10": data["field_10"].most_common(10),
                "field_13": data["field_13"].most_common(10),
                "field_14": data["field_14"].most_common(10),
                "field_15": data["field_15"].most_common(10),
                "field_21": data["field_21"].most_common(10),
                "field_22": data["field_22"].most_common(10),
                "sources": data["sources"].most_common(10),
                "targets": data["targets"].most_common(10),
            }

        return payload


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "logfile",
        type=Path,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/damage_field_analysis.json"),
    )

    args = parser.parse_args()

    analyzer = FieldAnalyzer()

    with open(args.logfile, "r", encoding="utf-8", errors="ignore") as handle:

        for line in handle:
            analyzer.process_line(line)

    payload = analyzer.summarize()

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    print(f"Wrote analysis -> {args.output}")
    print()

    for event_name, count in payload["event_counts"].items():
        print(f"{event_name}: {count}")


if __name__ == "__main__":
    main()