#!/usr/bin/env python3
"""Detect abrupt modifier snapshot resets/spends for chosen modifier types.

Example: python modifier_reset_detector.py --log tests/sample_logs/combatlog.txt --types 4
"""
import argparse
from collections import defaultdict
from pathlib import Path
import sys
from typing import List

# prefer local repo imports over stdlib
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fellowship_parser.parser import FellowshipLogParser


def extract_type(snapshot_list, t: int):
    if not snapshot_list:
        return None
    for s in snapshot_list:
        try:
            if getattr(s, 'modifier_type', None) == t:
                return float(getattr(s, 'value', 0))
        except Exception:
            continue
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--log", required=True)
    p.add_argument("--types", required=True)
    args = p.parse_args()

    types = [int(x) for x in args.types.split(",")]
    parser = FellowshipLogParser()

    last_values = defaultdict(dict)  # guid -> type -> last_value
    resets = defaultdict(list)

    for ev in parser.parse_file(Path(args.log)):
        guid = getattr(ev, 'source_guid', None) or getattr(ev, 'target_guid', None)
        if not guid:
            continue

        for t in types:
            v_src = extract_type(getattr(ev, 'source_modifier_snapshot', None), t)
            v_tgt = extract_type(getattr(ev, 'target_modifier_snapshot', None), t)

            for side, v in (('source', v_src), ('target', v_tgt)):
                if v is None:
                    continue
                prev = last_values[guid].get((t, side))
                if prev is not None:
                    if prev > 0 and v < prev * 0.5:
                        resets[(t, side)].append((guid, ev.timestamp_raw, ev.event_name, prev, v, ev.sequence))
                last_values[guid][(t, side)] = v

    # summary
    for key, items in resets.items():
        t, side = key
        print(f"modifier_type={t} side={side} resets_found={len(items)}")
        for sample in items[:10]:
            print(sample)


if __name__ == "__main__":
    main()
