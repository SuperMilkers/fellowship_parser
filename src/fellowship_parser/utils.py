from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Type

from .events import (
    CombatResult,
    DamageType,
    PositionSnapshot,
    ModifierSnapshot,
)

RESOURCE_BLOB_RE = re.compile(
    # Match tuples like (4,100.00,100.00) with optional whitespace
    r"\(\s*(\d+)\s*,\s*([\-\d\.]+)\s*,\s*([\-\d\.]+)\s*\)"
)


GUID_RE = re.compile(
    r"^(?P<entity_type>[A-Za-z]+)-(?P<id_a>\d+)(?:-(?P<id_b>\d+))?$"
)


# ============================================================
# Primitive Coercion
# ============================================================


def safe_int(value: Any) -> Optional[int]:
    try:
        if value is None or value == "":
            return None

        return int(value)

    except Exception:
        return None



def safe_float(value: Any) -> Optional[float]:
    try:
        if value is None or value == "":
            return None

        return float(value)

    except Exception:
        return None



def safe_bool(value: Any) -> Optional[bool]:

    if value is None:
        return None

    if isinstance(value, bool):
        return value

    normalized = str(value).strip().lower()

    if normalized in {"1", "true", "yes", "y"}:
        return True

    if normalized in {"0", "false", "no", "n"}:
        return False

    return None

# ============================================================
# Timestamp Parsing
# ============================================================


def parse_timestamp(value: str) -> Optional[datetime]:

    if not value:
        return None

    try:
        return datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

    except Exception:
        return None


# ============================================================
# Modifier Parsing
# ============================================================


def parse_modifier_blob(
    blob: str,
) -> List[ModifierSnapshot]:

    if not blob:
        return []

    snapshots: List[ModifierSnapshot] = []

    for match in RESOURCE_BLOB_RE.finditer(blob):

        modifier_type, value, _unused_maximum = match.groups()

        parsed = ModifierSnapshot(
            modifier_type=int(modifier_type),
            value=float(value),
        )

        snapshots.append(parsed)

    return snapshots


# ============================================================
# GUID Parsing
# ============================================================


def parse_guid(guid: str) -> Dict[str, Any]:

    if not guid:
        return {
            "raw": guid,
            "entity_type": None,
            "id_a": None,
            "id_b": None,
        }

    match = GUID_RE.match(guid)

    if not match:
        return {
            "raw": guid,
            "entity_type": None,
            "id_a": None,
            "id_b": None,
        }

    groups = match.groupdict()

    return {
        "raw": guid,
        "entity_type": groups["entity_type"],
        "id_a": safe_int(groups["id_a"]),
        "id_b": safe_int(groups["id_b"]),
    }


# ============================================================
# Position Helpers
# ============================================================


def build_position_snapshot(
    x: Any,
    y: Any,
    z: Any = None,
    facing: Any = None,
) -> Optional[PositionSnapshot]:

    parsed_x = safe_float(x)
    parsed_y = safe_float(y)

    if parsed_x is None or parsed_y is None:
        return None

    return PositionSnapshot(
        x=parsed_x,
        y=parsed_y,
        z=safe_float(z),
        facing=safe_float(facing),
    )


# ============================================================
# Enum Coercion
# ============================================================


def coerce_combat_result(
    value: str,
) -> CombatResult:

    if not value:
        return CombatResult.UNKNOWN

    try:
        return CombatResult(value)

    except Exception:
        return CombatResult.UNKNOWN



def coerce_damage_type(
    value: str,
) -> DamageType:

    if not value:
        return DamageType.UNKNOWN

    try:
        return DamageType(value)

    except Exception:
        return DamageType.UNKNOWN


# ============================================================
# Schema Type Coercion
# ============================================================


def coerce_field_value(
    value: Any,
    target_type: Type[Any] | str,
) -> Any:

    if value is None:
        return None

    if target_type == int:
        return safe_int(value)

    if target_type == float:
        return safe_float(value)

    if target_type == bool:
        return safe_bool(value)

    if target_type == str:
        return str(value)

    return value


# ============================================================
# JSON Helpers
# ============================================================


def safe_json_loads(value: str) -> Any:

    if not value:
        return None

    try:
        return json.loads(value)

    except Exception:
        return None


# ============================================================
# Misc Helpers
# ============================================================


def chunk_list(
    values: List[Any],
    size: int,
) -> List[List[Any]]:

    if size <= 0:
        raise ValueError("chunk size must be > 0")

    return [
        values[i:i + size]
        for i in range(0, len(values), size)
    ]



def format_duration(seconds: float) -> str:

    total_seconds = int(seconds)

    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    if hours > 0:
        return f"{hours:02}:{minutes:02}:{seconds:02}"

    return f"{minutes:02}:{seconds:02}"
