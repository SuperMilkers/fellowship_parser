

from __future__ import annotations

import argparse
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fellowship_parser.parser import FellowshipLogParser


COMBAT_PACKET_EVENTS = {
    "ABILITY_DAMAGE",
    "ABILITY_HEAL",
    "ABILITY_PERIODIC_DAMAGE",
    "ABILITY_PERIODIC_HEAL",
    "SWING_DAMAGE",
    "ABILITY_LIFESTEAL_HEAL",
    "EVENT_INVALID",
}

CAST_CHANNEL_EVENTS = {
    "ABILITY_CAST_START",
    "ABILITY_CAST_SUCCESS",
    "ABILITY_CAST_FAIL",
    "ABILITY_CHANNEL_START",
    "ABILITY_CHANNEL_SUCCESS",
    "ABILITY_CHANNEL_FAIL",
}

RESET_CONTEXT_EVENTS = CAST_CHANNEL_EVENTS | {
    "UNIT_DEATH",
    "ALLY_DEATH",
    "DUNGEON_START",
    "DUNGEON_END",
}


@dataclass(slots=True)
class ActionContext:
    timestamp: float
    event_name: str
    source_guid: str | None
    source_name: str | None
    target_guid: str | None
    target_name: str | None
    ability_id: Any = None
    ability_name: Any = None
    effect_id: Any = None
    effect_name: Any = None
    source_ability_id: Any = None
    local_lineage_id: Any = None
    root_lineage_id: Any = None


@dataclass(slots=True)
class Type4Reset:
    timestamp: float
    entity_guid: str
    entity_name: str
    previous_value: float
    current_value: float
    delta: float
    source_event: str
    effect_id: Any = None
    effect_name: Any = None
    source_ability_id: Any = None
    local_lineage_id: Any = None
    root_lineage_id: Any = None
    nearest_prior_action: ActionContext | None = None
    nearest_any_action: ActionContext | None = None


class Type4SpenderAnalyzer:
    def __init__(
        self,
        logfile: str,
        threshold: float = 25.0,
        reset_to: float = 10.0,
        prior_window: float = 5.0,
        any_window: float = 2.0,
        output: str | None = None,
        entity_filter: str | None = None,
    ):
        self.logfile = Path(logfile)
        self.threshold = threshold
        self.reset_to = reset_to
        self.prior_window = prior_window
        self.any_window = any_window
        default_output = Path("outputs/type4_spender_report.txt")
        default_output.parent.mkdir(parents=True, exist_ok=True)
        self.output = Path(output) if output else default_output
        self.entity_filter = entity_filter

        self.parser = FellowshipLogParser()

        self.last_type4_by_entity: dict[str, tuple[float, float, str]] = {}
        self.actions_by_entity: dict[str, deque[ActionContext]] = defaultdict(deque)
        self.all_recent_actions: deque[ActionContext] = deque()
        self.resets: list[Type4Reset] = []

        self.total_events = 0
        self.combat_packet_events = 0
        self.cast_channel_events = 0
        self.type4_samples = 0
        self.full_resets = 0
        self.partial_resets = 0

        self.prior_ability_counts: Counter[tuple[Any, Any, str]] = Counter()
        self.prior_effect_counts: Counter[tuple[Any, Any, str]] = Counter()
        self.reset_effect_counts: Counter[tuple[Any, Any, str]] = Counter()
        self.reset_source_ability_counts: Counter[Any] = Counter()
        self.entity_reset_counts: Counter[tuple[str, str]] = Counter()
        self.lineage_counts: Counter[tuple[Any, Any]] = Counter()
        self.delta_buckets: Counter[str] = Counter()

    def run(self) -> None:
        for event in self.parser.parse_file(str(self.logfile)):
            self.total_events += 1
            self.process_event(event)

        self.write_report()
        print(f"Report written to: {self.output}")

    def process_event(self, event: Any) -> None:
        event_name = getattr(event, "event_name", type(event).__name__)
        timestamp = self.extract_timestamp(event)

        if event_name in CAST_CHANNEL_EVENTS:
            self.cast_channel_events += 1
            self.record_action(event_name, timestamp, event)

        elif event_name in RESET_CONTEXT_EVENTS:
            self.record_action(event_name, timestamp, event)

        if event_name in COMBAT_PACKET_EVENTS:
            self.combat_packet_events += 1
            self.process_combat_packet(event_name, timestamp, event)

        self.prune_old_actions(timestamp)

    def process_combat_packet(self, event_name: str, timestamp: float, event: Any) -> None:
        source_guid = getattr(event, "source_guid", None)
        source_name = getattr(event, "source_name", None)
        target_guid = getattr(event, "target_guid", None)
        target_name = getattr(event, "target_name", None)

        effect_id = getattr(event, "effect_id", None)
        effect_name = getattr(event, "effect_name", None)
        source_ability_id = getattr(event, "source_ability_id", None)
        local_lineage_id = getattr(event, "local_lineage_id", None)
        root_lineage_id = getattr(event, "root_lineage_id", None)

        self.process_snapshot(
            timestamp=timestamp,
            entity_guid=source_guid,
            entity_name=source_name,
            snapshot=getattr(event, "source_modifier_snapshot", None),
            source_event=event_name,
            effect_id=effect_id,
            effect_name=effect_name,
            source_ability_id=source_ability_id,
            local_lineage_id=local_lineage_id,
            root_lineage_id=root_lineage_id,
        )

        self.process_snapshot(
            timestamp=timestamp,
            entity_guid=target_guid,
            entity_name=target_name,
            snapshot=getattr(event, "target_modifier_snapshot", None),
            source_event=event_name,
            effect_id=effect_id,
            effect_name=effect_name,
            source_ability_id=source_ability_id,
            local_lineage_id=local_lineage_id,
            root_lineage_id=root_lineage_id,
        )

        self.record_effect_action(
            timestamp=timestamp,
            event_name=event_name,
            source_guid=source_guid,
            source_name=source_name,
            target_guid=target_guid,
            target_name=target_name,
            effect_id=effect_id,
            effect_name=effect_name,
            source_ability_id=source_ability_id,
            local_lineage_id=local_lineage_id,
            root_lineage_id=root_lineage_id,
        )

    def process_snapshot(
        self,
        timestamp: float,
        entity_guid: Any,
        entity_name: Any,
        snapshot: Any,
        source_event: str,
        effect_id: Any,
        effect_name: Any,
        source_ability_id: Any,
        local_lineage_id: Any,
        root_lineage_id: Any,
    ) -> None:
        if not entity_guid:
            return

        entity_guid = str(entity_guid)
        entity_name = str(entity_name)

        if self.entity_filter and self.entity_filter not in entity_guid:
            return

        if not isinstance(snapshot, (list, tuple)):
            return

        for modifier in snapshot:
            modifier_type, modifier_value = self.parse_modifier(modifier)

            if modifier_type != 4 or modifier_value is None:
                continue

            current_value = float(modifier_value)
            self.type4_samples += 1

            previous = self.last_type4_by_entity.get(entity_guid)

            if previous:
                previous_timestamp, previous_value, _previous_event = previous
                delta = previous_value - current_value

                if delta >= self.threshold and current_value <= self.reset_to:
                    reset = Type4Reset(
                        timestamp=timestamp,
                        entity_guid=entity_guid,
                        entity_name=entity_name,
                        previous_value=previous_value,
                        current_value=current_value,
                        delta=delta,
                        source_event=source_event,
                        effect_id=effect_id,
                        effect_name=effect_name,
                        source_ability_id=source_ability_id,
                        local_lineage_id=local_lineage_id,
                        root_lineage_id=root_lineage_id,
                        nearest_prior_action=self.find_nearest_prior_action(entity_guid, timestamp),
                        nearest_any_action=self.find_nearest_any_action(entity_guid, timestamp),
                    )

                    self.record_reset(reset)

            self.last_type4_by_entity[entity_guid] = (
                timestamp,
                current_value,
                source_event,
            )

    def record_reset(self, reset: Type4Reset) -> None:
        self.resets.append(reset)

        if reset.previous_value >= 95 and reset.current_value <= 5:
            self.full_resets += 1
        else:
            self.partial_resets += 1

        self.entity_reset_counts[(reset.entity_guid, reset.entity_name)] += 1
        self.reset_effect_counts[(reset.effect_id, reset.effect_name, reset.source_event)] += 1
        self.reset_source_ability_counts[reset.source_ability_id] += 1
        self.lineage_counts[(reset.local_lineage_id, reset.root_lineage_id)] += 1
        self.delta_buckets[self.bucket_delta(reset.delta)] += 1

        if reset.nearest_prior_action:
            action = reset.nearest_prior_action
            self.prior_ability_counts[(action.ability_id, action.ability_name, action.event_name)] += 1
            self.prior_effect_counts[(action.effect_id, action.effect_name, action.event_name)] += 1

    def record_action(self, event_name: str, timestamp: float, event: Any) -> None:
        action = ActionContext(
            timestamp=timestamp,
            event_name=event_name,
            source_guid=getattr(event, "source_guid", None),
            source_name=getattr(event, "source_name", None),
            target_guid=getattr(event, "target_guid", None),
            target_name=getattr(event, "target_name", None),
            ability_id=getattr(event, "ability_id", None),
            ability_name=getattr(event, "ability_name", None),
            effect_id=getattr(event, "effect_id", None),
            effect_name=getattr(event, "effect_name", None),
            source_ability_id=getattr(event, "source_ability_id", None),
            local_lineage_id=getattr(event, "local_lineage_id", None),
            root_lineage_id=getattr(event, "root_lineage_id", None),
        )

        if action.source_guid:
            self.actions_by_entity[str(action.source_guid)].append(action)

        self.all_recent_actions.append(action)

    def record_effect_action(
        self,
        timestamp: float,
        event_name: str,
        source_guid: Any,
        source_name: Any,
        target_guid: Any,
        target_name: Any,
        effect_id: Any,
        effect_name: Any,
        source_ability_id: Any,
        local_lineage_id: Any,
        root_lineage_id: Any,
    ) -> None:
        action = ActionContext(
            timestamp=timestamp,
            event_name=event_name,
            source_guid=str(source_guid) if source_guid else None,
            source_name=str(source_name) if source_name else None,
            target_guid=str(target_guid) if target_guid else None,
            target_name=str(target_name) if target_name else None,
            effect_id=effect_id,
            effect_name=effect_name,
            source_ability_id=source_ability_id,
            local_lineage_id=local_lineage_id,
            root_lineage_id=root_lineage_id,
        )

        if action.source_guid:
            self.actions_by_entity[str(action.source_guid)].append(action)

        self.all_recent_actions.append(action)

    def find_nearest_prior_action(self, entity_guid: str, timestamp: float) -> ActionContext | None:
        candidates = []

        for action in self.actions_by_entity.get(entity_guid, []):
            age = timestamp - action.timestamp
            if 0 <= age <= self.prior_window:
                candidates.append((age, action))

        if not candidates:
            return None

        candidates.sort(key=lambda item: item[0])
        return candidates[0][1]

    def find_nearest_any_action(self, entity_guid: str, timestamp: float) -> ActionContext | None:
        candidates = []

        for action in self.actions_by_entity.get(entity_guid, []):
            age = abs(timestamp - action.timestamp)
            if age <= self.any_window:
                candidates.append((age, action))

        if not candidates:
            return None

        candidates.sort(key=lambda item: item[0])
        return candidates[0][1]

    def prune_old_actions(self, timestamp: float) -> None:
        max_window = max(self.prior_window, self.any_window) + 2.0

        for actions in self.actions_by_entity.values():
            while actions and timestamp - actions[0].timestamp > max_window:
                actions.popleft()

        while self.all_recent_actions and timestamp - self.all_recent_actions[0].timestamp > max_window:
            self.all_recent_actions.popleft()

    @staticmethod
    def parse_modifier(modifier: Any) -> tuple[int | None, float | None]:
        if isinstance(modifier, dict):
            modifier_type = modifier.get("type") or modifier.get("modifier_type")
            modifier_value = modifier.get("value") or modifier.get("modifier_value")

            if modifier_type is None:
                return None, None

            return int(modifier_type), float(modifier_value)

        if hasattr(modifier, "modifier_type") and hasattr(modifier, "value"):
            return int(getattr(modifier, "modifier_type")), float(getattr(modifier, "value"))

        if isinstance(modifier, (list, tuple)) and len(modifier) >= 2:
            from fellowship_parser.decoders.modifier_snapshot import parse_modifier_entry

            parsed = parse_modifier_entry(modifier)
            return int(parsed.get("type")), float(parsed.get("value"))

        return None, None

    @staticmethod
    def extract_timestamp(event: Any) -> float:
        for attr in ("timestamp", "ts", "time"):
            if hasattr(event, attr):
                try:
                    value = getattr(event, attr)

                    if hasattr(value, "timestamp"):
                        return float(value.timestamp())

                    return float(value)

                except Exception:
                    pass

        return 0.0

    @staticmethod
    def bucket_delta(delta: float) -> str:
        if delta >= 95:
            return "95-100+"
        if delta >= 75:
            return "75-94"
        if delta >= 50:
            return "50-74"
        if delta >= 25:
            return "25-49"
        return "<25"

    @staticmethod
    def format_action(action: ActionContext | None) -> str:
        if not action:
            return "none"

        parts = [
            f"event={action.event_name}",
            f"time={action.timestamp}",
        ]

        if action.ability_id is not None or action.ability_name is not None:
            parts.append(f"ability={action.ability_id}:{action.ability_name}")

        if action.effect_id is not None or action.effect_name is not None:
            parts.append(f"effect={action.effect_id}:{action.effect_name}")

        if action.source_ability_id is not None:
            parts.append(f"source_ability_id={action.source_ability_id}")

        if action.local_lineage_id is not None or action.root_lineage_id is not None:
            parts.append(f"lineage={action.local_lineage_id}/{action.root_lineage_id}")

        return ", ".join(parts)

    @staticmethod
    def format_counter(counter: Counter, limit: int = 25) -> list[str]:
        lines = []
        for key, count in counter.most_common(limit):
            lines.append(f"  {count:>6}  {key}")
        return lines or ["  none"]

    def write_report(self) -> None:
        lines: list[str] = []

        lines.append("=" * 100)
        lines.append("TYPE 4 SPENDER CORRELATION REPORT")
        lines.append("=" * 100)
        lines.append("")

        lines.append(f"Logfile: {self.logfile}")
        lines.append(f"Threshold: {self.threshold}")
        lines.append(f"Reset-to ceiling: {self.reset_to}")
        lines.append(f"Prior action window: {self.prior_window}s")
        lines.append(f"Any action window: {self.any_window}s")
        lines.append("")

        lines.append("SUMMARY")
        lines.append("-" * 100)
        lines.append(f"Total events parsed:        {self.total_events}")
        lines.append(f"Combat packet events:       {self.combat_packet_events}")
        lines.append(f"Cast/channel events:        {self.cast_channel_events}")
        lines.append(f"Type 4 samples:             {self.type4_samples}")
        lines.append(f"Detected resets:            {len(self.resets)}")
        lines.append(f"Full resets 95-><=5:        {self.full_resets}")
        lines.append(f"Partial resets:             {self.partial_resets}")
        lines.append("")

        lines.append("RESET DELTA BUCKETS")
        lines.append("-" * 100)
        lines.extend(self.format_counter(self.delta_buckets))
        lines.append("")

        lines.append("TOP NEAREST PRIOR ABILITIES / CAST EVENTS")
        lines.append("-" * 100)
        lines.extend(self.format_counter(self.prior_ability_counts))
        lines.append("")

        lines.append("TOP NEAREST PRIOR EFFECT EVENTS")
        lines.append("-" * 100)
        lines.extend(self.format_counter(self.prior_effect_counts))
        lines.append("")

        lines.append("RESET PACKET EFFECTS")
        lines.append("-" * 100)
        lines.extend(self.format_counter(self.reset_effect_counts))
        lines.append("")

        lines.append("RESET PACKET SOURCE ABILITY IDS")
        lines.append("-" * 100)
        lines.extend(self.format_counter(self.reset_source_ability_counts))
        lines.append("")

        lines.append("ENTITIES WITH TYPE 4 RESETS")
        lines.append("-" * 100)
        lines.extend(self.format_counter(self.entity_reset_counts))
        lines.append("")

        lines.append("LINEAGE PAIRS ON RESET PACKETS")
        lines.append("-" * 100)
        lines.extend(self.format_counter(self.lineage_counts))
        lines.append("")

        lines.append("RESET DETAILS")
        lines.append("-" * 100)
        for idx, reset in enumerate(self.resets, start=1):
            lines.append(f"RESET #{idx}")
            lines.append(f"  timestamp:           {reset.timestamp}")
            lines.append(f"  entity:              {reset.entity_name} ({reset.entity_guid})")
            lines.append(f"  values:              {reset.previous_value:.2f} -> {reset.current_value:.2f} delta={reset.delta:.2f}")
            lines.append(f"  reset packet:        {reset.source_event} effect={reset.effect_id}:{reset.effect_name} source_ability_id={reset.source_ability_id}")
            lines.append(f"  lineage:             {reset.local_lineage_id}/{reset.root_lineage_id}")
            lines.append(f"  nearest prior:       {self.format_action(reset.nearest_prior_action)}")
            lines.append(f"  nearest any:         {self.format_action(reset.nearest_any_action)}")
            lines.append("")

        self.output.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Correlate modifier type 4 resets with likely spender abilities."
    )

    parser.add_argument("logfile", help="Combat log file")
    parser.add_argument(
        "--threshold",
        type=float,
        default=25.0,
        help="Minimum type4 drop required to count as a reset",
    )
    parser.add_argument(
        "--reset-to",
        type=float,
        default=10.0,
        help="Current value must be <= this after reset",
    )
    parser.add_argument(
        "--prior-window",
        type=float,
        default=5.0,
        help="Seconds before reset to search for likely spender actions",
    )
    parser.add_argument(
        "--any-window",
        type=float,
        default=2.0,
        help="Seconds before/after reset to search for nearby actions",
    )
    parser.add_argument(
        "--entity",
        help="Optional entity GUID substring filter",
    )
    parser.add_argument(
        "--output",
        help="Output report path. Defaults to outputs/type4_spender_report.txt",
    )

    args = parser.parse_args()

    analyzer = Type4SpenderAnalyzer(
        logfile=args.logfile,
        threshold=args.threshold,
        reset_to=args.reset_to,
        prior_window=args.prior_window,
        any_window=args.any_window,
        output=args.output,
        entity_filter=args.entity,
    )

    analyzer.run()


if __name__ == "__main__":
    main()