#!/usr/bin/env python3
"""Generate annotated markdown from JSON window files produced by extract_windows.py

Usage: annotate_windows.py --dir sample_windows/modifier_reset_type4 --out outputs/annotated_windows.md
"""
import argparse
import json
from pathlib import Path


def extract_type4_before_after(events):
    before = None
    after = None
    center_idx = len(events) // 2
    # search backward for last type4 value
    for i in range(center_idx - 1, -1, -1):
        ev = events[i]
        for s in ev.get('source_modifier_snapshot') or []:
            try:
                if int(s.get('modifier_type')) == 4:
                    before = float(s.get('value'))
                    raise StopIteration
            except Exception:
                continue
    # search forward for next type4 value
    for i in range(center_idx, len(events)):
        ev = events[i]
        for s in ev.get('target_modifier_snapshot') or []:
            try:
                if int(s.get('modifier_type')) == 4:
                    after = float(s.get('value'))
                    raise StopIteration
            except Exception:
                continue
    return before, after


def summarize_window(path: Path):
    data = json.loads(path.read_text(encoding='utf-8'))
    events = data.get('events', [])
    meta = data.get('meta', {})
    center = events[len(events) // 2]
    ability = center.get('ability_name') or center.get('ability_id') or 'N/A'
    before, after = extract_type4_before_after(events)
    reset = False
    if before is not None and after is not None and before > 0 and after < before * 0.5:
        reset = True

    lines = []
    lines.append(f"## Window: {path.name}")
    lines.append('')
    lines.append(f"**center_index**: {meta.get('center_index')}  ")
    lines.append(f"**ability**: {ability}  ")
    lines.append(f"**type4_before**: {before}  **type4_after**: {after}  **reset_detected**: {reset}  ")
    lines.append('')
    lines.append('### Center event (parsed)')
    lines.append('')
    for k in ['timestamp_raw','event_name','ability_name','ability_id','source_guid','target_guid','primary_amount','target_current_hp','target_absorb_or_shield']:
        lines.append(f"- **{k}**: {center.get(k)}")
    lines.append('')
    lines.append('### Raw window (parsed events)')
    lines.append('')
    for i, ev in enumerate(events):
        prefix = '->' if i == meta.get('center_index') - meta.get('start_index') else '  '
        lines.append(f"{prefix} {i+meta.get('start_index')}: {ev.get('timestamp_raw')} {ev.get('event_name')} {ev.get('raw_fields')}")

    lines.append('\n---\n')
    return '\n'.join(lines)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--dir', default='sample_windows/modifier_reset_type4')
    p.add_argument('--out', default='outputs/annotated_windows.md')
    p.add_argument('--limit', type=int, default=20)
    args = p.parse_args()

    d = Path(args.dir)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    files = sorted([p for p in d.iterdir() if p.suffix == '.json'])[:args.limit]
    md_lines = [f"# Annotated windows from {d}\n"]

    for f in files:
        md_lines.append(summarize_window(f))

    out.write_text('\n'.join(md_lines), encoding='utf-8')
    print(f'wrote {out} with {len(files)} windows')


if __name__ == '__main__':
    main()
