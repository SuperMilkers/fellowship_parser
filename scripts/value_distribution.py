#!/usr/bin/env python3
"""Print value distribution for a given event field.

Usage: python value_distribution.py \
    --event ABILITY_DAMAGE --field target_absorb_or_shield --top 20
"""
from collections import Counter
import argparse
from pathlib import Path
import sys

# prefer local repo imports over stdlib
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fellowship_parser.parser import FellowshipLogParser


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--log", default="sample_logs/combatlog.txt")
    p.add_argument("--event", required=True)
    p.add_argument("--field", required=True)
    p.add_argument("--index", type=int, default=None)
    p.add_argument("--top", type=int, default=20)
    args = p.parse_args()

    parser = FellowshipLogParser()
    counter = Counter()
    total = 0

    path = Path(args.log)

    for ev in parser.parse_file(path):
        if ev.event_name != args.event:
            continue

        total += 1

        # prefer attribute access
        value = getattr(ev, args.field, None)

        # prefer decoded_fields mapping when available
        if value is None and getattr(ev, "decoded_fields", None):
            try:
                value = ev.decoded_fields.get(args.field)
            except Exception:
                value = None

        if value is None and args.index is not None:
            try:
                value = ev.raw_fields[args.index]
            except Exception:
                value = None

        counter[value] += 1

    print(f"Event={args.event} field={args.field} total_samples={total}")
    for val, cnt in counter.most_common(args.top):
        pct = cnt / total * 100 if total else 0
        print(f"{cnt:6d} ({pct:5.2f}%)  {val}")


if __name__ == "__main__":
    main()
