#!/usr/bin/env python3
"""Compute field co-occurrence counts across events to map related mechanics.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fellowship_parser.parser import FellowshipLogParser


def analyze(paths, out_csv):
    fields = ['auxiliary_modifier_id','auxiliary_damage_payload','rare_auxiliary_payload','optional_sentinel_payload','target_absorb_or_shield','unknown_int','source_modifier_snapshot','target_modifier_snapshot']
    idx = {f:i for i,f in enumerate(fields)}
    matrix = [[0]*len(fields) for _ in fields]

    for p in paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(p))
        except Exception as e:
            print(f"Skipping {p}: {e}")
            continue

        for ev in events:
            present = set()
            for f in fields:
                v = getattr(ev, f, None)
                if v is None:
                    continue
                # consider non-empty snapshots as present
                if f.endswith('_snapshot'):
                    if v:
                        present.add(f)
                else:
                    present.add(f)

            for a in present:
                for b in present:
                    matrix[idx[a]][idx[b]] += 1

    outp = Path(out_csv)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['field']+fields)
        for i,f in enumerate(fields):
            w.writerow([f]+matrix[i])

    print(f'Wrote {outp}')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', default='sample_logs')
    p.add_argument('--out_csv', default='outputs/field_cooccurrence.csv')
    args = p.parse_args()

    inpath = Path(args.input)
    paths = []
    if inpath.is_dir():
        for f in sorted(inpath.iterdir()):
            if f.is_file():
                paths.append(f)
    else:
        paths = [inpath]

    analyze(paths, args.out_csv)


if __name__ == '__main__':
    main()
