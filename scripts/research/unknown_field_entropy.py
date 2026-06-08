#!/usr/bin/env python3
"""Compute value distributions and entropy for selected unknown fields.
"""
import argparse
import csv
import math
from collections import defaultdict, Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fellowship_parser.parser import FellowshipLogParser


def entropy(counter: Counter):
    total = sum(counter.values())
    if total == 0:
        return 0.0
    e = 0.0
    for v in counter.values():
        p = v/total
        e -= p * math.log2(p)
    return e


def analyze(paths, out_csv, fields=None):
    counter_map = {f: Counter() for f in (fields or ['unknown_int','optional_sentinel_payload','rare_auxiliary_payload'])}

    for p in paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(p))
        except Exception as e:
            print(f"Skipping {p}: {e}")
            continue

        for ev in events:
            for f in counter_map.keys():
                v = getattr(ev, f, None)
                if v is None:
                    counter_map[f]['__none__'] += 1
                else:
                    counter_map[f][str(v)] += 1

    outp = Path(out_csv)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['field','entropy','unique_values','total_samples','top_values'])
        for f, cnt in counter_map.items():
            e = entropy(cnt)
            total = sum(cnt.values())
            uniq = len(cnt)
            top = ';'.join([f'{k}:{v}' for k,v in cnt.most_common(10)])
            w.writerow([f, f"{e:.4f}", uniq, total, top])

    print(f'Wrote {outp}')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', default='sample_logs')
    p.add_argument('--out_csv', default='outputs/unknown_field_entropy.csv')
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
