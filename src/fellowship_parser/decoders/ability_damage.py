from typing import Any, Dict, List, Optional


def parse_damage_payload(entry: Any) -> Optional[Dict[str, Any]]:
    """Normalize ability damage payloads into dicts.

    Placeholder implementation; expand with schema-driven parsing later.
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


def parse_damage_list(values: List[Any]) -> List[Dict[str, Any]]:
    return [v for v in (parse_damage_payload(x) for x in values) if v]
