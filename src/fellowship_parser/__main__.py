from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import List

from .events import BaseEvent
from .parser import FellowshipLogParser


# ============================================================
# Helpers
# ============================================================


def print_banner():

    print()
    print("=" * 72)
    print(" Fellowship Log Parser")
    print("=" * 72)
    print()


def print_event_summary(events: List[BaseEvent]):

    counter = Counter(
        event.event_name
        for event in events
    )

    print()
    print("=== EVENT SUMMARY ===")
    print()

    for event_name, count in counter.most_common():
        print(f"{event_name:<32} {count:>10}")

    print()
    print(f"Total Events: {len(events)}")
    print()


def print_parser_stats(parser: FellowshipLogParser):

    print("=== PARSER STATS ===")
    print()
    print(f"Events Parsed:   {parser.event_counter}")
    print(f"Sequence Count:  {parser.sequence_counter}")
    print()


def export_json(
    events: List[BaseEvent],
    output_path: Path,
):

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    def normalize(value):

        if isinstance(value, set):
            return sorted(list(value))

        if isinstance(value, dict):
            return {
                str(k): normalize(v)
                for k, v in value.items()
            }

        if isinstance(value, (list, tuple)):
            return [normalize(v) for v in value]

        if hasattr(value, "__dict__"):
            return normalize(vars(value))

        return value

    serialized = [
        normalize(event.to_dict())
        for event in events
    ]

    with open(output_path, "w", encoding="utf-8") as handle:

        json.dump(
            serialized,
            handle,
            indent=2,
            default=str,
        )

    print(f"JSON exported -> {output_path}")



def print_sample_events(
    events: List[BaseEvent],
    limit: int = 5,
):

    print()
    print("=== SAMPLE EVENTS ===")
    print()

    for event in events[:limit]:

        variant = getattr(event, "variant", "unknown")

        print(
            f"[{event.sequence}] "
            f"{event.event_name} "
            f"(variant={variant})"
        )

    print()


# ============================================================
# Helper: Modifier and Lineage Summaries
# ============================================================

def print_modifier_summary(events: List[BaseEvent]):

    modifier_counter = Counter()

    for event in events:

        for attr in (
            "source_modifier_snapshot",
            "target_modifier_snapshot",
        ):

            snapshot = getattr(event, attr, None)

            if not snapshot:
                continue

            for modifier in snapshot:
                from .decoders.modifier_snapshot import parse_modifier_entry

                parsed = parse_modifier_entry(modifier)

                modifier_type = parsed.get("type")

                if modifier_type is not None:
                    modifier_counter[modifier_type] += 1

    print()
    print("=== MODIFIER SUMMARY ===")
    print()

    for modifier_type, count in modifier_counter.most_common():
        print(f"Type {modifier_type:<8} {count:>10}")

    print()


def print_lineage_summary(events: List[BaseEvent]):

    local_lineages = Counter()
    root_lineages = Counter()

    for event in events:

        local_id = getattr(event, "local_lineage_id", None)
        root_id = getattr(event, "root_lineage_id", None)

        if local_id is not None:
            local_lineages[local_id] += 1

        if root_id is not None:
            root_lineages[root_id] += 1

    print()
    print("=== LINEAGE SUMMARY ===")
    print()
    print(f"Unique Local Lineages: {len(local_lineages)}")
    print(f"Unique Root Lineages:  {len(root_lineages)}")
    print()


# ============================================================
# CLI
# ============================================================


def build_argument_parser() -> argparse.ArgumentParser:

    parser = argparse.ArgumentParser(
        description="Fellowship Combat Log Parser"
    )

    parser.add_argument(
        "logfile",
        type=str,
        nargs="?",
        default="sample_logs/combatlog.txt",
        help="Path to Fellowship combat log",
    )

    parser.add_argument(
        "--json",
        type=str,
        default=None,
        help="Export parsed events to JSON",
    )

    parser.add_argument(
        "--summary",
        action="store_true",
        help="Print event summary",
    )

    parser.add_argument(
        "--samples",
        action="store_true",
        help="Print sample parsed events",
    )

    parser.add_argument(
        "--event",
        type=str,
        default=None,
        help="Only keep events matching this event name",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of events to parse",
    )

    parser.add_argument(
        "--modifier-summary",
        action="store_true",
        help="Print modifier snapshot statistics",
    )

    parser.add_argument(
        "--lineage-summary",
        action="store_true",
        help="Print lineage tracking statistics",
    )

    return parser


# ============================================================
# Main
# ============================================================


def main():

    argument_parser = build_argument_parser()

    args = argument_parser.parse_args()

    log_path = Path(args.logfile)

    if not log_path.exists():
        raise FileNotFoundError(log_path)

    print_banner()

    parser = FellowshipLogParser()

    events: List[BaseEvent] = []

    print(f"Parsing log: {log_path}")
    print()

    for index, event in enumerate(parser.parse_file(log_path)):

        events.append(event)

        if args.event and event.event_name != args.event:
            continue

        if args.limit and index + 1 >= args.limit:
            break

    print(f"Parsed {len(events)} events")
    print()

    print_parser_stats(parser)

    if args.summary:
        print_event_summary(events)

    if args.samples:
        print_sample_events(events)

    if args.modifier_summary:
        print_modifier_summary(events)

    if args.lineage_summary:
        print_lineage_summary(events)

    if args.json:
        export_json(
            events,
            Path(args.json),
        )


if __name__ == "__main__":
    main()
