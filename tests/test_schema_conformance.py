from __future__ import annotations

import json
from dataclasses import fields as dataclass_fields
from pathlib import Path

from fellowship_parser.events import ResourceChangedEvent
from fellowship_parser.combatant_info import decode_combatant_info_from_fields
from fellowship_parser.schemas import SCHEMAS


ROOT = Path(__file__).resolve().parents[1]
RAW_SCHEMA = json.loads((ROOT / "docs" / "schema" / "combat_field_map.json").read_text())
FIELD_RENAMES = {
    "src_guid": "source_guid",
    "src_name": "source_name",
    "dst_guid": "target_guid",
    "dst_name": "target_name",
    "amount": "primary_amount",
    "list_blob": "source_modifier_snapshot",
    "coord_x": "source_x",
    "coord_y": "source_y",
}

PACKET_FIELD_RENAMES = {
    "COMBATANT_INFO": {"list_blob": "stat_block"},
    "DUNGEON_START": {"list_blob": "dungeon_modifiers"},
    "DUNGEON_END": {"list_blob": "dungeon_modifiers"},
}


def _variant(entry: dict) -> dict:
    variants = entry["variants"]
    assert len(variants) == 1
    return next(iter(variants.values()))


def test_every_documented_packet_family_has_parser_schema():
    missing = sorted(set(RAW_SCHEMA) - set(SCHEMAS))
    assert missing == []


def test_field_counts_match_documented_schema():
    mismatches = []
    for packet, entry in RAW_SCHEMA.items():
        if packet not in SCHEMAS:
            continue
        raw_variant = _variant(entry)
        parser_variant = next(iter(SCHEMAS[packet].variants.values()))
        if raw_variant["field_count"] != parser_variant.field_count:
            mismatches.append((packet, raw_variant["field_count"], parser_variant.field_count))
    assert mismatches == []


def test_resource_changed_event_dataclass_matches_documented_count():
    packet = "RESOURCE_CHANGED"
    raw_variant = _variant(RAW_SCHEMA[packet])
    parser_variant = next(iter(SCHEMAS[packet].variants.values()))
    assert raw_variant["field_count"] == 11
    assert parser_variant.field_count == 11
    assert "label" not in {field.name for field in dataclass_fields(ResourceChangedEvent)}


def test_documented_raw_fields_are_represented():
    missing = []
    for packet, entry in RAW_SCHEMA.items():
        if packet not in SCHEMAS:
            continue
        raw_variant = _variant(entry)
        raw_fields = list(raw_variant["map"].keys())
        parser_fields = {field.name for field in dataclass_fields(SCHEMAS[packet].event_class)}
        for field in raw_fields:
            if field in parser_fields:
                continue
            if FIELD_RENAMES.get(field) in parser_fields:
                continue
            if PACKET_FIELD_RENAMES.get(packet, {}).get(field) in parser_fields:
                continue
            missing.append((packet, field))
    assert missing == []


def test_combatant_info_raw_field_preservation():
    packet = "COMBATANT_INFO"
    raw_map = _variant(RAW_SCHEMA[packet])["map"]
    raw_fields = set(raw_map.keys())
    parser_variant = next(iter(SCHEMAS[packet].variants.values()))
    parser_fields = {field.name for field in parser_variant.fields}
    assert raw_fields - {"list_blob"} <= parser_fields
    assert raw_map["list_blob"] == raw_map["stat_block"]
    assert "stat_block" in parser_fields
    assert "list_blob" not in parser_fields


def test_combatant_info_decoder_accepts_list_blob_alias():
    decoded = decode_combatant_info_from_fields({
        "list_blob": "[1, 2, 3]",
        "snapshot_id": "snap-1",
    })

    assert decoded["stats"] == [
        {"index": 0, "value": 1},
        {"index": 1, "value": 2},
        {"index": 2, "value": 3},
    ]
    assert decoded["snapshot_id"] == "snap-1"


def test_map_change_raw_schema_alignment():
    packet = "MAP_CHANGE"
    raw_variant = _variant(RAW_SCHEMA[packet])
    parser_variant = next(iter(SCHEMAS[packet].variants.values()))
    parser_fields = [field.name for field in parser_variant.fields]
    assert raw_variant["field_count"] == 6
    assert parser_variant.field_count == 6
    assert parser_fields[:4] == ["ability_id", "ability_name", "coord_x", "coord_y"]


def test_zone_change_four_field_preservation():
    packet = "ZONE_CHANGE"
    parser_variant = next(iter(SCHEMAS[packet].variants.values()))
    assert parser_variant.field_count == 4
    assert [field.name for field in parser_variant.fields] == ["zone_name", "zone_id", "map_id", "raw_tail"]


def test_unit_death_eight_field_preservation():
    packet = "UNIT_DEATH"
    raw_variant = _variant(RAW_SCHEMA[packet])
    parser_variant = next(iter(SCHEMAS[packet].variants.values()))
    assert raw_variant["field_count"] == 8
    assert parser_variant.field_count == 8
    parser_fields = {field.name for field in parser_variant.fields}
    assert {"source_guid", "source_name", "target_guid", "target_name"} <= parser_fields


def test_resource_changed_eleven_field_preservation():
    packet = "RESOURCE_CHANGED"
    raw_variant = _variant(RAW_SCHEMA[packet])
    parser_variant = next(iter(SCHEMAS[packet].variants.values()))
    assert raw_variant["field_count"] == 11
    assert parser_variant.field_count == 11
    parser_fields = {field.name for field in parser_variant.fields}
    assert {"source_guid", "source_name", "target_guid", "target_name", "modifier_type"} <= parser_fields
