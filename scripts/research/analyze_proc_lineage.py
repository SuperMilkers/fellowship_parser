

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import argparse
import json


TARGET_EVENTS = {
    "ABILITY_DAMAGE",
    "ABILITY_HEAL",
}


DEFAULTS = {
    "idx14": "0",
    "idx15": "0",
    "idx21": "1337",
    "idx22": "1337",
}


def safe_get(parts, index, default=""):
    if index < len(parts):
        return parts[index]
    return default


class ProcAnalyzer:

    def __init__(self):

        self.rows = []

        self.lineage_groups = defaultdict(list)

    def interesting(self, row: dict) -> bool:

        return (
            row["idx14"] != DEFAULTS["idx14"] or
            row["idx15"] != DEFAULTS["idx15"] or
            row["idx21"] != DEFAULTS["idx21"] or
            row["idx22"] != DEFAULTS["idx22"] or
            row["idx11"] != row["source_ability_id"]
        )

    def process_line(self, line: str):

        line = line.strip()

        if not line:
            return

        parts = line.split("|")

        if len(parts) < 24:
            return

        event_name = safe_get(parts, 1)

        if event_name not in TARGET_EVENTS:
            return

        row = {
            "timestamp": safe_get(parts, 0),
            "event": event_name,
            "source_guid": safe_get(parts, 2),
            "source_name": safe_get(parts, 3),
            "effect_id": safe_get(parts, 4),
            "effect_name": safe_get(parts, 5),
            "source_ability_id": safe_get(parts, 6),
            "idx7": safe_get(parts, 7),
            "idx8": safe_get(parts, 8),
            "idx9": safe_get(parts, 9),
            "idx10": safe_get(parts, 10),
            "idx11": safe_get(parts, 11),
            "target_guid": safe_get(parts, 12),
            "target_name": safe_get(parts, 13),
            "damage_type": safe_get(parts, 14),
            "result": safe_get(parts, 15),
            "idx14": safe_get(parts, 16),
            "idx15": safe_get(parts, 17),
            "idx16": safe_get(parts, 18),
            "idx17": safe_get(parts, 19),
            "idx18": safe_get(parts, 20),
            "idx19": safe_get(parts, 21),
            "resource_payload": safe_get(parts, 22),
            "idx21": safe_get(parts, 23),
            "idx22": safe_get(parts, 24),
        }

        if not self.interesting(row):
            return

        self.rows.append(row)

        lineage_key = (
            row["source_guid"],
            row["target_guid"],
            row["effect_id"],
            row["idx14"],
            row["idx15"],
            row["idx21"],
            row["idx22"],
        )

        self.lineage_groups[lineage_key].append(row)

    def summarize(self):

        grouped = []

        for key, rows in sorted(
            self.lineage_groups.items(),
            key=lambda x: len(x[1]),
            reverse=True,
        ):

            sample = rows[0]

            grouped.append(
                {
                    "group_size": len(rows),
                    "source_name": sample["source_name"],
                    "target_name": sample["target_name"],
                    "effect_id": sample["effect_id"],
                    "effect_name": sample["effect_name"],
                    "source_ability_id": sample["source_ability_id"],
                    "idx11": sample["idx11"],
                    "idx14": sample["idx14"],
                    "idx15": sample["idx15"],
                    "idx21": sample["idx21"],
                    "idx22": sample["idx22"],
                    "results": sorted(
                        {
                            row["result"]
                            for row in rows
                        }
                    ),
                    "timestamps": [
                        row["timestamp"]
                        for row in rows[:10]
                    ],
                }
            )

        return {
            "interesting_row_count": len(self.rows),
            "group_count": len(grouped),
            "groups": grouped,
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
        default=Path("outputs/proc_lineage_analysis.json"),
    )

    args = parser.parse_args()

    analyzer = ProcAnalyzer()

    with open(args.logfile, "r", encoding="utf-8", errors="ignore") as handle:

        for line in handle:
            analyzer.process_line(line)

    payload = analyzer.summarize()

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    print(f"Wrote analysis -> {args.output}")
    print()
    print(f"Interesting Rows: {payload['interesting_row_count']}")
    print(f"Lineage Groups:   {payload['group_count']}")


if __name__ == "__main__":
    main()