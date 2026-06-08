#!/usr/bin/env python3
"""Classify auxiliary payloads and correlate with abilities/events.

Outputs CSV summarizing auxiliary_modifier_id, auxiliary_damage_payload, rare_auxiliary_payload occurrences,
their co-occurrence with abilities and basic value statistics.
"""
import argparse
import csv
import json
from collections import defaultdict, Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fellowship_parser.parser import FellowshipLogParser


def scan(paths, out_csv, out_md, min_samples=5):
    stats = defaultdict(lambda: Counter())
    samples = defaultdict(list)
    ability_map = defaultdict(Counter)

    for p in paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(p))
        except Exception as e:
            print(f"Skipping {p}: {e}")
            continue

        for ev in events:
            ability = getattr(ev, 'ability_name', None) or getattr(ev, 'effect_name', None) or ev.event_name
            for fld in ('auxiliary_modifier_id','auxiliary_damage_payload','rare_auxiliary_payload','optional_sentinel_payload'):
                val = getattr(ev, fld, None)
                if val is None:
                    continue
                stats[fld][val] += 1
                samples[fld].append(val)
                ability_map[(fld, val)][ability] += 1

    # write CSV per field: value,count,top_abilities
    outp = Path(out_csv)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['field','value','count','top_abilities'])
        for fld, counter in stats.items():
            for val, cnt in counter.most_common():
                top = ability_map.get((fld,val),{})
                tops = ';'.join([f'{a}:{c}' for a,c in top.most_common(5)])
                w.writerow([fld, val, cnt, tops])

    # summary md
    md = Path(out_md)
    md.parent.mkdir(parents=True, exist_ok=True)
    s = '# Auxiliary Payload Classifier\n\n'
    s += f'Processed {len(paths)} files. CSV: {out_csv}\n\n'
    for fld, counter in stats.items():
        s += f'## {fld}\n'
        total = sum(counter.values())
        s += f'- Unique values: {len(counter)}; total occurrences: {total}\n'
        for val, cnt in counter.most_common(10):
            s += f'  - {val}: {cnt} occurrences; top abilities: {ability_map.get((fld,val)).most_common(3)}\n'
        s += '\n'
    md.write_text(s, encoding='utf-8')
    print(f'Wrote {outp} and {md}')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--out_csv', default='outputs/auxiliary_payloads.csv')
    p.add_argument('--out_md', default='outputs/auxiliary_payloads.md')
    args = p.parse_args()

    inpath = Path(args.input)
    paths = []
    if inpath.is_dir():
        for f in sorted(inpath.iterdir()):
            if f.is_file():
                paths.append(f)
    else:
        paths = [inpath]

    scan(paths, args.out_csv, args.out_md)


if __name__ == '__main__':
    main()
