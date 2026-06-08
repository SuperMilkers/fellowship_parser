from __future__ import annotations

from collections import defaultdict
from math import sqrt
from pathlib import Path
import argparse
import json


TARGET_EVENTS = {
    "ABILITY_DAMAGE",
    "ABILITY_HEAL",
    "ABILITY_CAST_START",
    "ABILITY_CHANNEL_START",
}


def safe_get(parts, index, default=""):
    if index < len(parts):
        return parts[index]
    return default


def safe_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default


def compute_distance(sx, sy, tx, ty):
    return sqrt(
        ((tx - sx) ** 2) +
        ((ty - sy) ** 2)
    )


class CoordinateAnalyzer:

    def __init__(self):

        self.ability_distances = defaultdict(list)
        self.effect_distances = defaultdict(list)

        self.outliers = []

        self.total_events = 0
        self.valid_coordinate_events = 0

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

        timestamp = safe_get(parts, 0)

        source_name = safe_get(parts, 3)
        target_name = safe_get(parts, 13)

        effect_id = safe_get(parts, 4)
        effect_name = safe_get(parts, 5)

        source_ability_id = safe_get(parts, 6)

        result = safe_get(parts, 15)

        source_x = safe_float(safe_get(parts, 17))
        source_y = safe_float(safe_get(parts, 18))

        target_x = safe_float(safe_get(parts, 24))
        target_y = safe_float(safe_get(parts, 25))

        if (
            source_x == 0.0 and
            source_y == 0.0 and
            target_x == 0.0 and
            target_y == 0.0
        ):
            return

        self.valid_coordinate_events += 1

        distance = compute_distance(
            source_x,
            source_y,
            target_x,
            target_y,
        )

        ability_key = (
            f"{effect_name} | "
            f"effect={effect_id} | "
            f"ability={source_ability_id}"
        )

        self.ability_distances[ability_key].append(distance)

        self.effect_distances[
            f"{effect_name} ({effect_id})"
        ].append(distance)

        if distance > 250:

            self.outliers.append(
                {
                    "timestamp": timestamp,
                    "event": event_name,
                    "source_name": source_name,
                    "target_name": target_name,
                    "effect_id": effect_id,
                    "effect_name": effect_name,
                    "source_ability_id": source_ability_id,
                    "result": result,
                    "distance": round(distance, 3),
                    "source_position": [source_x, source_y],
                    "target_position": [target_x, target_y],
                }
            )

    def summarize_distances(self, mapping):

        results = []

        for key, values in sorted(
            mapping.items(),
            key=lambda x: len(x[1]),
            reverse=True,
        ):

            if not values:
                continue

            results.append(
                {
                    "name": key,
                    "event_count": len(values),
                    "min_distance": round(min(values), 3),
                    "avg_distance": round(
                        sum(values) / len(values),
                        3,
                    ),
                    "max_distance": round(max(values), 3),
                }
            )

        return results

    def summarize(self):

        return {
            "total_events": self.total_events,
            "valid_coordinate_events": self.valid_coordinate_events,
            "ability_distance_summary": self.summarize_distances(
                self.ability_distances
            ),
            "effect_distance_summary": self.summarize_distances(
                self.effect_distances
            ),
            "outliers": self.outliers[:250],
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
        default=Path("outputs/coordinate_analysis.json"),
    )

    args = parser.parse_args()

    analyzer = CoordinateAnalyzer()

    with open(args.logfile, "r", encoding="utf-8", errors="ignore") as handle:

        for line in handle:
            analyzer.process_line(line)

    payload = analyzer.summarize()

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    print(f"Wrote analysis -> {args.output}")
    print()
    print(f"Total Events:            {payload['total_events']}")
    print(f"Coordinate Events:       {payload['valid_coordinate_events']}")
    print(f"Ability Groups:          {len(payload['ability_distance_summary'])}")
    print(f"Effect Groups:           {len(payload['effect_distance_summary'])}")
    print(f"Distance Outliers >250:  {len(payload['outliers'])}")


if __name__ == "__main__":
    main()
