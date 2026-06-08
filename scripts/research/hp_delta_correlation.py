#!/usr/bin/env python3
"""Correlate reported primary_amount with observed HP delta for targets.

Prints simple Pearson correlation and sample rows.
"""
import argparse
from pathlib import Path
import sys
from math import sqrt

# prefer local repo imports over stdlib
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fellowship_parser.parser import FellowshipLogParser
from fellowship_parser.events import DamageEvent, HealEvent


def pearson(xs, ys):
    n = len(xs)
    if n == 0:
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    den_x = sqrt(sum((x - mean_x) ** 2 for x in xs))
    den_y = sqrt(sum((y - mean_y) ** 2 for y in ys))
    if den_x == 0 or den_y == 0:
        return 0.0
    return num / (den_x * den_y)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--log", default="sample_logs/combatlog.txt")
    p.add_argument("--window", type=int, default=5)
    args = p.parse_args()

    parser = FellowshipLogParser()

    last_hp = {}
    pairs = []  # (primary_amount, observed_delta)
    samples = []

    for ev in parser.parse_file(Path(args.log)):
        guid = getattr(ev, "target_guid", None)
        if guid is None:
            continue

        cur_hp = getattr(ev, "target_current_hp", None)

        # consider damage and heal events only
        if isinstance(ev, (DamageEvent, HealEvent)) and ev.primary_amount is not None and cur_hp is not None:

            prev = last_hp.get(guid)

            if prev is not None:
                observed_delta = prev - cur_hp  # positive = lost HP
                pairs.append((float(ev.primary_amount), float(observed_delta)))
                samples.append((ev.timestamp_raw, ev.event_name, guid, ev.primary_amount, observed_delta))

        # update last seen hp when available
        if cur_hp is not None:
            last_hp[guid] = float(cur_hp)

    if not pairs:
        print("No pairs found to correlate")
        return

    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]

    corr = pearson(xs, ys)

    print(f"samples={len(pairs)} correlation(primary_amount vs observed_delta)={corr:.4f}")
    print("Example rows: timestamp, event, guid, primary_amount, observed_delta")
    for row in samples[:10]:
        print(row)


if __name__ == "__main__":
    main()
