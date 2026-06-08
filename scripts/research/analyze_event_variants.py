

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re


DEFAULT_TARGET_EVENTS = {
    "ABILITY_DAMAGE",
    "ABILITY_HEAL",
    "ABILITY_CAST_START",
    "ABILITY_CAST_SUCCESS",
    "ABILITY_CAST_FAIL",
    "ABILITY_CHANNEL_START",
    "ABILITY_CHANNEL_SUCCESS",
    "ABILITY_CHANNEL_FAIL",
    "EFFECT_APPLIED",
    "EFFECT_REMOVED",
    "EFFECT_REFRESHED",
    "RESOURCE_CHANGED",
    "COMBATANT_INFO",
    "DUNGEON_START",
    "DUNGEON_END",
    "ENCOUNTER_START",
    "ENCOUNTER_END",
    "ZONE_CHANGE",
    "MAP_CHANGE",
}

GUID_RE = re.compile(r"^(Player|Npc|Environment|Pet|Summon|Object)-")
INT_RE = re.compile(r"^-?\d+$")
FLOAT_RE = re.compile(r"^-?\d+\.\d+$")
QUOTED_RE = re.compile(r'^".*"$')
LISTLIKE_RE = re.compile(r"^\[.*\]$|^\(.*\)$")


KNOWN_RESULTS = {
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

KNOWN_SCHOOLS = {
    "Physical",
    "Magical",
    "True",
    "None",
    "Immune",
}


def safe_get(parts, index, default=""):
    if index < len(parts):
        return parts[index]
    return default


def classify_value(value: str) -> str:
    value = value.strip()

    if value == "":
        return "empty"

    if GUID_RE.match(value):
        return "guid"

    if value in KNOWN_RESULTS:
        return "result"

    if value in KNOWN_SCHOOLS:
        return "school"

    if LISTLIKE_RE.match(value):
        return "listlike"

    if QUOTED_RE.match(value):
        return "quoted"

    if FLOAT_RE.match(value):
        return "float"

    if INT_RE.match(value):
        return "int"

    return "string"


def normalize_sample(parts):
    return [
        {
            "idx": index,
            "value": value,
            "kind": classify_value(value),
        }
        for index, value in enumerate(parts)
    ]


def compact_signature(payload_parts):
    return tuple(classify_value(value) for value in payload_parts)


class EventVariantAnalyzer:

    def __init__(self, target_events: set[str], max_samples: int):
        self.target_events = target_events
        self.max_samples = max_samples

        self.total_lines = 0
        self.event_counts = Counter()
        self.variant_counts = Counter()
        self.signature_counts = Counter()

        self.field_kind_counts = defaultdict(lambda: defaultdict(Counter))
        self.field_value_counts = defaultdict(lambda: defaultdict(Counter))

        self.samples = defaultdict(list)
        self.suspect_rows = []

    def process_line(self, line: str):
        line = line.rstrip("\n")

        if not line:
            return

        self.total_lines += 1

        parts = line.split("|")

        if len(parts) < 2:
            return

        event_name = safe_get(parts, 1).strip()

        if self.target_events and event_name not in self.target_events:
            return

        payload = parts[2:]
        field_count = len(payload)
        signature = compact_signature(payload)

        variant_key = (event_name, field_count)
        signature_key = (event_name, field_count, signature)

        self.event_counts[event_name] += 1
        self.variant_counts[variant_key] += 1
        self.signature_counts[signature_key] += 1

        for index, value in enumerate(payload):
            kind = classify_value(value)

            self.field_kind_counts[variant_key][index][kind] += 1

            if value:
                self.field_value_counts[variant_key][index][value] += 1

        if len(self.samples[signature_key]) < self.max_samples:
            self.samples[signature_key].append(
                {
                    "raw": line,
                    "timestamp": safe_get(parts, 0),
                    "event": event_name,
                    "field_count": field_count,
                    "payload": normalize_sample(payload),
                }
            )

        self.detect_suspect_row(
            line=line,
            event_name=event_name,
            payload=payload,
            signature=signature,
        )

    def detect_suspect_row(
        self,
        line: str,
        event_name: str,
        payload: list[str],
        signature: tuple[str, ...],
    ):
        if len(self.suspect_rows) >= 500:
            return

        reasons = []

        if event_name in {"ABILITY_DAMAGE", "ABILITY_HEAL"}:
            guid_positions = [
                index
                for index, kind in enumerate(signature)
                if kind == "guid"
            ]
            result_positions = [
                index
                for index, kind in enumerate(signature)
                if kind == "result"
            ]
            school_positions = [
                index
                for index, kind in enumerate(signature)
                if kind == "school"
            ]

            if len(guid_positions) < 2:
                reasons.append("expected at least source and target GUIDs")

            if not result_positions:
                reasons.append("missing combat result token")

            if not school_positions:
                reasons.append("missing damage/heal school token")

            if len(payload) >= 12:
                possible_target_guid = safe_get(payload, 10)
                possible_target_name = safe_get(payload, 11)

                if possible_target_guid in {"0", "1337"}:
                    reasons.append(
                        "schema offset suspicion: target GUID candidate is numeric sentinel"
                    )

                if classify_value(possible_target_name) in {"int", "float"}:
                    reasons.append(
                        "schema offset suspicion: target name candidate is numeric"
                    )

        if reasons:
            self.suspect_rows.append(
                {
                    "event": event_name,
                    "field_count": len(payload),
                    "signature": list(signature),
                    "reasons": reasons,
                    "raw": line,
                    "payload": normalize_sample(payload),
                }
            )

    def summarize_variant(self, variant_key):
        event_name, field_count = variant_key

        signatures = []

        for (sig_event, sig_count, signature), count in self.signature_counts.items():
            if sig_event != event_name or sig_count != field_count:
                continue

            signature_key = (sig_event, sig_count, signature)

            signatures.append(
                {
                    "count": count,
                    "signature": list(signature),
                    "samples": self.samples[signature_key],
                }
            )

        signatures.sort(
            key=lambda item: item["count"],
            reverse=True,
        )

        field_profiles = []

        for index in range(field_count):
            kind_counts = self.field_kind_counts[variant_key][index]
            value_counts = self.field_value_counts[variant_key][index]

            field_profiles.append(
                {
                    "idx": index,
                    "kinds": kind_counts.most_common(),
                    "top_values": value_counts.most_common(20),
                }
            )

        return {
            "event": event_name,
            "field_count": field_count,
            "count": self.variant_counts[variant_key],
            "field_profiles": field_profiles,
            "signatures": signatures,
        }

    def summarize(self):
        variants = []

        for variant_key, _count in self.variant_counts.most_common():
            variants.append(self.summarize_variant(variant_key))

        return {
            "total_lines_seen": self.total_lines,
            "event_counts": dict(self.event_counts),
            "variant_counts": [
                {
                    "event": event_name,
                    "field_count": field_count,
                    "count": count,
                }
                for (event_name, field_count), count
                in self.variant_counts.most_common()
            ],
            "variants": variants,
            "suspect_rows": self.suspect_rows,
        }


def parse_event_filter(raw: str | None) -> set[str]:
    if not raw:
        return set(DEFAULT_TARGET_EVENTS)

    return {
        item.strip()
        for item in raw.split(",")
        if item.strip()
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "logfile",
        type=Path,
    )

    parser.add_argument(
        "--events",
        type=str,
        default=None,
        help="Comma-separated event names to analyze. Defaults to common parser events.",
    )

    parser.add_argument(
        "--samples",
        type=int,
        default=3,
        help="Samples to keep per event/signature variant.",
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/event_variant_analysis.json"),
    )

    args = parser.parse_args()

    analyzer = EventVariantAnalyzer(
        target_events=parse_event_filter(args.events),
        max_samples=args.samples,
    )

    with open(args.logfile, "r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            analyzer.process_line(line)

    payload = analyzer.summarize()

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    print(f"Wrote analysis -> {args.output}")
    print()
    print(f"Total Lines Seen: {payload['total_lines_seen']}")
    print("Event Counts:")

    for event_name, count in sorted(payload["event_counts"].items()):
        print(f"  {event_name}: {count}")

    print()
    print("Top Variants:")

    for item in payload["variant_counts"][:25]:
        print(
            f"  {item['event']} fields={item['field_count']} count={item['count']}"
        )

    print()
    print(f"Suspect Rows: {len(payload['suspect_rows'])}")


if __name__ == "__main__":
    main()