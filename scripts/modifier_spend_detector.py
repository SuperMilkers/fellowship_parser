#!/usr/bin/env python3
"""Detect and classify modifier type-4 spends (Spiit) and correlate with casts.

Outputs CSV with per-ability statistics and a small markdown summary.
"""
import argparse
import csv
import json
from collections import defaultdict, deque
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


def safe_snap_value(s, key):
    if hasattr(s, key):
        return getattr(s, key)
    try:
        return s.get(key)
    except Exception:
        return None


def detect(input_paths, out_csv, out_md, window_s=2.0, min_samples=3):
    # track last seen value per guid+side
    last = {}
    # store ability casts per guid with timestamps
    casts = defaultdict(list)
    # stores classification counts per ability
    stats = defaultdict(lambda: defaultdict(int))
    spend_amounts = defaultdict(list)
    pre_levels = defaultdict(list)
    post_levels = defaultdict(list)

    for p in input_paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(p))
        except Exception as e:
            print(f"Skipping {p}: {e}")
            continue

        for ev in events:
            ts = iso_to_ts(ev.timestamp_raw) or 0

            # record casts
            if ev.event_name in ('ABILITY_CAST_SUCCESS', 'ABILITY_ACTIVATED', 'ABILITY_CHANNEL_SUCCESS', 'ABILITY_CAST_START'):
                guid = getattr(ev, 'source_guid', None)
                ability = getattr(ev, 'ability_name', None) or getattr(ev, 'effect_name', None) or ev.event_name
                casts[guid].append((ts, ability, ev))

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
                    key = guid, side
                    prev = last.get(key)
                    if prev is not None:
                        prev_ts, prev_val = prev
                        delta = mval - prev_val
                        # spend detection: abrupt drop
                        if prev_val > 0 and mval < prev_val * 0.5:
                            # classify
                            if mval <= 1.0:
                                cls = 'full_spend'
                            elif prev_val - mval > prev_val * 0.5:
                                cls = 'partial_spend'
                            else:
                                cls = 'other_spend'

                            # find recent cast for this guid within window
                            recent_cast = None
                            for c_ts, ability, evobj in reversed(casts.get(guid, [])):
                                if c_ts <= ts and ts - c_ts <= window_s:
                                    recent_cast = ability
                                    break

                            if recent_cast:
                                stats[recent_cast][cls] += 1
                                spend_amounts[recent_cast].append(prev_val - mval)
                                pre_levels[recent_cast].append(prev_val)
                                post_levels[recent_cast].append(mval)
                            else:
                                stats['__unknown__'][cls] += 1
                    last[key] = (ts, mval)

    # compute CSV rows
    rows = []
    for ability, counts in stats.items():
        total_casts = sum(counts.values())
        if total_casts < min_samples:
            continue
        full = counts.get('full_spend', 0)
        partial = counts.get('partial_spend', 0)
        other = counts.get('other_spend', 0)
        avg_spend = sum(spend_amounts.get(ability, [])) / len(spend_amounts.get(ability, [])) if spend_amounts.get(ability) else 0.0
        rows.append((ability, total_casts, full, partial, other, f"{avg_spend:.4f}", f"{(sum(pre_levels.get(ability,[]))/len(pre_levels.get(ability,[])) if pre_levels.get(ability) else 0.0):.4f}", f"{(sum(post_levels.get(ability,[]))/len(post_levels.get(ability,[])) if post_levels.get(ability) else 0.0):.4f}"))

    outp = Path(out_csv)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['ability','spend_events','full_spend','partial_spend','other_spend','avg_spend_amt','pre_mean','post_mean'])
        for r in sorted(rows, key=lambda x: x[1], reverse=True):
            w.writerow(r)

    md = Path(out_md)
    md.parent.mkdir(parents=True, exist_ok=True)
    summary = '# Modifier Spend Detector Summary\n\n'
    summary += f'Processed {len(input_paths)} files. CSV: {out_csv}\n\n'
    summary += 'Top abilities by spend events:\n'
    for r in sorted(rows, key=lambda x: x[1], reverse=True)[:20]:
        summary += f'- {r[0]}: spends={r[1]} full={r[2]} partial={r[3]} avg_spend={r[5]} pre_mean={r[6]} post_mean={r[7]}\n'

    md.write_text(summary, encoding='utf-8')
    print(f'Wrote {outp} and {md}')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', default='sample_logs')
    p.add_argument('--out_csv', default='outputs/modifier_spend_detector.csv')
    p.add_argument('--out_md', default='outputs/modifier_spend_detector.md')
    p.add_argument('--window', type=float, default=2.0)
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

    detect(paths, args.out_csv, args.out_md, window_s=args.window, min_samples=args.min_samples)


if __name__ == '__main__':
    main()
