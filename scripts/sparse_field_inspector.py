#!/usr/bin/env python3
"""Inspect sparsity and sentinel values for a field across events.

Usage: python sparse_field_inspector.py --field optional_sentinel_payload --event ABILITY_DAMAGE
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
    p.add_argument("--field", required=True)
    p.add_argument("--event", default=None)
    p.add_argument("--top", type=int, default=20)
    args = p.parse_args()

    parser = FellowshipLogParser()
    c = Counter()
    total = 0

    for ev in parser.parse_file(Path(args.log)):
        if args.event and ev.event_name != args.event:
            continue

        total += 1
        val = getattr(ev, args.field, None)

        # prefer decoded_fields mapping when available
        if val is None and getattr(ev, "decoded_fields", None):
            try:
                val = ev.decoded_fields.get(args.field)
            except Exception:
                val = None

        if val is None:
            # try raw fields heuristically
            try:
                idx = int(args.field.split("_")[-1])
            except Exception:
                idx = None

            if idx is not None and idx < len(ev.raw_fields):
                val = ev.raw_fields[idx]

        c[val] += 1

    print(f"field={args.field} event={args.event} samples={total}")
    for v, cnt in c.most_common(args.top):
        pct = cnt / total * 100 if total else 0
        print(f"{cnt:6d} ({pct:5.2f}%)  {v}")


if __name__ == "__main__":
    main()
