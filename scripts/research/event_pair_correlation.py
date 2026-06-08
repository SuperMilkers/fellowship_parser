#!/usr/bin/env python3
"""Compute conditional co-occurrence probability P(B | A) for events on same GUID.

Usage: event_pair_correlation.py --a ABILITY_DAMAGE --b ABILITY_HEAL --window 1.0
"""
import argparse
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import sys

# prefer local repo imports over stdlib
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fellowship_parser.parser import FellowshipLogParser


def iso_to_ts(s: str):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--log", default="sample_logs/combatlog.txt")
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--window", type=float, default=1.0)
    args = p.parse_args()

    parser = FellowshipLogParser()

    last_a = {}  # guid -> last timestamp of A
    counts = defaultdict(int)
    total_a = 0

    for ev in parser.parse_file(Path(args.log)):
        guid = getattr(ev, 'target_guid', None) or getattr(ev, 'source_guid', None)
        if not guid:
            continue

        ts = iso_to_ts(ev.timestamp_raw) or 0

        if ev.event_name == args.a:
            last_a[guid] = ts
            total_a += 1

        if ev.event_name == args.b:
            last = last_a.get(guid)
            if last is not None and 0 <= ts - last <= args.window:
                counts[guid] += 1

    paired = sum(1 for v in counts.values() if v > 0)
    print(f"total_A={total_a} GUIDs_with_B_within_window={paired} conditional_P={paired / total_a if total_a else 0:.4f}")


if __name__ == "__main__":
    main()
