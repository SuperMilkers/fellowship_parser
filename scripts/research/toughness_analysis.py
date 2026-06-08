#!/usr/bin/env python3
"""Focused analysis for Helena Toughness mechanics.

Supply a list of ability names/ids to analyze; script will summarize modifier snapshot changes,
absorb/shield telemetry, and HP/resource deltas around casts.
"""
import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

# prefer local repo imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fellowship_parser.parser import FellowshipLogParser


def iso_to_ts(s: str):
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
    except Exception:
        return None


def analyze(log_path: Path, ability_identifiers, window_seconds=2.0):
    parser = FellowshipLogParser()
    events = list(parser.parse_file(log_path))

    # find casts
    casts = []
    for i, ev in enumerate(events):
        name = getattr(ev, 'ability_name', None)
        aid = getattr(ev, 'ability_id', None)
        key = name or str(aid)
        if key in ability_identifiers:
            casts.append((i, iso_to_ts(ev.timestamp_raw) or 0, ev))

    results = []

    for idx, ts, ev in casts:
        guid = getattr(ev, 'source_guid', None) or getattr(ev, 'target_guid', None)
        # collect events in time window
        window = []
        # scan forward for window_seconds
        j = idx
        while j < len(events):
            e = events[j]
            t = iso_to_ts(e.timestamp_raw) or 0
            if t - ts > window_seconds:
                break
            window.append(e)
            j += 1

        # analyze modifier snapshots and absorb deltas
        snapshots = []
        absorbs = []
        hp_changes = []
        for e in window:
            snapshots.append({
                'source_mod': getattr(e, 'source_modifier_snapshot', None),
                'target_mod': getattr(e, 'target_modifier_snapshot', None),
            })
            a = getattr(e, 'target_absorb_or_shield', None)
            if a is not None and float(a) != 0.0:
            from fellowship_parser.parser import FellowshipLogParser
            hp = getattr(e, 'target_current_hp', None)
            if hp is not None:
                hp_changes.append((e.timestamp_raw, hp, e.event_name))

        results.append({
            'cast_index': idx,
            'cast_event': ev.to_dict(),
            'snapshots': snapshots,
            'absorbs': absorbs,
            'hp_samples': hp_changes,
        })

    return results


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--log', default='sample_logs/combatlog.txt')
    p.add_argument('--abilities', required=True, help='comma-separated ability names or ids')
    p.add_argument('--out', default='outputs/toughness')
    p.add_argument('--window', type=float, default=2.0)
    args = p.parse_args()

    ids = [x.strip() for x in args.abilities.split(',') if x.strip()]
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    results = analyze(Path(args.log), ids, window_seconds=args.window)

    summary = {'abilities': ids, 'count_casts': len(results)}
    with open(outdir / 'summary.json', 'w', encoding='utf-8') as fh:
        json.dump(summary, fh, indent=2)

    for i, r in enumerate(results[:200]):
        with open(outdir / f'cast_{i:03d}.json', 'w', encoding='utf-8') as fh:
            json.dump(r, fh, default=str, indent=2)

    print(f'saved {len(results)} cast analyses to {outdir}')


if __name__ == '__main__':
    main()
