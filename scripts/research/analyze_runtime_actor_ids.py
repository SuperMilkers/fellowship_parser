

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json


TARGET_EVENTS = {
    "ABILITY_DAMAGE",
    "ABILITY_HEAL",
}

RUNTIME_FIELDS = {
    "source_runtime_id": 17,
    "source_state_counter": 18,
    "target_runtime_id": 24,
    "target_state_counter": 25,
}


def safe_get(parts, index, default=""):
    if index < len(parts):
        return parts[index]
    return default


def safe_float(value):
    try:
        return float(value)
    except Exception:
        return None


def normalize_numeric_id(value):
    parsed = safe_float(value)

    if parsed is None:
        return None

    return str(int(parsed))


def actor_type(guid: str) -> str:
    if guid.startswith("Player-"):
        return "player"

    if guid.startswith("Npc-"):
        return "npc"

    if guid.startswith("Environment-"):
        return "environment"

    if not guid:
        return "unknown"

    return "other"


def summarize_counter_progression(values):
    numeric = [value for value in values if value is not None]

    if not numeric:
        return {
            "count": 0,
            "min": None,
            "max": None,
            "monotonic_increases": 0,
            "decreases": 0,
            "resets_to_zero": 0,
            "top_deltas": [],
        }

    deltas = []
    decreases = 0
    resets_to_zero = 0
    monotonic_increases = 0

    for previous, current in zip(numeric, numeric[1:]):
        delta = current - previous
        deltas.append(delta)

        if delta > 0:
            monotonic_increases += 1
        elif delta < 0:
            decreases += 1

        if current == 0 and previous != 0:
            resets_to_zero += 1

    return {
        "count": len(numeric),
        "min": min(numeric),
        "max": max(numeric),
        "monotonic_increases": monotonic_increases,
        "decreases": decreases,
        "resets_to_zero": resets_to_zero,
        "top_deltas": Counter(round(delta, 6) for delta in deltas).most_common(20),
    }


class RuntimeActorAnalyzer:

    def __init__(self):
        self.total_events = 0
        self.valid_events = 0

        self.runtime_to_guids = defaultdict(Counter)
        self.runtime_to_names = defaultdict(Counter)
        self.runtime_to_types = defaultdict(Counter)

        self.guid_to_runtime_ids = defaultdict(Counter)
        self.name_to_runtime_ids = defaultdict(Counter)

        self.guid_counter_values = defaultdict(list)
        self.runtime_counter_values = defaultdict(list)

        self.runtime_event_counts = Counter()
        self.runtime_effect_counts = defaultdict(Counter)
        self.runtime_result_counts = defaultdict(Counter)

        self.source_target_pairs = Counter()
        self.self_events = 0

        self.samples_by_runtime_id = defaultdict(list)
        self.samples_by_guid = defaultdict(list)

    def process_line(self, line: str):
        line = line.strip()

        if not line:
            return

        parts = line.split("|")

        if len(parts) < 26:
            return

        event_name = safe_get(parts, 1)

        if event_name not in TARGET_EVENTS:
            return

        self.total_events += 1

        timestamp = safe_get(parts, 0)
        source_guid = safe_get(parts, 2)
        source_name = safe_get(parts, 3)
        target_guid = safe_get(parts, 12)
        target_name = safe_get(parts, 13)

        effect_id = safe_get(parts, 4)
        effect_name = safe_get(parts, 5)
        source_ability_id = safe_get(parts, 6)
        result = safe_get(parts, 15)

        source_runtime_id = normalize_numeric_id(
            safe_get(parts, RUNTIME_FIELDS["source_runtime_id"])
        )
        source_state_counter = safe_float(
            safe_get(parts, RUNTIME_FIELDS["source_state_counter"])
        )
        target_runtime_id = normalize_numeric_id(
            safe_get(parts, RUNTIME_FIELDS["target_runtime_id"])
        )
        target_state_counter = safe_float(
            safe_get(parts, RUNTIME_FIELDS["target_state_counter"])
        )

        if not source_runtime_id and not target_runtime_id:
            return

        self.valid_events += 1

        self._record_actor_side(
            runtime_id=source_runtime_id,
            state_counter=source_state_counter,
            guid=source_guid,
            name=source_name,
            kind=actor_type(source_guid),
            timestamp=timestamp,
            side="source",
            event_name=event_name,
            effect_id=effect_id,
            effect_name=effect_name,
            source_ability_id=source_ability_id,
            result=result,
        )

        self._record_actor_side(
            runtime_id=target_runtime_id,
            state_counter=target_state_counter,
            guid=target_guid,
            name=target_name,
            kind=actor_type(target_guid),
            timestamp=timestamp,
            side="target",
            event_name=event_name,
            effect_id=effect_id,
            effect_name=effect_name,
            source_ability_id=source_ability_id,
            result=result,
        )

        if source_runtime_id and target_runtime_id:
            self.source_target_pairs[(source_runtime_id, target_runtime_id)] += 1

            if source_runtime_id == target_runtime_id:
                self.self_events += 1

    def _record_actor_side(
        self,
        runtime_id: str | None,
        state_counter: float | None,
        guid: str,
        name: str,
        kind: str,
        timestamp: str,
        side: str,
        event_name: str,
        effect_id: str,
        effect_name: str,
        source_ability_id: str,
        result: str,
    ):
        if not runtime_id:
            return

        self.runtime_to_guids[runtime_id][guid] += 1
        self.runtime_to_names[runtime_id][name] += 1
        self.runtime_to_types[runtime_id][kind] += 1

        self.guid_to_runtime_ids[guid][runtime_id] += 1
        self.name_to_runtime_ids[name][runtime_id] += 1

        self.guid_counter_values[guid].append(state_counter)
        self.runtime_counter_values[runtime_id].append(state_counter)

        self.runtime_event_counts[runtime_id] += 1
        self.runtime_effect_counts[runtime_id][f"{effect_name} ({effect_id})"] += 1
        self.runtime_result_counts[runtime_id][result] += 1

        sample = {
            "timestamp": timestamp,
            "side": side,
            "event": event_name,
            "guid": guid,
            "name": name,
            "type": kind,
            "runtime_id": runtime_id,
            "state_counter": state_counter,
            "effect_id": effect_id,
            "effect_name": effect_name,
            "source_ability_id": source_ability_id,
            "result": result,
        }

        if len(self.samples_by_runtime_id[runtime_id]) < 10:
            self.samples_by_runtime_id[runtime_id].append(sample)

        if len(self.samples_by_guid[guid]) < 10:
            self.samples_by_guid[guid].append(sample)

    def summarize_runtime_ids(self):
        payload = []

        for runtime_id, count in self.runtime_event_counts.most_common():
            payload.append(
                {
                    "runtime_id": runtime_id,
                    "event_count": count,
                    "types": self.runtime_to_types[runtime_id].most_common(10),
                    "guids": self.runtime_to_guids[runtime_id].most_common(10),
                    "names": self.runtime_to_names[runtime_id].most_common(10),
                    "top_effects": self.runtime_effect_counts[runtime_id].most_common(10),
                    "results": self.runtime_result_counts[runtime_id].most_common(10),
                    "counter_progression": summarize_counter_progression(
                        self.runtime_counter_values[runtime_id]
                    ),
                    "samples": self.samples_by_runtime_id[runtime_id],
                }
            )

        return payload

    def summarize_guid_mappings(self):
        payload = []

        for guid, runtime_counts in sorted(
            self.guid_to_runtime_ids.items(),
            key=lambda item: sum(item[1].values()),
            reverse=True,
        ):
            samples = self.samples_by_guid[guid]
            name = samples[0]["name"] if samples else ""
            kind = samples[0]["type"] if samples else actor_type(guid)

            payload.append(
                {
                    "guid": guid,
                    "name": name,
                    "type": kind,
                    "runtime_ids": runtime_counts.most_common(20),
                    "runtime_id_count": len(runtime_counts),
                    "counter_progression": summarize_counter_progression(
                        self.guid_counter_values[guid]
                    ),
                    "samples": samples,
                }
            )

        return payload

    def summarize_reuse(self):
        reused = []

        for runtime_id, guid_counts in self.runtime_to_guids.items():
            non_empty_guids = {
                guid: count
                for guid, count in guid_counts.items()
                if guid
            }

            if len(non_empty_guids) <= 1:
                continue

            reused.append(
                {
                    "runtime_id": runtime_id,
                    "guid_count": len(non_empty_guids),
                    "guids": Counter(non_empty_guids).most_common(20),
                    "names": self.runtime_to_names[runtime_id].most_common(20),
                    "types": self.runtime_to_types[runtime_id].most_common(20),
                    "samples": self.samples_by_runtime_id[runtime_id],
                }
            )

        return sorted(
            reused,
            key=lambda item: item["guid_count"],
            reverse=True,
        )

    def summarize(self):
        return {
            "total_events": self.total_events,
            "valid_events": self.valid_events,
            "unique_runtime_ids": len(self.runtime_event_counts),
            "unique_guids": len(self.guid_to_runtime_ids),
            "self_events": self.self_events,
            "top_runtime_ids": self.summarize_runtime_ids()[:250],
            "guid_mappings": self.summarize_guid_mappings()[:250],
            "runtime_id_reuse": self.summarize_reuse()[:250],
            "top_source_target_runtime_pairs": [
                {
                    "source_runtime_id": source_runtime_id,
                    "target_runtime_id": target_runtime_id,
                    "count": count,
                }
                for (source_runtime_id, target_runtime_id), count
                in self.source_target_pairs.most_common(250)
            ],
        }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "logfile",
        type=Path,
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("outputs/runtime_actor_id_analysis.json"),
    )

    args = parser.parse_args()

    analyzer = RuntimeActorAnalyzer()

    with open(args.logfile, "r", encoding="utf-8", errors="ignore") as handle:
        for line in handle:
            analyzer.process_line(line)

    payload = analyzer.summarize()

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)

    print(f"Wrote analysis -> {args.output}")
    print()
    print(f"Total Events:        {payload['total_events']}")
    print(f"Valid Events:        {payload['valid_events']}")
    print(f"Runtime IDs:         {payload['unique_runtime_ids']}")
    print(f"GUIDs:               {payload['unique_guids']}")
    print(f"Self Events:         {payload['self_events']}")
    print(f"Runtime ID Reuse:    {len(payload['runtime_id_reuse'])}")


if __name__ == "__main__":
    main()