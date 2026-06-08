from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fellowship_parser.parser import FellowshipLogParser


RESET_EVENTS = {
    "UNIT_DEATH",
    "ALLY_DEATH",
    "DUNGEON_START",
    "DUNGEON_END",
    "ABILITY_CAST_START",
    "ABILITY_CAST_SUCCESS",
    "ABILITY_CAST_FAIL",
    "ABILITY_CHANNEL_START",
    "ABILITY_CHANNEL_SUCCESS",
    "ABILITY_CHANNEL_FAIL",
}


COMBAT_PACKET_EVENTS = {
    "ABILITY_DAMAGE",
    "ABILITY_HEAL",
    "ABILITY_PERIODIC_DAMAGE",
    "ABILITY_PERIODIC_HEAL",
    "SWING_DAMAGE",
    "ABILITY_LIFESTEAL_HEAL",
    "EVENT_INVALID",
}


@dataclass
class ModifierSnapshot:
    timestamp: float
    entity_guid: str
    entity_name: str
    source_event: str
    modifier_value: int
    effect_id: Any = None
    effect_name: Any = None
    source_ability_id: Any = None


@dataclass
class ResetCandidate:
    timestamp: float
    entity_guid: str
    entity_name: str
    previous_value: int
    current_value: int
    delta: int
    source_event: str
    effect_id: Any = None
    effect_name: Any = None
    source_ability_id: Any = None


class Type4ResetAnalyzer:
    def __init__(
        self,
        logfile: str,
        threshold: int = 25,
        window: float = 5.0,
        entity_filter: str | None = None,
    ):
        self.logfile = Path(logfile)
        self.threshold = threshold
        self.window = window
        self.entity_filter = entity_filter

        self.parser = FellowshipLogParser()

        self.timelines: dict[str, list[ModifierSnapshot]] = defaultdict(list)
        self.context_events: list[tuple[float, str, Any]] = []
        self.resets: list[ResetCandidate] = []

        self.total_events = 0
        self.combat_packet_events = 0
        self.cast_channel_events = 0
        self.snapshots_seen = 0
        self.type4_samples = 0

    def run(self) -> None:
        for event in self.parser.parse_file(str(self.logfile)):
            self.process_event(event)

        output_dir = Path("outputs")
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "type4_reset_report.txt"
        self.write_report(output_path)

        print(f"Report written to: {output_path}")

    def process_event(self, event: Any) -> None:
        self.total_events += 1
        event_name = getattr(event, "event_name", type(event).__name__)
        timestamp = self.extract_timestamp(event)

        if event_name in RESET_EVENTS:
            self.context_events.append((timestamp, event_name, event))

        if event_name in COMBAT_PACKET_EVENTS:
            self.combat_packet_events += 1
            self.process_combat_packet(event_name, timestamp, event)

        if "CAST" in event_name or "CHANNEL" in event_name:
            self.cast_channel_events += 1
            self.process_cast_or_channel(event_name, timestamp, event)

    def process_combat_packet(self, event_name: str, timestamp: float, event: Any) -> None:

        fields = self.extract_fields(event)

        if len(fields) < 28:
            return

        source_guid = self.safe_get(fields, 0)
        source_name = self.safe_get(fields, 1)
        target_guid = self.safe_get(fields, 2)
        target_name = self.safe_get(fields, 3)

        effect_id = self.safe_get(fields, 4)
        effect_name = self.safe_get(fields, 5)
        source_ability_id = self.safe_get(fields, 6)

        source_snapshot = self.safe_get(fields, 20)
        target_snapshot = self.safe_get(fields, 27)

        self.extract_type4_from_snapshot(
            timestamp=timestamp,
            entity_guid=source_guid,
            entity_name=source_name,
            snapshot=source_snapshot,
            source_event=event_name,
            effect_id=effect_id,
            effect_name=effect_name,
            source_ability_id=source_ability_id,
        )

        self.extract_type4_from_snapshot(
            timestamp=timestamp,
            entity_guid=target_guid,
            entity_name=target_name,
            snapshot=target_snapshot,
            source_event=event_name,
            effect_id=effect_id,
            effect_name=effect_name,
            source_ability_id=source_ability_id,
        )

    def process_cast_or_channel(self, event_name: str, timestamp: float, event: Any) -> None:
        fields = self.extract_fields(event)

        if len(fields) < 11:
            return

        entity_guid = self.safe_get(fields, 0)
        entity_name = self.safe_get(fields, 1)

        modifier_snapshot = self.safe_get(fields, 10)

        effect_id = self.safe_get(fields, 4)
        effect_name = self.safe_get(fields, 5)
        source_ability_id = self.safe_get(fields, 6)

        self.extract_type4_from_snapshot(
            timestamp=timestamp,
            entity_guid=entity_guid,
            entity_name=entity_name,
            snapshot=modifier_snapshot,
            source_event=event_name,
            effect_id=effect_id,
            effect_name=effect_name,
            source_ability_id=source_ability_id,
        )

    def extract_type4_from_snapshot(
        self,
        timestamp: float,
        entity_guid: Any,
        entity_name: Any,
        snapshot: Any,
        source_event: str,
        effect_id: Any,
        effect_name: Any,
        source_ability_id: Any,
    ) -> None:
        if not entity_guid:
            return

        if self.entity_filter and self.entity_filter not in str(entity_guid):
            return

        if not isinstance(snapshot, (list, tuple)):
            return

        self.snapshots_seen += 1

        for modifier in snapshot:
            modifier_type, modifier_value = self.parse_modifier(modifier)

            # normalize modifier_type to int where possible
            try:
                modifier_type_int = int(modifier_type)
            except Exception:
                modifier_type_int = modifier_type

            if modifier_type_int != 4:
                continue


            self.type4_samples += 1

            # normalize modifier_value safely
            try:
                modifier_value = int(float(modifier_value))
            except Exception:
                try:
                    modifier_value = int(modifier_value)
                except Exception:
                    modifier_value = 0

            current = ModifierSnapshot(
                timestamp=timestamp,
                entity_guid=str(entity_guid),
                entity_name=str(entity_name),
                source_event=source_event,
                modifier_value=modifier_value,
                effect_id=effect_id,
                effect_name=effect_name,
                source_ability_id=source_ability_id,
            )

            timeline = self.timelines[current.entity_guid]

            if timeline:
                previous = timeline[-1]
                delta = previous.modifier_value - current.modifier_value

                if delta >= self.threshold:
                    self.resets.append(
                        ResetCandidate(
                            timestamp=timestamp,
                            entity_guid=current.entity_guid,
                            entity_name=current.entity_name,
                            previous_value=previous.modifier_value,
                            current_value=current.modifier_value,
                            delta=delta,
                            source_event=source_event,
                            effect_id=effect_id,
                            effect_name=effect_name,
                            source_ability_id=source_ability_id,
                        )
                    )

            timeline.append(current)

    @staticmethod
    def parse_modifier(modifier: Any) -> tuple[Any, Any]:
        # dict-like
        if isinstance(modifier, dict):
            return (
                modifier.get("type") or modifier.get("modifier_type"),
                modifier.get("value") or modifier.get("modifier_value"),
            )

        # dataclass / object with attributes
        if hasattr(modifier, "modifier_type") or hasattr(modifier, "type"):
            t = getattr(modifier, "modifier_type", None)
            if t is None:
                t = getattr(modifier, "type", None)

            v = getattr(modifier, "value", None)
            if v is None:
                v = getattr(modifier, "modifier_value", None)

            return t, v

        # tuple / list
        if isinstance(modifier, (list, tuple)) and len(modifier) >= 2:
            from fellowship_parser.decoders.modifier_snapshot import parse_modifier_entry

            parsed = parse_modifier_entry(modifier)
            return parsed.get("type"), parsed.get("value")

        return None, None

    @staticmethod
    def extract_fields(event: Any) -> list[Any]:
        # Prefer processed dataclass attributes (coerced fields) over raw_fields
        if hasattr(event, "fields"):
            return getattr(event, "fields")

        # If the event exposes processed attributes for the canonical layout, build from them
        # Canonical 28-field combat packet layout (indices 0..27)
        combat_packet_layout = [
            "source_guid",
            "source_name",
            "target_guid",
            "target_name",
            "effect_id",
            "effect_name",
            "source_ability_id",
            "auxiliary_modifier_id",
            "auxiliary_damage_payload",
            "optional_sentinel_payload",
            "rare_auxiliary_payload",
            "primary_amount",
            "school",
            "result",
            "local_lineage_id",
            "root_lineage_id",
            "unknown_int",
            "source_x",
            "source_y",
            "source_facing",
            "source_modifier_snapshot",
            "target_current_hp",
            "target_max_hp",
            "target_absorb_or_shield",
            "target_x",
            "target_y",
            "target_facing",
            "target_modifier_snapshot",
        ]

        event_name = getattr(event, "event_name", type(event).__name__)

        if "CAST" in event_name or "CHANNEL" in event_name:
            cast_layout = [
                "source_guid",
                "source_name",
                "ability_id",
                "ability_name",
                "unknown_flag",
                "target_guid",
                "target_name",
                "source_x",
                "source_y",
                "source_facing",
                "source_modifier_snapshot",
            ]

            # Build from dataclass attributes first
            attrs = [getattr(event, field, None) for field in cast_layout]

            # If any meaningful attribute found, prefer this constructed layout
            if any(v is not None for v in attrs):
                return attrs
            # Prefer the constructed layout even if some attrs are None.
            return attrs

        # For combat packets, try to build from dataclass attributes first
        attrs = [getattr(event, field, None) for field in combat_packet_layout]

        # Always prefer the constructed attribute list over raw payloads.
        return attrs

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
    def safe_get(fields: list[Any], idx: int) -> Any:
        if idx >= len(fields):
            return None
        return fields[idx]

    def nearby_context(self, timestamp: float) -> list[tuple[float, str, Any]]:
        results = []

        for ctx_ts, ctx_name, ctx_event in self.context_events:
            if abs(ctx_ts - timestamp) <= self.window:
                results.append((ctx_ts, ctx_name, ctx_event))

        return results

    def write_report(self, output_path: Path) -> None:
        lines: list[str] = []

        lines.append("=" * 80)
        lines.append("TYPE 4 RESET ANALYSIS")
        lines.append("=" * 80)
        lines.append("")

        lines.append(f"Logfile: {self.logfile}")
        lines.append(f"Threshold: {self.threshold}")
        lines.append(f"Window: {self.window}s")
        lines.append(f"Detected resets: {len(self.resets)}")
        lines.append(f"Total events parsed: {self.total_events}")
        lines.append(f"Combat packet events: {self.combat_packet_events}")
        lines.append(f"Cast/channel events: {self.cast_channel_events}")
        lines.append(f"Modifier snapshots seen: {self.snapshots_seen}")
        lines.append(f"Type 4 samples found: {self.type4_samples}")
        lines.append("")

        for idx, reset in enumerate(self.resets, start=1):
            lines.append("-" * 80)
            lines.append(f"RESET #{idx}")
            lines.append("-" * 80)
            lines.append(f"Timestamp:           {reset.timestamp}")
            lines.append(f"Entity:              {reset.entity_name} ({reset.entity_guid})")
            lines.append(f"Source Event:        {reset.source_event}")
            lines.append(f"Previous Value:      {reset.previous_value}")
            lines.append(f"Current Value:       {reset.current_value}")
            lines.append(f"Delta:               {reset.delta}")
            lines.append(f"Effect ID:           {reset.effect_id}")
            lines.append(f"Effect Name:         {reset.effect_name}")
            lines.append(f"Source Ability ID:   {reset.source_ability_id}")
            lines.append("")

            nearby = self.nearby_context(reset.timestamp)

            if nearby:
                lines.append("Nearby Context Events:")
                for ctx_ts, ctx_name, _ in nearby:
                    lines.append(f"  [{ctx_ts}] {ctx_name}")
            else:
                lines.append("Nearby Context Events: none")

            lines.append("")

        output_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyze modifier type 4 resets and correlate surrounding events."
    )

    parser.add_argument("logfile", help="Combat log file")
    parser.add_argument(
        "--threshold",
        type=int,
        default=25,
        help="Minimum drop required to count as a reset",
    )
    parser.add_argument(
        "--window",
        type=float,
        default=5.0,
        help="Nearby context correlation window in seconds",
    )
    parser.add_argument(
        "--entity",
        help="Optional entity GUID substring filter",
    )

    args = parser.parse_args()

    analyzer = Type4ResetAnalyzer(
        logfile=args.logfile,
        threshold=args.threshold,
        window=args.window,
        entity_filter=args.entity,
    )

    analyzer.run()


if __name__ == "__main__":
    main()