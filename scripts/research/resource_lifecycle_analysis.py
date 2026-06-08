#!/usr/bin/env python3
"""Resource lifecycle analysis for modifier type 4 (Spiit) across logs.

Scans logs, finds modifier type 4 snapshots, tracks per-guid value changes,
and aggregates generation/spend statistics grouped by hero, ability, and source file.
"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
import sys

# prefer local repo imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fellowship_parser.parser import FellowshipLogParser


def iso_to_ts(s):
    from datetime import datetime
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
    except Exception:
        return None


def analyze(paths, heroinfo_path=None, min_samples=3):
    hero_map = {}
    if heroinfo_path:
        try:
            data = json.loads(Path(heroinfo_path).read_text(encoding='utf-8'))
            if isinstance(data, dict) and 'heroes' in data:
                data = data['heroes']
            for h, meta in (data or {}).items():
                for aname in (meta.get('abilities') or {}).keys():
                    hero_map[aname] = h
        except Exception:
            pass

    per_group = defaultdict(lambda: {
        'gens': [],
        'spends': [],
        'pre_levels': [],
        'post_levels': [],
        'samples': 0,
        'logs': defaultdict(int),
    })

    total_seen = 0
    for p in paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(p))
        except Exception as e:
            print(f"Skipping {p}: {e}")
            continue

        # (no-op) parsed events for this file

        last_by_guid_side = {}

        for ev in events:
            ts = iso_to_ts(getattr(ev, 'timestamp_raw', None)) or 0
            logfile = Path(p).name

            for side in ('source', 'target'):
                snap = getattr(ev, f"{side}_modifier_snapshot", None)
                if not snap:
                    continue
                for s in snap:
                    # safe attribute/dict access without evaluating a dict.get on dataclass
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

                    total_seen += 1

                    ability = getattr(ev, 'ability_name', None) or getattr(ev, 'effect_name', None) or ev.event_name
                    hero = hero_map.get(ability, 'unknown')
                    group = (hero, ability)

                    per_group[group]['samples'] += 1
                    per_group[group]['logs'][logfile] += 1

                    last = last_by_guid_side.get((getattr(ev, f'{side}_guid', None), side))
                    if last is not None:
                        delta = mval - last
                        if delta > 0:
                            per_group[group]['gens'].append(delta)
                        elif last > 0 and mval < last * 0.5:
                            # treat as spend/reset
                            per_group[group]['spends'].append(last - mval)
                            per_group[group]['pre_levels'].append(last)
                            per_group[group]['post_levels'].append(mval)
                    last_by_guid_side[(getattr(ev, f'{side}_guid', None), side)] = mval

    # debug: report raw groups collected
    print(f'Observed {total_seen} type-4 snapshots across input')
    print(f'Collected {len(per_group)} raw groups (hero,ability)')

    # compute aggregates
    rows = []
    for (hero, ability), stats in per_group.items():
        if stats['samples'] < min_samples:
            continue
        import math
        gens = stats['gens']
        spends = stats['spends']
        def mean(xs):
            return sum(xs)/len(xs) if xs else 0.0
        def std(xs):
            if not xs or len(xs)==1: return 0.0
            m=mean(xs)
            return math.sqrt(sum((x-m)**2 for x in xs)/len(xs))

        rows.append({
            'hero': hero,
            'ability': ability,
            'logs_count': len(stats['logs']),
            'log_samples': dict(stats['logs']),
            'samples': stats['samples'],
            'gen_mean': mean(gens),
            'gen_std': std(gens),
            'spend_mean': mean(spends),
            'spend_std': std(spends),
            'pre_mean': mean(stats['pre_levels']),
            'post_mean': mean(stats['post_levels']),
        })

    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', default='sample_logs', help='log file or directory')
    p.add_argument('--heroinfo', default='docs/heroinfo.json')
    p.add_argument('--out_csv', default='outputs/resource_lifecycle.csv')
    p.add_argument('--min_samples', type=int, default=3)
    args = p.parse_args()

    inpath = Path(args.input)
    paths = []
    if inpath.is_dir():
        for f in sorted(inpath.iterdir()):
            if f.is_file():
                paths.append(f)
    elif inpath.is_file():
        paths = [inpath]
    else:
        print('input not found')
        return

    rows = analyze(paths, heroinfo_path=args.heroinfo, min_samples=args.min_samples)

    outp = Path(args.out_csv)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['hero','ability','logs_count','samples','gen_mean','gen_std','spend_mean','spend_std','pre_mean','post_mean','per_log_samples'])
        for r in rows:
            per_log = json.dumps(r.get('log_samples', {}), ensure_ascii=False)
            w.writerow([r['hero'], r['ability'], r.get('logs_count', 0), r['samples'], f"{r['gen_mean']:.4f}", f"{r['gen_std']:.4f}", f"{r['spend_mean']:.4f}", f"{r['spend_std']:.4f}", f"{r['pre_mean']:.4f}", f"{r['post_mean']:.4f}", per_log])

    print(f'Wrote {outp} ({len(rows)} groups)')


if __name__ == '__main__':
    main()
