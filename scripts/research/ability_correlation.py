#!/usr/bin/env python3
"""Correlate ability casts with modifier resets and other signals.

Produces ranked probabilities of resets occurring within a time window after an ability cast.
"""
import argparse
import sys
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path

# prefer local repo imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fellowship_parser.parser import FellowshipLogParser
from scripts.research.modifier_reset_detector import extract_type


def iso_to_ts(s: str):
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
    except Exception:
        return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True, help='log file or directory of logs')
    p.add_argument('--window', type=float, default=1.0, help='seconds after cast to consider')
    p.add_argument('--ability_identifiers', required=True, help='comma-separated ability names or ids')
    p.add_argument('--min_samples', type=int, default=10, help='minimum casts per ability to consider')
    p.add_argument('--out_csv', default='outputs/ability_correlation.csv', help='output CSV path')
    p.add_argument('--out_md', default='outputs/ability_correlation.md', help='output markdown summary')
    args = p.parse_args()

    ids = [x.strip() for x in args.ability_identifiers.split(',') if x.strip()]

    inpath = Path(args.input)
    log_paths = []
    if inpath.is_dir():
        for p in sorted(inpath.iterdir()):
            if p.is_file():
                log_paths.append(p)
    elif inpath.is_file():
        log_paths = [inpath]
    else:
        print('input path not found')
        return

    aggregate_casts = defaultdict(int)
    aggregate_triggers = defaultdict(int)
    per_log_proportions = defaultdict(list)

    for logp in log_paths:
        parser = FellowshipLogParser()
        try:
            events = list(parser.parse_file(logp))
        except Exception as e:
            print(f"Skipping {logp}: parse error: {e}")
            continue

        casts = []
        for i, ev in enumerate(events):
            name = getattr(ev, 'ability_name', None)
            aid = getattr(ev, 'ability_id', None)
            if (name and name in ids) or (aid and str(aid) in ids):
                ts = iso_to_ts(ev.timestamp_raw) or 0
                guid = getattr(ev, 'source_guid', None) or getattr(ev, 'target_guid', None)
                casts.append((i, ts, guid, name or aid))

        resets = []
        last_vals = {}
        for i, ev in enumerate(events):
            guid = getattr(ev, 'target_guid', None) or getattr(ev, 'source_guid', None)
            if not guid:
                continue
            v_tgt = extract_type(getattr(ev, 'target_modifier_snapshot', None), 4)
            v_src = extract_type(getattr(ev, 'source_modifier_snapshot', None), 4)
            ts = iso_to_ts(ev.timestamp_raw) or 0
            for side, v in (('target', v_tgt), ('source', v_src)):
                if v is None:
                    continue
                prev = last_vals.get((guid, side))
                if prev is not None and prev > 0 and v < prev * 0.5:
                    resets.append((i, ts, guid, side))
                last_vals[(guid, side)] = v

        resets_by_guid = defaultdict(list)
        for idx, ts, guid, side in resets:
            resets_by_guid[guid].append((idx, ts, side))

        cast_count = Counter()
        cast_triggered = Counter()
        for idx, ts, guid, ability in casts:
            cast_count[ability] += 1
            if guid in resets_by_guid:
                for r_idx, r_ts, side in resets_by_guid[guid]:
                    if 0 <= r_ts - ts <= args.window:
                        cast_triggered[ability] += 1
                        break

        for ability in cast_count:
            total = cast_count[ability]
            triggered = cast_triggered.get(ability, 0)
            prop = triggered / total if total else 0
            aggregate_casts[ability] += total
            aggregate_triggers[ability] += triggered
            per_log_proportions[ability].append(prop)

    # write CSV
    import csv
    from statistics import mean, pstdev
    with open(args.out_csv, 'w', newline='', encoding='utf-8') as fh:
        writer = csv.writer(fh)
        writer.writerow(['ability','total_casts','total_triggers','P(reset|cast)','logs_sampled','mean_prop','std_prop'])
        for ability in sorted(aggregate_casts.keys(), key=lambda a: (aggregate_triggers[a]/max(1,aggregate_casts[a])), reverse=True):
            total = aggregate_casts[ability]
            triggers = aggregate_triggers[ability]
            props = per_log_proportions.get(ability, [])
            mean_p = mean(props) if props else 0
            std_p = pstdev(props) if len(props) > 1 else 0
            p_overall = triggers / total if total else 0
            writer.writerow([ability, total, triggers, f'{p_overall:.6f}', len(props), f'{mean_p:.6f}', f'{std_p:.6f}'])

    def confidence_label(total_casts, std_p):
        if total_casts < args.min_samples:
            return 'insufficient_samples'
        if std_p < 0.05 and total_casts >= args.min_samples:
            return 'high_confidence'
        if std_p < 0.15:
            return 'moderate_confidence'
        return 'low_confidence'

    with open(args.out_md, 'w', encoding='utf-8') as md:
        md.write('# Ability → Modifier Reset Correlation Summary\n\n')
        md.write(f'Logs analyzed: {len(log_paths)}\n\n')
        md.write('|ability|total_casts|total_triggers|P(reset|cast)|mean_prop_per_log|std_prop_per_log|confidence|\n')
        md.write('|-|-:|-:|-:|-:|-:|-:|\n')
        for ability in sorted(aggregate_casts.keys(), key=lambda a: (aggregate_triggers[a]/max(1,aggregate_casts[a])), reverse=True):
            total = aggregate_casts[ability]
            triggers = aggregate_triggers[ability]
            props = per_log_proportions.get(ability, [])
            mean_p = mean(props) if props else 0
            std_p = pstdev(props) if len(props) > 1 else 0
            p_overall = triggers / total if total else 0
            conf = confidence_label(total, std_p)
            md.write(f'|{ability}|{total}|{triggers}|{p_overall:.4f}|{mean_p:.4f}|{std_p:.4f}|{conf}|\n')

    print(f'Wrote CSV {args.out_csv} and markdown {args.out_md}')


if __name__ == '__main__':
    main()
