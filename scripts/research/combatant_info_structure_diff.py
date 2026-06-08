#!/usr/bin/env python3
"""Analyze COMBATANT_INFO list structures and surface stable slots / shapes.
"""
import argparse
import csv
import json
from collections import defaultdict, Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from fellowship_parser.parser import FellowshipLogParser


def analyze(paths, out_csv, out_md):
    shapes = defaultdict(Counter)
    examples = defaultdict(list)

    for p in paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(p))
        except Exception as e:
            print(f"Skipping {p}: {e}")
            continue

        for ev in events:
            if ev.event_name != 'COMBATANT_INFO':
                continue
            guid = getattr(ev, 'combatant_guid', None)
            name = getattr(ev, 'combatant_name', None)
            # fields that commonly hold lists/JSON — prefer decoded_fields when available
            decoded = getattr(ev, 'decoded_fields', None)
            for fld in ('stats', 'talents', 'glyphs', 'equipment', 'active_effects'):
                if decoded is not None and fld in decoded:
                    val = decoded.get(fld)
                    if val is None:
                        shapes[fld]['__none__'] += 1
                        continue
                    # inspect python object shapes
                    if isinstance(val, (list, tuple)):
                        key = ('listobj', type(val).__name__, len(val))
                    elif isinstance(val, dict):
                        key = ('dict', type(val).__name__, len(val))
                    else:
                        key = ('scalar', 1)
                    shapes[fld][key] += 1
                    if len(examples[fld]) < 5:
                        examples[fld].append((guid, name, str(val)[:200]))
                else:
                    # legacy fallback: examine raw string field on event
                    val = getattr(ev, fld, None)
                    if val is None:
                        shapes[fld]['__none__'] += 1
                        continue
                    try:
                        parsed = json.loads(val)
                        key = ('json', type(parsed).__name__, len(parsed) if hasattr(parsed, '__len__') else 0)
                    except Exception:
                        # fallback: detect separators
                        if isinstance(val, str) and (',' in val or ';' in val):
                            parts = [p.strip() for p in val.replace(';', ',').split(',') if p.strip()]
                            key = ('list', len(parts))
                        else:
                            key = ('scalar', 1)
                    shapes[fld][key] += 1
                    if len(examples[fld]) < 5:
                        examples[fld].append((guid, name, val[:200]))

    outp = Path(out_csv)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['field','shape','count'])
        for fld, counter in shapes.items():
            for shape, cnt in counter.most_common():
                w.writerow([fld, json.dumps(shape, ensure_ascii=False), cnt])

    md = Path(out_md)
    md.parent.mkdir(parents=True, exist_ok=True)
    txt = '# Combatant Info Structure Diff\n\n'
    txt += f'Processed {len(paths)} files. CSV: {out_csv}\n\n'
    for fld, ex in examples.items():
        txt += f'## {fld} examples\n'
        for guid, name, snippet in ex:
            txt += f'- {guid} {name}: {snippet}\n'
        txt += '\n'

    md.write_text(txt, encoding='utf-8')
    print(f'Wrote {outp} and {md}')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', default='sample_logs')
    p.add_argument('--out_csv', default='outputs/combatant_info_shapes.csv')
    p.add_argument('--out_md', default='outputs/combatant_info_shapes.md')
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
