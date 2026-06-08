#!/usr/bin/env python3
"""Analyze `target_absorb_or_shield` lifecycle: increases, decreases, and correlations with barrier abilities.
"""
import argparse
import csv
from collections import defaultdict, Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fellowship_parser.parser import FellowshipLogParser


def analyze(paths, out_csv, out_md, min_samples=5):
    per_guid = defaultdict(list)
    ability_correl = defaultdict(Counter)
    hp_impacts = defaultdict(list)

    for p in paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(p))
        except Exception as e:
            print(f"Skipping {p}: {e}")
            continue

        for ev in events:
            for side in ('target', 'source'):
                val = getattr(ev, 'target_absorb_or_shield', None) if side=='target' else getattr(ev, 'source_absorb_or_shield', None)
                guid = getattr(ev, f'{side}_guid', None)
                if val is None or guid is None:
                    continue
                per_guid[guid].append((ev.timestamp_raw, float(val), ev.event_name, getattr(ev, 'ability_name', None), getattr(ev, 'primary_amount', None)))

    # compute deltas and correlate with nearby ability events
    rows = []
    for guid, entries in per_guid.items():
        if len(entries) < min_samples:
            continue
        # sort by timestamp string (ISO)
        entries.sort()
        deltas = []
        increases=0
        decreases=0
        for i in range(1, len(entries)):
            prev_ts, prev_val, _, prev_ability, _ = entries[i-1]
            ts, val, evname, ability, primary = entries[i]
            d = val - prev_val
            deltas.append(d)
            if d>0: increases+=1
            if d<0: decreases+=1
            if ability:
                if d>0:
                    ability_correl[ability]['increase'] += 1
                elif d<0:
                    ability_correl[ability]['decrease'] += 1
            if primary is not None:
                hp_impacts[guid].append((d, primary))

        rows.append((guid, len(entries), increases, decreases, sum(deltas)/len(deltas) if deltas else 0.0))

    outp = Path(out_csv)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['guid','samples','increases','decreases','mean_delta'])
        for r in sorted(rows, key=lambda x: x[1], reverse=True):
            w.writerow(r)

    md = Path(out_md)
    md.parent.mkdir(parents=True, exist_ok=True)
    txt = '# Absorb Lifecycle Analysis\n\n'
    txt += f'Processed {len(paths)} files. CSV: {out_csv}\n\n'
    txt += 'Top ability correlations (increase/decrease counts):\n'
    for ability, cnt in sorted(ability_correl.items(), key=lambda x: sum(x[1].values()), reverse=True)[:30]:
        txt += f'- {ability}: {dict(cnt)}\n'

    md.write_text(txt, encoding='utf-8')
    print(f'Wrote {outp} and {md}')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--out_csv', default='outputs/absorb_lifecycle.csv')
    p.add_argument('--out_md', default='outputs/absorb_lifecycle.md')
    args = p.parse_args()

    inpath = Path(args.input)
    paths = []
    if inpath.is_dir():
        for f in sorted(inpath.iterdir()):
            if f.is_file():
                paths.append(f)
    else:
        paths = [inpath]

    analyze(paths, args.out_csv, args.out_md)


if __name__ == '__main__':
    main()
