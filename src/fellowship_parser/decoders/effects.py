from typing import Any, Dict, List, Optional


def parse_effect_entry(entry: Any) -> Optional[Dict[str, Any]]:
    """Normalize an effect tuple or dict into a dict.

    This is intentionally minimal; expand as needed when integrating effect-specific logic.
    """

    if entry is None:
        return None

    if isinstance(entry, dict):
        return entry

    if isinstance(entry, (list, tuple)):
        out: Dict[str, Any] = {}
        for i, v in enumerate(entry):
            out[f"field_{i}"] = v
        return out

    return None


def parse_effect_list(values: List[Any]) -> List[Dict[str, Any]]:
    return [v for v in (parse_effect_entry(x) for x in values) if v]
