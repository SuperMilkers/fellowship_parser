from typing import Any, Dict, List
from ..constants import MODIFIER_IDX_TYPE, MODIFIER_IDX_VALUE, MODIFIER_IDX_MAXIMUM


def parse_modifier_entry(modifier: Any) -> Dict[str, Any]:
    """Normalize a modifier entry (dict or tuple/list) into a dict with keys: type, value, maximum."""

    if modifier is None:
        return {}

    if isinstance(modifier, dict):
        return {
            "type": modifier.get("type") or modifier.get("modifier_type"),
            "value": modifier.get("value") or modifier.get("modifier_value"),
            "maximum": modifier.get("maximum") or modifier.get("max") or modifier.get("modifier_maximum"),
        }

    # dataclass or object with attributes (e.g., events.ModifierSnapshot)
    if hasattr(modifier, "modifier_type") or hasattr(modifier, "modifier_value") or hasattr(modifier, "value"):
        mtype = getattr(modifier, "modifier_type", None) or getattr(modifier, "type", None)
        mvalue = getattr(modifier, "value", None) or getattr(modifier, "modifier_value", None)
        mmax = getattr(modifier, "maximum", None) or getattr(modifier, "modifier_maximum", None) or getattr(modifier, "max", None)
        return {
            "type": mtype,
            "value": mvalue,
            "maximum": mmax,
        }

    if isinstance(modifier, (list, tuple)):
        mtype = None
        mvalue = None
        mmax = None

        if len(modifier) > MODIFIER_IDX_TYPE:
            mtype = modifier[MODIFIER_IDX_TYPE]

        if len(modifier) > MODIFIER_IDX_VALUE:
            mvalue = modifier[MODIFIER_IDX_VALUE]

        if len(modifier) > MODIFIER_IDX_MAXIMUM:
            mmax = modifier[MODIFIER_IDX_MAXIMUM]

        return {
            "type": mtype,
            "value": mvalue,
            "maximum": mmax,
        }

    return {"raw": modifier}


def parse_modifier_blob_list(modifiers: List[Any]) -> List[Dict[str, Any]]:
    return [parse_modifier_entry(m) for m in (modifiers or [])]
