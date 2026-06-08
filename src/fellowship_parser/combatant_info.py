"""Helpers for decoding COMBATANT_INFO structured fields.

These are lightweight, well-documented stubs that will be replaced
by a schema-driven implementation consuming docs/schema/combat_field_map.json.
"""

from typing import Any, Dict, List, Optional, Tuple
import json
import re
from .enums.rarity_ids import RARITY as _RARITY
from .enums.gem_colors import GEM_COLORS as _GEM_COLORS
from .enums.stat_ids import STAT_IDS as _STAT_IDS
from .enums.equipment_slots import EQUIPMENT_SLOTS as _EQUIPMENT_SLOTS


def _try_json(value: Optional[str]):
    if not value:
        return None
    try:
        return json.loads(value)
    except Exception:
        return None


def _split_listlike(value: str) -> List[str]:
    """Split a listlike string into top-level items.

    Handles JSON lists, top-level bracketed tuples, or comma/semicolon separated lists.
    """

    parsed = _try_json(value)

    if isinstance(parsed, list):
        return parsed

    s = str(value).strip()

    # extract top-level parenthesized tuples: (a,b,c)...
    tuples: List[str] = []

    depth = 0
    buf = []
    for ch in s:
        if ch == "(" and depth == 0:
            depth = 1
            buf = []
            continue
        if ch == "(" and depth > 0:
            depth += 1
            buf.append(ch)
            continue
        if ch == ")":
            depth -= 1
            if depth == 0:
                tuples.append("(" + "".join(buf) + ")")
                buf = []
                continue
            else:
                buf.append(ch)
                continue
        if depth > 0:
            buf.append(ch)
        else:
            # outside parentheses, collect nothing
            pass

    if tuples:
        return tuples

    # fallback: split on semicolon or pipe or comma
    if ";" in s:
        parts = [p.strip() for p in s.split(";") if p.strip()]
        return parts

    if "|" in s:
        parts = [p.strip() for p in s.split("|") if p.strip()]
        return parts

    parts = [p.strip() for p in s.split(",") if p.strip()]
    return parts


def _parse_tuple(text: str) -> List[Any]:
    """Parse a simple parenthesized tuple string into components.

    This is a lightweight parser that understands nested parentheses and numeric conversion.
    """

    s = text.strip()
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1]

    parts: List[str] = []
    depth = 0
    buf = []
    for ch in s:
        if ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
            continue
        if ch == "(" :
            depth += 1
            buf.append(ch)
            continue
        if ch == ")":
            depth -= 1
            buf.append(ch)
            continue
        buf.append(ch)

    if buf:
        parts.append("".join(buf).strip())

    out: List[Any] = []
    for p in parts:
        # nested list
        if p.startswith("(") and p.endswith(")"):
            out.append(_parse_tuple(p))
            continue
        # try numeric
        if re.match(r"^-?\d+$", p):
            out.append(int(p))
            continue
        if re.match(r"^-?\d+\.\d+$", p):
            try:
                out.append(float(p))
                continue
            except Exception:
                pass
        # strip quotes
        if len(p) >= 2 and ((p[0] == '"' and p[-1] == '"') or (p[0] == "'" and p[-1] == "'")):
            out.append(p[1:-1])
            continue
        out.append(p)

    return out


def decode_stats_block(value: Optional[str]) -> List[Dict[str, Any]]:
    if not value:
        return []

    parsed = _try_json(value)
    if isinstance(parsed, list):
        # normalize to index:value pairs
        out = []
        for i, v in enumerate(parsed):
            out.append({"index": i, "value": v})
        return out

    parts = _split_listlike(value)
    out = []
    for i, p in enumerate(parts):
        try:
            val = int(p)
        except Exception:
            try:
                val = float(p)
            except Exception:
                val = p
        out.append({"index": i, "value": val})
    return out


def decode_talent_block(value: Optional[str]) -> List[int]:
    if not value:
        return []

    parsed = _try_json(value)
    if isinstance(parsed, list):
        return [int(x) for x in parsed if isinstance(x, (int, str))]

    parts = _split_listlike(value)
    out = []
    for p in parts:
        try:
            out.append(int(p))
        except Exception:
            continue
    return out


def decode_gem_power_block(value: Optional[str]) -> Dict[str, int]:
    parsed = _try_json(value)
    out = {}
    # prefer GEM_COLORS mapping if available
    try:
        color_map = {i: n for i, n in _GEM_COLORS.items()}
    except Exception:
        color_map = {0: "red", 1: "purple", 2: "yellow", 3: "green", 4: "blue", 5: "white"}

    if isinstance(parsed, list):
        for i, v in enumerate(parsed):
            name = color_map.get(i, str(i))
            try:
                out[name] = int(v)
            except Exception:
                out[name] = v
        return out

    parts = _split_listlike(value)
    for i, p in enumerate(parts):
        name = color_map.get(i, str(i))
        try:
            out[name] = int(p)
        except Exception:
            out[name] = p
    return out


def decode_equipment_block(value: Optional[str]) -> List[Dict[str, Any]]:
    if not value:
        return []

    parts = _split_listlike(value)
    out: List[Dict[str, Any]] = []

    for part in parts:
        # part may be parenthesized tuple
        if isinstance(part, list):
            # already parsed JSON
            entry = part
        else:
            entry = _parse_tuple(part) if str(part).startswith("(") else [part]

        # map known tuple indices
        item: Dict[str, Any] = {}
        from .constants import (
            EQUIP_IDX_ITEM_ID,
            EQUIP_IDX_ITEM_LEVEL,
            EQUIP_IDX_RARITY,
            EQUIP_IDX_UPGRADE_BUCKET,
            EQUIP_IDX_ITEM_FLAGS,
            EQUIP_IDX_CURRENT_UPGRADE,
            EQUIP_IDX_ENHANCEMENT_TEMPLATE,
            EQUIP_IDX_BONUSES,
        )

        def _get_idx(entry, idx):
            try:
                return entry[idx] if len(entry) > idx else None
            except Exception:
                return None

        try:
            item["item_id"] = int(_get_idx(entry, EQUIP_IDX_ITEM_ID)) if _get_idx(entry, EQUIP_IDX_ITEM_ID) is not None else None
        except Exception:
            item["item_id"] = _get_idx(entry, EQUIP_IDX_ITEM_ID)

        try:
            item["item_level"] = int(_get_idx(entry, EQUIP_IDX_ITEM_LEVEL)) if _get_idx(entry, EQUIP_IDX_ITEM_LEVEL) is not None else None
        except Exception:
            item["item_level"] = _get_idx(entry, EQUIP_IDX_ITEM_LEVEL)

        try:
            item["rarity_id"] = int(_get_idx(entry, EQUIP_IDX_RARITY)) if _get_idx(entry, EQUIP_IDX_RARITY) is not None else None
        except Exception:
            item["rarity_id"] = _get_idx(entry, EQUIP_IDX_RARITY)

        # try to map to human-friendly names if enums populated
        try:
            item["rarity_name"] = _RARITY.get(item.get("rarity_id"))
        except Exception:
            item["rarity_name"] = None

        try:
            item["upgrade_track_bucket"] = int(_get_idx(entry, EQUIP_IDX_UPGRADE_BUCKET)) if _get_idx(entry, EQUIP_IDX_UPGRADE_BUCKET) is not None else None
        except Exception:
            item["upgrade_track_bucket"] = _get_idx(entry, EQUIP_IDX_UPGRADE_BUCKET)

        try:
            item["item_flags"] = int(_get_idx(entry, EQUIP_IDX_ITEM_FLAGS)) if _get_idx(entry, EQUIP_IDX_ITEM_FLAGS) is not None else None
        except Exception:
            item["item_flags"] = _get_idx(entry, EQUIP_IDX_ITEM_FLAGS)

        try:
            item["current_upgrade_level"] = int(_get_idx(entry, EQUIP_IDX_CURRENT_UPGRADE)) if _get_idx(entry, EQUIP_IDX_CURRENT_UPGRADE) is not None else None
        except Exception:
            item["current_upgrade_level"] = _get_idx(entry, EQUIP_IDX_CURRENT_UPGRADE)

        try:
            item["enhancement_template_id"] = int(_get_idx(entry, EQUIP_IDX_ENHANCEMENT_TEMPLATE)) if _get_idx(entry, EQUIP_IDX_ENHANCEMENT_TEMPLATE) is not None else None
        except Exception:
            item["enhancement_template_id"] = _get_idx(entry, EQUIP_IDX_ENHANCEMENT_TEMPLATE)

        # bonuses may be nested as a list of tuples at bonuses index
        bonuses = []
        b = _get_idx(entry, EQUIP_IDX_BONUSES)

        if isinstance(b, list):
            # each element may be tuple-like
            for sub in b:
                def _safe_int_at(seq, idx):
                    try:
                        val = seq[idx]
                    except Exception:
                        return None
                    try:
                        return int(val)
                    except Exception:
                        return None

                if isinstance(sub, list):
                    bonus_type = _safe_int_at(sub, 0)
                    bonus_val = _safe_int_at(sub, 1)
                    if bonus_type is not None and bonus_val is not None:
                        bonuses.append({"bonus_type_id": bonus_type, "value": bonus_val, "bonus_name": _STAT_IDS.get(bonus_type)})
                    else:
                        bonuses.append({"raw": sub})
                else:
                    bonuses.append({"raw": sub})

        else:
            # parse textually
            subparts = _split_listlike(str(b))
            for sp in subparts:
                tup = _parse_tuple(sp) if str(sp).startswith("(") else None
                def _safe_int_at(seq, idx):
                    try:
                        val = seq[idx]
                    except Exception:
                        return None
                    try:
                        return int(val)
                    except Exception:
                        return None

                if tup:
                    bonus_type = _safe_int_at(tup, 0)
                    bonus_val = _safe_int_at(tup, 1)
                    if bonus_type is not None and bonus_val is not None:
                        bonuses.append({"bonus_type_id": bonus_type, "value": bonus_val, "bonus_name": _STAT_IDS.get(bonus_type)})
                    else:
                        bonuses.append({"raw": tup})
        item["bonuses"] = bonuses

        out.append(item)

    return out


def decode_progression_block(value: Optional[str]) -> List[Dict[str, Any]]:
    if not value:
        return []

    parts = _split_listlike(value)
    out: List[Dict[str, Any]] = []
    for p in parts:
        tup = _parse_tuple(p) if str(p).startswith("(") else None
        if tup:
            out.append({"tuple": tup})
        else:
            out.append({"raw": p})
    return out


def decode_active_effects_block(value: Optional[str]) -> List[Dict[str, Any]]:
    if not value:
        return []
    parsed = _try_json(value)
    if isinstance(parsed, list):
        return parsed
    parts = _split_listlike(value)
    out: List[Dict[str, Any]] = []
    for p in parts:
        tup = _parse_tuple(p) if str(p).startswith("(") else None
        if tup:
            out.append({"tuple": tup})
        else:
            out.append({"raw": p})
    return out


def decode_combatant_info_from_fields(fields: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize and decode COMBATANT_INFO fields from event payload dict.

    Accepts multiple possible field names (stats/stat_block/list_blob, talents/talent_ids, equipment/equipment, etc.)
    and returns a normalized dict with parsed structures.
    """

    out: Dict[str, Any] = {}

    # find candidates
    stat_keys = ["stat_block", "stats", "list_blob"]
    talent_keys = ["talent_ids", "talents"]
    gem_keys = ["gem_power_block", "gem_power", "gems"]
    equipment_keys = ["equipment", "equipment_block"]
    progression_keys = ["player_flag_block", "progression", "progression_block"]
    active_keys = ["active_effects", "active_effects_block"]

    def _pick(keys: List[str]):
        for k in keys:
            if k in fields and fields.get(k) not in (None, ""):
                return fields.get(k)
        return None

    out["stats"] = decode_stats_block(_pick(stat_keys))
    out["talents"] = decode_talent_block(_pick(talent_keys))
    out["gems"] = decode_gem_power_block(_pick(gem_keys))
    out["equipment"] = decode_equipment_block(_pick(equipment_keys))
    out["progression"] = decode_progression_block(_pick(progression_keys))
    out["active_effects"] = decode_active_effects_block(_pick(active_keys))

    # copy simple metadata
    for meta in ("snapshot_id", "src_guid", "src_name", "flag_0_1", "class_or_archetype_id", "avg_item_level", "hero_id", "player_flag_block", "reserved_blob"):
        if meta in fields:
            out[meta] = fields.get(meta)

    return out
