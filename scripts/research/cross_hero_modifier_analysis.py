#!/usr/bin/env python3
"""Cross-hero analysis for modifier type 4 behavior.

Outputs CSV and markdown summaries grouping by inferred hero and ability.
"""
import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from math import sqrt
from pathlib import Path

# prefer local repo imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fellowship_parser.parser import FellowshipLogParser


def safe_mean(xs):
    return sum(xs) / len(xs) if xs else 0


def safe_std(xs):
    if not xs or len(xs) == 1:
        return 0.0
    m = safe_mean(xs)
    return (sum((x - m) ** 2 for x in xs) / len(xs)) ** 0.5


def load_hero_ability_map(path: Path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except Exception:
        return {}, {}
    # support structure where heroes are nested under 'heroes'
    if isinstance(data, dict) and 'heroes' in data:
        data = data['heroes']
    ability_to_hero = {}
    hero_info = {}
    for hero, meta in data.items():
        if not isinstance(meta, dict):
            continue
        hero_info[hero] = meta.get('id')
        abilities = meta.get('abilities', {})
        for aname, adef in abilities.items():
            ability_to_hero[aname] = hero
    return ability_to_hero, hero_info


def iso_to_ts(s: str):
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
    except Exception:
        return None


def parse_logs(paths, heroinfo_path: Path):
    ability_map, hero_info = load_hero_ability_map(heroinfo_path)

    samples_by_hero_ability = defaultdict(list)
    last_by_guid_side = {}
    resets_by_hero_ability = defaultdict(int)
    counts_by_hero = defaultdict(int)

    for p in paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(p))
        except Exception as e:
            print(f"Skipping {p}: {e}")
            continue

        for ev in events:
            ts = iso_to_ts(ev.timestamp_raw) or 0
            guid = getattr(ev, 'source_guid', None) or getattr(ev, 'target_guid', None)

            # inspect both source and target snapshots
            for side in ('source', 'target'):
                snap = getattr(ev, f'{side}_modifier_snapshot', None)
                if not snap:
                    continue
                # snapshots are list of ModifierSnapshot objects or dicts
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

                    ability = getattr(ev, 'ability_name', None) or getattr(ev, 'effect_name', None) or ev.event_name
                    hero = ability_map.get(ability, 'unknown')
                    key = (hero, ability)

                    samples_by_hero_ability[key].append(mval)
                    counts_by_hero[hero] += 1

                    # detect reset relative to last
                    last = last_by_guid_side.get((guid, side))
                    if last is not None and last > 0 and mval < last * 0.5:
                        resets_by_hero_ability[key] += 1
                    last_by_guid_side[(guid, side)] = mval

    return samples_by_hero_ability, resets_by_hero_ability, counts_by_hero


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', default='sample_logs', help='log file or directory')
    p.add_argument('--heroinfo', default='docs/heroinfo.json')
    p.add_argument('--out_csv', default='outputs/cross_hero_modifier4.csv')
    p.add_argument('--out_md', default='outputs/modifier_type4_behavior.md')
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

    samples, resets, counts_by_hero = parse_logs(paths, Path(args.heroinfo))

    # write CSV
    import csv
    outp = Path(args.out_csv)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(['hero','ability','samples','mean','std','resets','reset_rate'])
        for (hero, ability), vals in sorted(samples.items(), key=lambda x: len(x[1]), reverse=True):
            mean_v = safe_mean(vals)
            std_v = safe_std(vals)
            res = resets.get((hero, ability), 0)
            rate = res / len(vals) if vals else 0
            w.writerow([hero, ability, len(vals), f'{mean_v:.4f}', f'{std_v:.4f}', res, f'{rate:.4f}'])

    # update markdown summary with conservative notes
    md = Path(args.out_md)
    md.parent.mkdir(parents=True, exist_ok=True)
    content = md.read_text(encoding='utf-8') if md.exists() else '# Modifier Type 4 — Behavioral Model (Draft)\n\n'
    content += '\n\n## Cross-hero modifier type 4 summary\n'
    content += f'Analyzed {len(paths)} log files. CSV: {args.out_csv}\n\n'
    # include top few heroes
    rows = []
    for (hero, ability), vals in sorted(samples.items(), key=lambda x: len(x[1]), reverse=True)[:20]:
        mean_v = safe_mean(vals)
        std_v = safe_std(vals)
        res = resets.get((hero, ability), 0)
        rows.append(f'- **{hero}** / {ability}: samples={len(vals)}, mean={mean_v:.2f}, std={std_v:.2f}, resets={res}')

    content += '\n'.join(rows)
    md.write_text(content, encoding='utf-8')

    print(f'Wrote CSV {outp} and updated {md}')


if __name__ == '__main__':
    main()
