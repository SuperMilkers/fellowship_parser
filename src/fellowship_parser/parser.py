from __future__ import annotations

from pathlib import Path
from dataclasses import fields as dataclass_fields
import csv
from typing import Generator, List, Optional

from .events import (
    BaseEvent,
    CombatResult,
    DamageEvent,
    DamageType,
    PositionSnapshot,
    UnknownEvent,
)
from .schemas import (
    EventSchema,
    VariantSchema,
    get_event_class,
    get_event_schema,
    get_variant_schema,
)
from .utils import (
    build_position_snapshot,
    coerce_combat_result,
    coerce_damage_type,
    coerce_field_value,
    parse_modifier_blob,
    parse_timestamp,
)
from .combatant_info import decode_combatant_info_from_fields


class ParseError(Exception):
    pass


class UnknownEventError(ParseError):
    pass


class UnknownVariantError(ParseError):
    pass


class FellowshipLogParser:

    def __init__(self):

        self.event_counter: int = 0
        self.sequence_counter: int = 0

    # ========================================================
    # Public API
    # ========================================================

    def parse_file(
        self,
        path: str | Path,
    ) -> Generator[BaseEvent, None, None]:

        path = Path(path)

        with open(path, "r", encoding="utf-8", errors="ignore") as handle:

            for line in handle:

                line = line.strip()

                if not line:
                    continue

                yield self.parse_line(line)

    # ========================================================
    # Line Parsing
    # ========================================================

    def parse_line(self, line: str) -> BaseEvent:

        self.sequence_counter += 1

        parts = next(csv.reader(
            [line],
            delimiter="|",
            quotechar='"',
        ))

        parts = [
            part.strip()
            for part in parts
        ]

        if len(parts) < 2:
            raise ParseError(f"Malformed log line: {line}")

        timestamp_raw = parts[0]
        event_name = parts[1].strip()
        payload = parts[2:]

        payload = [
            value.strip().strip('"')
            for value in payload
        ]

        variant = len(payload)

        event_schema = get_event_schema(event_name)

        if not event_schema:
            return self._build_unknown_event(
                timestamp_raw=timestamp_raw,
                event_name=event_name,
                payload=payload,
                variant=variant,
            )

        variant_schema = self._resolve_variant_schema(
            event_name,
            payload,
        )

        if not variant_schema:
            return self._build_unknown_event(
                timestamp_raw=timestamp_raw,
                event_name=event_name,
                payload=payload,
                variant=variant,
            )

        parsed_fields = self._coerce_fields(
            payload,
            variant_schema,
        )

        parsed_fields = self._postprocess_fields(parsed_fields)

        # ====================================================
        # COMBATANT_INFO decoding: normalize complex tuple fields
        # ====================================================
        if event_name == "COMBATANT_INFO":
            try:
                decoded = decode_combatant_info_from_fields(dict(parsed_fields))
            except Exception:
                decoded = None

            if decoded is not None:
                parsed_fields["decoded_fields"] = decoded

        event_class = event_schema.event_class

        allowed_fields = {
            field.name
            for field in dataclass_fields(event_class)
        }

        parsed_fields = {
            key: value
            for key, value in parsed_fields.items()
            if key in allowed_fields
        }

        self.event_counter += 1

        event = event_class(
            timestamp_raw=timestamp_raw,
            timestamp=parse_timestamp(timestamp_raw),
            event_name=event_name,
            raw_fields=payload,
            variant=variant,
            event_id=self.event_counter,
            sequence=self.sequence_counter,
            **parsed_fields,
        )

        return event

    # ========================================================
    # Variant Resolution
    # ========================================================

    def _resolve_variant_schema(
        self,
        event_name: str,
        payload: List[str],
    ) -> Optional[VariantSchema]:

        exact_variant = get_variant_schema(
            event_name,
            len(payload),
        )

        if exact_variant:
            return exact_variant

        event_schema = get_event_schema(event_name)

        if not event_schema:
            return None

        compatible_variants = []

        for variant_schema in event_schema.variants.values():

            if len(payload) >= len(variant_schema.fields):
                compatible_variants.append(variant_schema)

        if not compatible_variants:
            return None

        compatible_variants.sort(
            key=lambda x: len(x.fields),
            reverse=True,
        )

        return compatible_variants[0]

    # ========================================================
    # Internal Parsing
    # ========================================================

    def _coerce_fields(
        self,
        payload: List[str],
        variant_schema: VariantSchema,
    ):

        parsed = {}

        for index, field_definition in enumerate(variant_schema.fields):

            if index >= len(payload):
                break

            raw_value = payload[index]

            if (
                field_definition.field_type in (int, float)
                and raw_value not in (None, "")
                and not self._looks_numeric(raw_value)
            ):
                parsed[field_definition.name] = None
                continue

            coerced = coerce_field_value(
                raw_value,
                field_definition.field_type,
            )

            parsed[field_definition.name] = coerced

        return parsed

    def _looks_numeric(self, value: str) -> bool:

        try:
            float(value)
            return True
        except Exception:
            return False

    # ========================================================
    # Post Processing
    # ========================================================

    def _postprocess_fields(self, fields: dict) -> dict:

        processed = dict(fields)

        # ----------------------------------------------------
        # Combat Result
        # ----------------------------------------------------

        if "result" in processed:
            processed["result"] = coerce_combat_result(
                processed["result"]
            )

        # ----------------------------------------------------
        # Success Flags
        # ----------------------------------------------------

        if "success" in processed:

            value = processed["success"]

            if isinstance(value, str):
                value = value.strip().lower()

                if value in {"1", "true", "success", "yes"}:
                    processed["success"] = True
                elif value in {"0", "false", "fail", "failed", "no"}:
                    processed["success"] = False

        # ----------------------------------------------------
        # Damage Types
        # ----------------------------------------------------

        if "school" in processed:
            processed["school"] = coerce_damage_type(
                processed["school"]
            )

        # ----------------------------------------------------
        # Modifier Blobs
        # ----------------------------------------------------

        if "source_modifier_snapshot" in processed:
            processed["source_modifier_snapshot"] = parse_modifier_blob(
                processed["source_modifier_snapshot"]
            )

        if "target_modifier_snapshot" in processed:
            processed["target_modifier_snapshot"] = parse_modifier_blob(
                processed["target_modifier_snapshot"]
            )

        # ----------------------------------------------------
        # Position Snapshot
        # ----------------------------------------------------

        has_position = (
            "source_x" in processed and
            "source_y" in processed
        )

        if has_position:

            position = build_position_snapshot(
                x=processed.get("source_x"),
                y=processed.get("source_y"),
                z=None,
                facing=processed.get("source_facing"),
            )

            processed["position"] = position

            processed.pop("source_x", None)
            processed.pop("source_y", None)
            processed.pop("source_facing", None)

        # ----------------------------------------------------
        # Active effects normalization
        # ----------------------------------------------------

        if "active_effects" in processed:
            try:
                from .decoders.effects import parse_effect_list

                val = processed.get("active_effects")

                if isinstance(val, list):
                    processed["active_effects"] = parse_effect_list(val)

            except Exception:
                # non-fatal; leave as-is
                pass

        return processed

    # ========================================================
    # Unknown Events
    # ========================================================

    def _build_unknown_event(
        self,
        timestamp_raw: str,
        event_name: str,
        payload: List[str],
        variant: int,
    ) -> UnknownEvent:

        self.event_counter += 1

        return UnknownEvent(
            timestamp_raw=timestamp_raw,
            timestamp=parse_timestamp(timestamp_raw),
            event_name=event_name,
            raw_fields=payload,
            variant=variant,
            event_id=self.event_counter,
            sequence=self.sequence_counter,
        )
