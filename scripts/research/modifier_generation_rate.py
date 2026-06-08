#!/usr/bin/env python3
"""Compute generation rates for modifier type 4 and attribute gains to abilities or passive.
"""
import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fellowship_parser.parser import FellowshipLogParser


def iso_to_ts(s):
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
    except Exception:
        return None


def detect_gains(paths, heroinfo=None, attribution_window=1.0, min_samples=3):
    last = {}
    casts = defaultdict(list)
    gains_by_ability = defaultdict(list)
    passive_gains = []

    for p in paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(p))
        except Exception as e:
            print(f"Skipping {p}: {e}")
            continue

        for ev in events:
            ts = iso_to_ts(ev.timestamp_raw) or 0
            if ev.event_name in ('ABILITY_CAST_SUCCESS', 'ABILITY_ACTIVATED', 'ABILITY_CHANNEL_SUCCESS', 'ABILITY_CAST_START'):
                guid = getattr(ev, 'source_guid', None)
                ability = getattr(ev, 'ability_name', None) or getattr(ev, 'effect_name', None) or ev.event_name
                casts[guid].append((ts, ability))

            for side in ('source', 'target'):
                snap = getattr(ev, f'{side}_modifier_snapshot', None)
                if not snap:
                    continue
                for s in snap:
                    try:
                        if hasattr(s, 'modifier_type'):
                            mtype = int(s.modifier_type)
                        else:
                            mtype = int(s.get('modifier_type'))
                        if hasattr(s, 'value'):
                            mval = float(s.value)
                        else:
                            mval = float(s.get('value'))
                    except Exception:
                        continue
                    if mtype != 4:
                        continue

                    guid = getattr(ev, f'{side}_guid', None)
                    key = (guid, side)
                    prev = last.get(key)
                    if prev is not None:
                        prev_ts, prev_val = prev
                        delta = mval - prev_val
                        if delta > 0:
                            # attribute to recent ability if within attribution_window
                            recent = None
                            for c_ts, ability in reversed(casts.get(guid, [])):
                                if c_ts <= ts and ts - c_ts <= attribution_window:
                                    recent = ability
                                    break
                            if recent:
                                gains_by_ability[recent].append(delta)
                            else:
                                passive_gains.append(delta)
                    last[key] = (ts, mval)

    rows = []
    import math
    for ability, vals in gains_by_ability.items():
        if len(vals) < min_samples:
            continue
        m = sum(vals)/len(vals)
        s = math.sqrt(sum((x-m)**2 for x in vals)/len(vals)) if len(vals)>1 else 0.0
        rows.append((ability, len(vals), f"{m:.4f}", f"{s:.4f}"))

    # passive stats
    passive_mean = sum(passive_gains)/len(passive_gains) if passive_gains else 0.0

    return rows, (len(passive_gains), passive_mean)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', default='sample_logs')
    p.add_argument('--out_csv', default='outputs/modifier_generation_rate.csv')
    p.add_argument('--out_md', default='outputs/modifier_generation_rate.md')
    p.add_argument('--min_samples', type=int, default=3)
    args = p.parse_args()

    inpath = Path(args.input)
    paths = []
    if inpath.is_dir():
        for f in sorted(inpath.iterdir()):
            if f.is_file():
                paths.append(f)
    else:
        paths = [inpath]

    rows, passive = detect_gains(paths, min_samples=args.min_samples)

    outp = Path(args.out_csv)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['ability','gain_events','gain_mean','gain_std'])
        for r in sorted(rows, key=lambda x: x[1], reverse=True):
            w.writerow(r)

    md = Path(args.out_md)
    md.parent.mkdir(parents=True, exist_ok=True)
    content = '# Modifier Generation Rate\n\n'
    content += f'Passive gains: count={passive[0]}, mean={passive[1]:.4f}\n\n'
    content += 'Top abilities by gain event count:\n'
    for r in sorted(rows, key=lambda x: x[1], reverse=True)[:30]:
        content += f'- {r[0]}: events={r[1]}, mean={r[2]}, std={r[3]}\n'

    md.write_text(content, encoding='utf-8')
    print(f'Wrote {outp} and {md}')


if __name__ == '__main__':
    main()
