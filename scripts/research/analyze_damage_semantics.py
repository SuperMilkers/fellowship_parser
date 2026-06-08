

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from math import sqrt
import argparse
import json
import re


TARGET_EVENT = "ABILITY_DAMAGE"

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

SCHOOLS = {
    "Physical",
    "Magical",
    "True",
    "None",
    "Immune",
}

LIST_TUPLE_RE = re.compile(
    r"\(([^,()]+),([^,()]+),([^,()]+)\)"
)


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


def actor_type(guid: str) -> str:
    if guid.startswith("Player-"):
        return "player"

    if guid.startswith("Npc-"):
        return "npc"

    if guid.startswith("Environment-"):
        return "environment"

    if guid.startswith("Pet-"):
        return "pet"

    if not guid:
        return "unknown"

    return "other"


def parse_tuple_payload(raw: str):
    if not raw or raw == "[]":
        return []

    parsed = []

    for match in LIST_TUPLE_RE.finditer(raw):
        kind_raw, current_raw, maximum_raw = match.groups()

        parsed.append(
            {
                "type": safe_int(kind_raw),
                "current": safe_float(current_raw),
                "maximum": safe_float(maximum_raw),
            }
        )

    return parsed


def distance(source_x, source_y, target_x, target_y):
    if None in {source_x, source_y, target_x, target_y}:
        return None

    return sqrt(
        ((target_x - source_x) ** 2) +
        ((target_y - source_y) ** 2)
    )


def ratio(numerator, denominator):
    if denominator in (None, 0):
        return None

    if numerator is None:
        return None

    return numerator / denominator


def bucket_number(value, size):
    if value is None:
        return "none"

    return int(value // size) * size


class DamageSemanticsAnalyzer:

    def __init__(self):
        self.total_damage_events = 0
        self.valid_damage_events = 0

        self.results = Counter()
        self.schools = Counter()
        self.source_types = Counter()
        self.target_types = Counter()

        self.amount_field_profiles = defaultdict(list)
        self.amount_relationships = Counter()
        self.damage_by_effect = defaultdict(list)
        self.damage_by_source_ability = defaultdict(list)
        self.damage_by_result = defaultdict(list)
        self.damage_by_school = defaultdict(list)

        self.hp_delta_by_target = defaultdict(list)
        self.target_hp_snapshots = defaultdict(list)
        self.source_hp_snapshots = defaultdict(list)

        self.distance_by_effect = defaultdict(list)
        self.distance_by_result = defaultdict(list)
        self.distance_buckets = Counter()

        self.source_modifier_types = Counter()
        self.target_modifier_types = Counter()
        self.source_modifier_payload_examples = []
        self.target_modifier_payload_examples = []

        self.crit_candidates = []
        self.block_candidates = []
        self.absorb_candidates = []
        self.outlier_rows = []
        self.samples = []

    def process_line(self, line: str):
        line = line.rstrip("\n")

        if not line:
            return

        parts = line.split("|")

        if len(parts) < 30:
            return

        event_name = safe_get(parts, 1)

        if event_name != TARGET_EVENT:
            return

        self.total_damage_events += 1

        row = self.parse_row(parts, line)

        if not row:
            return

        self.valid_damage_events += 1

        self.record_row(row)

    def parse_row(self, parts: list[str], raw: str):
        result = safe_get(parts, 15)
        school = safe_get(parts, 14)

        if result not in RESULTS:
            return None

        if school not in SCHOOLS:
            return None

        source_guid = safe_get(parts, 2)
        target_guid = safe_get(parts, 12)

        source_current_hp = safe_float(safe_get(parts, 14), None)

        return {
            "raw": raw,
            "timestamp": safe_get(parts, 0),
            "source_guid": source_guid,
            "source_name": safe_get(parts, 3),
            "source_type": actor_type(source_guid),
            "effect_id": safe_int(safe_get(parts, 4)),
            "effect_name": safe_get(parts, 5).strip('"'),
            "source_ability_id": safe_int(safe_get(parts, 6)),
            "idx7": safe_float(safe_get(parts, 7), None),
            "idx8": safe_float(safe_get(parts, 8), None),
            "idx9": safe_float(safe_get(parts, 9), None),
            "idx10": safe_float(safe_get(parts, 10), None),
            "idx11": safe_float(safe_get(parts, 11), None),
            "target_guid": target_guid,
            "target_name": safe_get(parts, 13),
            "school": school,
            "result": result,
            "source_current_hp": safe_float(safe_get(parts, 16), None),
            "source_max_hp": safe_float(safe_get(parts, 17), None),
            "source_absorb_or_shield": safe_float(safe_get(parts, 18), None),
            "source_x": safe_float(safe_get(parts, 19), None),
            "source_y": safe_float(safe_get(parts, 20), None),
            "source_facing": safe_float(safe_get(parts, 21), None),
            "source_modifiers_raw": safe_get(parts, 22),
            "source_modifiers": parse_tuple_payload(safe_get(parts, 22)),
            "target_current_hp": safe_float(safe_get(parts, 23), None),
            "target_max_hp": safe_float(safe_get(parts, 24), None),
            "target_absorb_or_shield": safe_float(safe_get(parts, 25), None),
            "target_x": safe_float(safe_get(parts, 26), None),
            "target_y": safe_float(safe_get(parts, 27), None),
            "target_facing": safe_float(safe_get(parts, 28), None),
            "target_modifiers_raw": safe_get(parts, 29),
            "target_modifiers": parse_tuple_payload(safe_get(parts, 29)),
        }

    def record_row(self, row: dict):
        self.results[row["result"]] += 1
        self.schools[row["school"]] += 1
        self.source_types[row["source_type"]] += 1
        self.target_types[actor_type(row["target_guid"])] += 1

        amount_fields = {
            "idx7": row["idx7"],
            "idx8": row["idx8"],
            "idx9": row["idx9"],
            "idx10": row["idx10"],
            "idx11": row["idx11"],
        }

        for field_name, value in amount_fields.items():
            if value is not None:
                self.amount_field_profiles[field_name].append(value)

        self.record_amount_relationships(row)
        self.record_hp_relationships(row)
        self.record_distance_relationships(row)
        self.record_modifier_payloads(row)
        self.record_samples(row)

    def record_amount_relationships(self, row: dict):
        effect_key = f"{row['effect_name']} ({row['effect_id']})"
        ability_key = str(row["source_ability_id"])

        primary_amount = row["idx7"]

        if primary_amount is not None:
            self.damage_by_effect[effect_key].append(primary_amount)
            self.damage_by_source_ability[ability_key].append(primary_amount)
            self.damage_by_result[row["result"]].append(primary_amount)
            self.damage_by_school[row["school"]].append(primary_amount)

        pairs = [
            ("idx7_eq_idx11", row["idx7"], row["idx11"]),
            ("idx7_eq_idx8", row["idx7"], row["idx8"]),
            ("idx7_eq_idx9", row["idx7"], row["idx9"]),
            ("idx7_eq_idx10", row["idx7"], row["idx10"]),
        ]

        for label, left, right in pairs:
            if left is None or right is None:
                continue

            if abs(left - right) <= 0.001:
                self.amount_relationships[label] += 1

        if row["result"] in {"CriticalStrike", "GrievousCriticalStrike"}:
            self.crit_candidates.append(self.compact_row(row))

        if row["result"] == "Block":
            self.block_candidates.append(self.compact_row(row))

        if any(
            (row[field] or 0) > 0
            for field in ["idx8", "idx9", "idx10", "source_absorb_or_shield", "target_absorb_or_shield"]
        ):
            self.absorb_candidates.append(self.compact_row(row))

    def record_hp_relationships(self, row: dict):
        target_guid = row["target_guid"]
        source_guid = row["source_guid"]

        if target_guid:
            snapshots = self.target_hp_snapshots[target_guid]

            previous = snapshots[-1] if snapshots else None

            current_snapshot = {
                "timestamp": row["timestamp"],
                "current": row["target_current_hp"],
                "maximum": row["target_max_hp"],
                "effect_name": row["effect_name"],
                "result": row["result"],
                "amount": row["idx7"],
            }

            if previous:
                previous_current = previous.get("current")
                current = row["target_current_hp"]

                if previous_current is not None and current is not None:
                    delta = previous_current - current

                    self.hp_delta_by_target[target_guid].append(
                        {
                            "timestamp": row["timestamp"],
                            "target_name": row["target_name"],
                            "effect_name": row["effect_name"],
                            "result": row["result"],
                            "reported_amount": row["idx7"],
                            "hp_delta": delta,
                            "delta_to_reported_ratio": ratio(delta, row["idx7"]),
                        }
                    )

            snapshots.append(current_snapshot)

        if source_guid:
            self.source_hp_snapshots[source_guid].append(
                {
                    "timestamp": row["timestamp"],
                    "current": row["source_current_hp"],
                    "maximum": row["source_max_hp"],
                    "effect_name": row["effect_name"],
                    "result": row["result"],
                }
            )

    def record_distance_relationships(self, row: dict):
        dist = distance(
            row["source_x"],
            row["source_y"],
            row["target_x"],
            row["target_y"],
        )

        if dist is None:
            return

        effect_key = f"{row['effect_name']} ({row['effect_id']})"

        self.distance_by_effect[effect_key].append(dist)
        self.distance_by_result[row["result"]].append(dist)
        self.distance_buckets[bucket_number(dist, 250)] += 1

        if dist > 5000:
            self.outlier_rows.append(self.compact_row(row) | {"distance": dist})

    def record_modifier_payloads(self, row: dict):
        for item in row["source_modifiers"]:
            self.source_modifier_types[item["type"]] += 1

        for item in row["target_modifiers"]:
            self.target_modifier_types[item["type"]] += 1

        if row["source_modifiers"] and len(self.source_modifier_payload_examples) < 100:
            self.source_modifier_payload_examples.append(
                {
                    "effect_name": row["effect_name"],
                    "source_name": row["source_name"],
                    "payload": row["source_modifiers_raw"],
                }
            )

        if row["target_modifiers"] and len(self.target_modifier_payload_examples) < 100:
            self.target_modifier_payload_examples.append(
                {
                    "effect_name": row["effect_name"],
                    "target_name": row["target_name"],
                    "payload": row["target_modifiers_raw"],
                }
            )

    def record_samples(self, row: dict):
        if len(self.samples) < 250:
            self.samples.append(self.compact_row(row))

    def compact_row(self, row: dict):
        return {
            "timestamp": row["timestamp"],
            "source": row["source_name"],
            "target": row["target_name"],
            "effect_id": row["effect_id"],
            "effect_name": row["effect_name"],
            "source_ability_id": row["source_ability_id"],
            "school": row["school"],
            "result": row["result"],
            "idx7": row["idx7"],
            "idx8": row["idx8"],
            "idx9": row["idx9"],
            "idx10": row["idx10"],
            "idx11": row["idx11"],
            "source_hp": [row["source_current_hp"], row["source_max_hp"]],
            "target_hp": [row["target_current_hp"], row["target_max_hp"]],
            "source_pos": [row["source_x"], row["source_y"], row["source_facing"]],
            "target_pos": [row["target_x"], row["target_y"], row["target_facing"]],
            "source_modifiers": row["source_modifiers_raw"],
            "target_modifiers": row["target_modifiers_raw"],
        }

    def summarize_numeric_list(self, values):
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

    def summarize_grouped_values(self, mapping, limit=100):
        payload = []

        for key, values in sorted(
            mapping.items(),
            key=lambda item: len(item[1]),
            reverse=True,
        )[:limit]:
            payload.append(
                {
                    "key": key,
                    **self.summarize_numeric_list(values),
                }
            )

        return payload

    def summarize_hp_deltas(self):
        rows = []

        for target_guid, deltas in sorted(
            self.hp_delta_by_target.items(),
            key=lambda item: len(item[1]),
            reverse=True,
        )[:100]:
            useful = [
                delta for delta in deltas
                if delta["reported_amount"] not in (None, 0)
            ]

            if not useful:
                continue

            ratios = [
                delta["delta_to_reported_ratio"]
                for delta in useful
                if delta["delta_to_reported_ratio"] is not None
            ]

            rows.append(
                {
                    "target_guid": target_guid,
                    "sample_count": len(useful),
                    "ratio_summary": self.summarize_numeric_list(ratios),
                    "samples": useful[:20],
                }
            )

        return rows

    def summarize(self):
        return {
            "total_damage_events": self.total_damage_events,
            "valid_damage_events": self.valid_damage_events,
            "results": self.results.most_common(),
            "schools": self.schools.most_common(),
            "source_types": self.source_types.most_common(),
            "target_types": self.target_types.most_common(),
            "amount_field_profiles": {
                field_name: self.summarize_numeric_list(values)
                for field_name, values in self.amount_field_profiles.items()
            },
            "amount_relationships": self.amount_relationships.most_common(),
            "damage_by_result": self.summarize_grouped_values(self.damage_by_result),
            "damage_by_school": self.summarize_grouped_values(self.damage_by_school),
            "damage_by_effect": self.summarize_grouped_values(self.damage_by_effect),
            "damage_by_source_ability": self.summarize_grouped_values(self.damage_by_source_ability),
            "hp_delta_analysis": self.summarize_hp_deltas(),
            "distance_by_result": self.summarize_grouped_values(self.distance_by_result),
            "distance_by_effect": self.summarize_grouped_values(self.distance_by_effect),
            "distance_buckets": self.distance_buckets.most_common(),
            "source_modifier_types": self.source_modifier_types.most_common(),
            "target_modifier_types": self.target_modifier_types.most_common(),
            "source_modifier_payload_examples": self.source_modifier_payload_examples,
            "target_modifier_payload_examples": self.target_modifier_payload_examples,
            "crit_candidates": self.crit_candidates[:100],
            "block_candidates": self.block_candidates[:100],
            "absorb_candidates": self.absorb_candidates[:100],
            "distance_outliers": self.outlier_rows[:100],
            "samples": self.samples,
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
        default=Path("outputs/damage_semantics_analysis.json"),
    )

    args = parser.parse_args()

    analyzer = DamageSemanticsAnalyzer()

    with open(args.logfile, "r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            analyzer.process_line(line)

    payload = analyzer.summarize()

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    print(f"Wrote analysis -> {args.output}")
    print()
    print(f"Total Damage Events: {payload['total_damage_events']}")
    print(f"Valid Damage Events: {payload['valid_damage_events']}")
    print()
    print("Results:")
    for result, count in payload["results"]:
        print(f"  {result}: {count}")
    print()
    print("Schools:")
    for school, count in payload["schools"]:
        print(f"  {school}: {count}")


if __name__ == "__main__":
    main()