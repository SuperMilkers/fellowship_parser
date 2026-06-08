#!/usr/bin/env python3
"""Reconstruct per-entity modifier type-4 timelines and export summaries.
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


def track(paths, out_dir='outputs/resource_timelines'):
    timelines = defaultdict(list)

    for p in paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(p))
        except Exception as e:
            print(f"Skipping {p}: {e}")
            continue

        for ev in events:
            ts = iso_to_ts(ev.timestamp_raw) or 0
            for side in ('source', 'target'):
                snap = getattr(ev, f'{side}_modifier_snapshot', None)
                if not snap:
                    continue
                guid = getattr(ev, f'{side}_guid', None)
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
                    timelines[guid].append((ts, mval, ev.event_name, getattr(ev, 'ability_name', None)))

    outdir = Path(out_dir)
    outdir.mkdir(parents=True, exist_ok=True)

    # write per-guid CSVs and summary
    summary = []
    for guid, entries in timelines.items():
        entries.sort()
        fname = outdir / f'{guid}.csv'
        with open(fname, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['ts','value','event','ability'])
            for ts, val, evname, ability in entries:
                w.writerow([ts, f"{val:.4f}", evname, ability or ''])

        vals = [v for _, v, _, _ in entries]
        if vals:
            mx = max(vals)
            mn = min(vals)
            avg = sum(vals)/len(vals)
            spends = sum(1 for i in range(1,len(vals)) if vals[i] < vals[i-1]*0.5 and vals[i-1]>0)
        else:
            mx=mn=avg=spends=0
        summary.append({'guid': guid, 'samples': len(vals), 'max': mx, 'min': mn, 'avg': avg, 'spends': spends})

    sumfile = outdir / 'summary.csv'
    with open(sumfile, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['guid','samples','max','min','avg','spends'])
        for s in sorted(summary, key=lambda x: x['samples'], reverse=True):
            w.writerow([s['guid'], s['samples'], f"{s['max']:.4f}", f"{s['min']:.4f}", f"{s['avg']:.4f}", s['spends']])

    print(f'Wrote timelines for {len(timelines)} guids to {outdir} and summary')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', default='sample_logs')
    p.add_argument('--out_dir', default='outputs/resource_timelines')
    args = p.parse_args()

    inpath = Path(args.input)
    paths = []
    if inpath.is_dir():
        for f in sorted(inpath.iterdir()):
            if f.is_file():
                paths.append(f)
    else:
        paths = [inpath]

    track(paths, out_dir=args.out_dir)


if __name__ == '__main__':
    main()
