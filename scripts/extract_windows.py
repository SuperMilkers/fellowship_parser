#!/usr/bin/env python3
"""Extract reproducible packet windows around detected events.

Criteria examples: modifier_reset_type4, nonzero_absorb, nonzero_aux, grievous_crit, ability_casts

Saves JSON windows under a target output directory, suitable for adding to sample_windows/.
"""
import argparse
import json
import sys
from pathlib import Path
from typing import List, Dict, Any

# prefer local repo imports
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fellowship_parser.parser import FellowshipLogParser
from fellowship_parser.events import DamageEvent, HealEvent


def load_events(path: Path) -> List[Any]:
    parser = FellowshipLogParser()
    return list(parser.parse_file(path))


def serialize_event(ev) -> Dict[str, Any]:
    d = ev.to_dict()
    # ensure raw_fields and decoded_fields are included
    d["raw_fields"] = ev.raw_fields
    if getattr(ev, "decoded_fields", None) is not None:
        d["decoded_fields"] = ev.decoded_fields

    def make_jsonable(o):
        import datetime
        from enum import Enum

        if o is None:
            return None
        if isinstance(o, (str, int, float, bool)):
            return o
        if isinstance(o, datetime.datetime):
            return o.isoformat()
        if isinstance(o, Enum):
            return str(o.value)
        if isinstance(o, dict):
            return {k: make_jsonable(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [make_jsonable(v) for v in o]
        # fallback to str for dataclasses/objects
        return str(o)

    return make_jsonable(d)


def find_modifier_type4_resets(events: List[Any]):
    from scripts.research.modifier_reset_detector import extract_type

    last_values = {}
    resets = []  # index positions

    for idx, ev in enumerate(events):
        guid = getattr(ev, 'target_guid', None) or getattr(ev, 'source_guid', None)
        if not guid:
            continue

        v_tgt = extract_type(getattr(ev, 'target_modifier_snapshot', None), 4)
        v_src = extract_type(getattr(ev, 'source_modifier_snapshot', None), 4)

        for side, v in (('target', v_tgt), ('source', v_src)):
            if v is None:
                continue
            prev = last_values.get((guid, side))
            if prev is not None and prev > 0 and v < prev * 0.5:
                resets.append((idx, guid, side))
            last_values[(guid, side)] = v

    return resets


def find_nonzero_absorb(events: List[Any]):
    idxs = []
    for i, ev in enumerate(events):
        v = getattr(ev, 'target_absorb_or_shield', None)
        if v is not None and float(v) != 0.0:
            idxs.append((i, getattr(ev, 'target_guid', None)))
    return idxs


def find_nonzero_aux(events: List[Any]):
    idxs = []
    for i, ev in enumerate(events):
        for attr in ('auxiliary_modifier_id', 'auxiliary_damage_payload', 'rare_auxiliary_payload'):
            v = getattr(ev, attr, None)
            if v is not None and v != 0:
                idxs.append((i, attr, v))
    return idxs


def find_grievous_crits(events: List[Any]):
    idxs = []
    for i, ev in enumerate(events):
        try:
            if getattr(ev, 'result', None) is not None and str(getattr(ev, 'result')) == 'GrievousCriticalStrike':
                idxs.append((i, getattr(ev, 'target_guid', None)))
        except Exception:
            continue
    return idxs


def find_ability_casts(events: List[Any], identifiers: List[str]):
    idxs = []
    for i, ev in enumerate(events):
        name = getattr(ev, 'ability_name', None)
        aid = getattr(ev, 'ability_id', None)
        if name and name in identifiers:
            idxs.append((i, 'name', name))
        elif aid and str(aid) in identifiers:
            idxs.append((i, 'id', aid))
    return idxs


def dump_windows(events: List[Any], hits: List, outdir: Path, window: int = 10):
    outdir.mkdir(parents=True, exist_ok=True)
    saved = 0

    for i, *rest in hits:
        start = max(0, i - window)
        end = min(len(events), i + window + 1)
        window_events = [serialize_event(ev) for ev in events[start:end]]
        meta = {
            'center_index': i,
            'start_index': start,
            'end_index': end,
            'match_meta': rest,
        }
        payload = {'meta': meta, 'events': window_events}
        fname = outdir / f'window_{saved:04d}.json'
        with open(fname, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, indent=2)
        saved += 1

    return saved


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--log', default='sample_logs/combatlog.txt')
    p.add_argument('--criterion', required=True, choices=['modifier_reset_type4','nonzero_absorb','nonzero_aux','grievous_crit','ability_casts'])
    p.add_argument('--out', default='sample_windows')
    p.add_argument('--window', type=int, default=10)
    p.add_argument('--ability_identifiers', default='')
    p.add_argument('--limit', type=int, default=200)
    args = p.parse_args()

    events = load_events(Path(args.log))

    if args.criterion == 'modifier_reset_type4':
        hits = find_modifier_type4_resets(events)
    elif args.criterion == 'nonzero_absorb':
        hits = find_nonzero_absorb(events)
    elif args.criterion == 'nonzero_aux':
        hits = find_nonzero_aux(events)
    elif args.criterion == 'grievous_crit':
        hits = find_grievous_crits(events)
    elif args.criterion == 'ability_casts':
        ids = [x.strip() for x in args.ability_identifiers.split(',') if x.strip()]
        hits = find_ability_casts(events, ids)
    else:
        hits = []

    outdir = Path(args.out) / args.criterion
    n = dump_windows(events, hits[:args.limit], outdir, window=args.window)
    print(f'saved {n} windows to {outdir}')


if __name__ == '__main__':
    main()
