from typing import Any, Dict, List, Optional
from ..utils import safe_int, safe_float


def _parse_simple_tuple_string(s: str) -> List[Any]:
    s = s.strip()
    if s.startswith("(") and s.endswith(")"):
        s = s[1:-1]
    parts = [p.strip() for p in s.split(",") if p.strip()]
    out: List[Any] = []
    for p in parts:
        if p.isdigit() or (p.startswith("-") and p[1:].isdigit()):
            out.append(int(p))
            continue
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


def parse_resource_tuple(entry: Any) -> Optional[Dict[str, Any]]:
    """Parse a resource tuple-like entry into a dict.

    Expected forms: (type, current, maximum) or dicts with keys.
    """

    if entry is None:
        return None

    if isinstance(entry, dict):
        return {
            "type": entry.get("type"),
            "current": entry.get("current") or entry.get("value"),
            "maximum": entry.get("maximum") or entry.get("max"),
        }

    if isinstance(entry, (list, tuple)):
        try:
            return {
                "type": entry[0] if len(entry) > 0 else None,
                "current": entry[1] if len(entry) > 1 else None,
                "maximum": entry[2] if len(entry) > 2 else None,
            }
        except Exception:
            return None

    if isinstance(entry, str):
        parsed = None
        # try JSON
        try:
            import json

            parsed = json.loads(entry)
        except Exception:
            parsed = _parse_simple_tuple_string(entry)

        if isinstance(parsed, (list, tuple)):
            return parse_resource_tuple(parsed)
        # fallback: try to coerce single value
        try:
            val = safe_float(entry) or safe_int(entry)
        except Exception:
            val = entry
        return {"type": None, "current": val, "maximum": None}

    return None


def parse_resource_list(values: List[Any]) -> List[Dict[str, Any]]:
    return [v for v in (parse_resource_tuple(x) for x in values) if v]
