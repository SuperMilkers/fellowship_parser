from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Type
from enum import IntEnum
import json
from pathlib import Path

from .events import (
    BuffApplyEvent,
    BuffRefreshEvent,
    BuffRemoveEvent,
    CastFailEvent,
    CastStartEvent,
    CastSuccessEvent,
    ChannelFailEvent,
    ChannelStartEvent,
    ChannelSuccessEvent,
    CombatantInfoEvent,
    DamageEvent,
    DeathEvent,
    DungeonEndEvent,
    DungeonStartEvent,
    EncounterEndEvent,
    EncounterStartEvent,
    GenericEvent,
    HealEvent,
    InterruptEvent,
    MapChangeEvent,
    RawPacketEvent,
    ResurrectEvent,
    ResourceChangedEvent,
    SummonEvent,
    SwingDamageEvent,
    UnknownEvent,
    ZoneChangeEvent,
)


@dataclass(slots=True, frozen=True)
class FieldDefinition:
    name: str
    field_type: Type[Any] | str
    optional: bool = True


@dataclass(slots=True, frozen=True)
class VariantSchema:
    field_count: int
    fields: List[FieldDefinition]


@dataclass(slots=True, frozen=True)
class EventSchema:
    event_name: str
    event_class: Type[Any]
    variants: Dict[int, VariantSchema] = field(default_factory=dict)


# ============================================================
# Shared Field Definitions
# ============================================================

SOURCE_TARGET_FIELDS = [
    FieldDefinition("source_guid", str),
    FieldDefinition("source_name", str),
    FieldDefinition("target_guid", str),
    FieldDefinition("target_name", str),
]

ABILITY_FIELDS = [
    FieldDefinition("ability_id", int),
    FieldDefinition("ability_name", str),
]

POSITION_FIELDS = [
    FieldDefinition("x", float),
    FieldDefinition("y", float),
    FieldDefinition("z", float),
    FieldDefinition("facing", float),
]

# ============================================================
# Extended State/Damage Fields
# ============================================================


class AbilityHitTypes(IntEnum):
    MISS_OR_BLOCK = 0
    HIT = 1
    CRITICAL = 2
    GRIEVOUS = 22


class AbilityTypes(IntEnum):
    PHYSICAL = 0
    MAGICAL = 1
    STAGGER = 8


class ResourceTypes(IntEnum):
    MANA = 1
    CLASS_RESOURCE = 2
    UNKNOWN_3 = 3
    SPIRIT = 4
    UNKNOWN_5 = 5
    UNKNOWN_6 = 6
    STAGGER = 7


# `ModifierTypes` was an alias for resource-like modifier semantics.
# Use `ResourceTypes` instead to avoid duplication.
ModifierTypes = ResourceTypes


EXTENDED_SOURCE_STATE_FIELDS = [
    FieldDefinition("source_x", float),
    FieldDefinition("source_y", float),
    FieldDefinition("source_facing", float),
    FieldDefinition("source_modifier_snapshot", list),
]

EXTENDED_TARGET_STATE_FIELDS = [
    FieldDefinition("target_current_hp", float),
    FieldDefinition("target_max_hp", float),
    FieldDefinition("target_absorb_or_shield", float),
    FieldDefinition("target_x", float),
    FieldDefinition("target_y", float),
    FieldDefinition("target_facing", float),
    FieldDefinition("target_modifier_snapshot", list),
]

EXTENDED_DAMAGE_FIELDS = [
    FieldDefinition("ability_id", int),
    FieldDefinition("ability_name", str),
    FieldDefinition("source_ability_id", int),
    FieldDefinition("auxiliary_modifier_id", int),
    FieldDefinition("auxiliary_damage_payload", int),
    FieldDefinition("optional_sentinel_payload", int),
    FieldDefinition("rare_auxiliary_payload", int),
    FieldDefinition("primary_amount", float),
    FieldDefinition("school", AbilityTypes),
    FieldDefinition("result", AbilityHitTypes),
    FieldDefinition("local_lineage_id", int),
    FieldDefinition("root_lineage_id", int),
    FieldDefinition("unknown_int", int),
]

RAW_TAIL_FIELDS = [
    FieldDefinition(f"raw_tail_{index}", str)
    for index in range(28)
]


# ============================================================
# Schema Registry
# ============================================================

SCHEMAS: Dict[str, EventSchema] = {

    # ========================================================
    # DAMAGE
    # ========================================================

    "ABILITY_DAMAGE": EventSchema(
        event_name="ABILITY_DAMAGE",
        event_class=DamageEvent,
        variants={
            28: VariantSchema(
                field_count=28,
                fields=[
                    *SOURCE_TARGET_FIELDS,
                    *EXTENDED_DAMAGE_FIELDS,
                    *EXTENDED_SOURCE_STATE_FIELDS,
                    *EXTENDED_TARGET_STATE_FIELDS,
                ],
            ),
        },
    ),

    "ABILITY_PERIODIC_DAMAGE": EventSchema(
        event_name="ABILITY_PERIODIC_DAMAGE",
        event_class=DamageEvent,
        variants={
            28: VariantSchema(
                field_count=28,
                fields=[
                    *SOURCE_TARGET_FIELDS,
                    *EXTENDED_DAMAGE_FIELDS,
                    *EXTENDED_SOURCE_STATE_FIELDS,
                    *EXTENDED_TARGET_STATE_FIELDS,
                ],
            ),
        },
    ),

    "SWING_DAMAGE": EventSchema(
        event_name="SWING_DAMAGE",
        event_class=SwingDamageEvent,
        variants={
            28: VariantSchema(
                field_count=28,
                fields=[
                    *SOURCE_TARGET_FIELDS,
                    *EXTENDED_DAMAGE_FIELDS,
                    *EXTENDED_SOURCE_STATE_FIELDS,
                    *EXTENDED_TARGET_STATE_FIELDS,
                ],
            ),
        },
    ),

    # ========================================================
    # HEALING
    # ========================================================

    "ABILITY_HEAL": EventSchema(
        event_name="ABILITY_HEAL",
        event_class=HealEvent,
        variants={
            28: VariantSchema(
                field_count=28,
                fields=[
                    *SOURCE_TARGET_FIELDS,
                    *EXTENDED_DAMAGE_FIELDS,
                    *EXTENDED_SOURCE_STATE_FIELDS,
                    *EXTENDED_TARGET_STATE_FIELDS,
                ],
            ),
        },
    ),

    # ========================================================
    # CASTS
    # ========================================================

    "ABILITY_CAST_START": EventSchema(
        event_name="ABILITY_CAST_START",
        event_class=CastStartEvent,
        variants={
            15: VariantSchema(
                field_count=15,
                fields=[
                    FieldDefinition("source_guid", str),
                    FieldDefinition("source_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("unknown_flag", int),
                    FieldDefinition("target_guid", str),
                    FieldDefinition("target_name", str),
                    *EXTENDED_SOURCE_STATE_FIELDS,
                    FieldDefinition("cast_time_seconds", float),
                ],
            ),
        },
    ),

    "ABILITY_CAST_SUCCESS": EventSchema(
        event_name="ABILITY_CAST_SUCCESS",
        event_class=CastSuccessEvent,
        variants={
            14: VariantSchema(
                field_count=14,
                fields=[
                    FieldDefinition("source_guid", str),
                    FieldDefinition("source_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("unknown_flag", int),
                    FieldDefinition("target_guid", str),
                    FieldDefinition("target_name", str),
                    *EXTENDED_SOURCE_STATE_FIELDS,
                ],
            ),
        },
    ),

    "ABILITY_ACTIVATED": EventSchema(
        event_name="ABILITY_ACTIVATED",
        event_class=GenericEvent,
        variants={
            14: VariantSchema(
                field_count=14,
                fields=[
                    FieldDefinition("source_guid", str),
                    FieldDefinition("source_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("unknown_flag", int),
                    FieldDefinition("target_guid", str),
                    FieldDefinition("target_name", str),
                    *EXTENDED_SOURCE_STATE_FIELDS,
                ],
            ),
        },
    ),

    "ABILITY_CAST_FAIL": EventSchema(
        event_name="ABILITY_CAST_FAIL",
        event_class=CastFailEvent,
        variants={
            15: VariantSchema(
                field_count=15,
                fields=[
                    FieldDefinition("source_guid", str),
                    FieldDefinition("source_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("unknown_flag", int),
                    FieldDefinition("target_guid", str),
                    FieldDefinition("target_name", str),
                    *EXTENDED_SOURCE_STATE_FIELDS,
                    FieldDefinition("fail_reason", str),
                ],
            ),
        },
    ),

    # ========================================================
    # CHANNELS
    # ========================================================

    "ABILITY_CHANNEL_START": EventSchema(
        event_name="ABILITY_CHANNEL_START",
        event_class=ChannelStartEvent,
        variants={
            15: VariantSchema(
                field_count=15,
                fields=[
                    FieldDefinition("source_guid", str),
                    FieldDefinition("source_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("unknown_flag", int),
                    FieldDefinition("target_guid", str),
                    FieldDefinition("target_name", str),
                    *EXTENDED_SOURCE_STATE_FIELDS,
                    FieldDefinition("channel_duration_seconds", float),
                ],
            ),
        },
    ),

    "ABILITY_CHANNEL_SUCCESS": EventSchema(
        event_name="ABILITY_CHANNEL_SUCCESS",
        event_class=ChannelSuccessEvent,
        variants={
            14: VariantSchema(
                field_count=14,
                fields=[
                    FieldDefinition("source_guid", str),
                    FieldDefinition("source_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("unknown_flag", int),
                    FieldDefinition("target_guid", str),
                    FieldDefinition("target_name", str),
                    *EXTENDED_SOURCE_STATE_FIELDS,
                ],
            ),
        },
    ),

    "ABILITY_CHANNEL_FAIL": EventSchema(
        event_name="ABILITY_CHANNEL_FAIL",
        event_class=ChannelFailEvent,
        variants={
            15: VariantSchema(
                field_count=15,
                fields=[
                    FieldDefinition("source_guid", str),
                    FieldDefinition("source_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("unknown_flag", int),
                    FieldDefinition("target_guid", str),
                    FieldDefinition("target_name", str),
                    *EXTENDED_SOURCE_STATE_FIELDS,
                    FieldDefinition("fail_reason", str),
                ],
            ),
        },
    ),

    # ========================================================
    # BUFFS
    # ========================================================

    "EFFECT_APPLIED": EventSchema(
        event_name="EFFECT_APPLIED",
        event_class=BuffApplyEvent,
        variants={
            19: VariantSchema(
                field_count=19,
                fields=[
                    *SOURCE_TARGET_FIELDS,
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("duration_seconds", float),
                    FieldDefinition("stack_count", int),
                    FieldDefinition("aura_type", str),
                    *EXTENDED_TARGET_STATE_FIELDS,
                    FieldDefinition("source_ability_id", int),
                    FieldDefinition("source_ability_name", str),
                    FieldDefinition("unknown_flag", int),
                ],
            ),
        },
    ),

    "EFFECT_REFRESHED": EventSchema(
        event_name="EFFECT_REFRESHED",
        event_class=BuffRefreshEvent,
        variants={
            21: VariantSchema(
                field_count=21,
                fields=[
                    *SOURCE_TARGET_FIELDS,
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("duration_seconds", float),
                    FieldDefinition("stack_count", int),
                    FieldDefinition("aura_type", str),
                    *EXTENDED_TARGET_STATE_FIELDS,
                    FieldDefinition("source_ability_id", int),
                    FieldDefinition("source_ability_name", str),
                    FieldDefinition("unknown_flag", int),
                    FieldDefinition("refresher_guid", str),
                    FieldDefinition("refresher_name", str),
                ],
            ),
        },
    ),

    "EFFECT_REMOVED": EventSchema(
        event_name="EFFECT_REMOVED",
        event_class=BuffRemoveEvent,
        variants={
            19: VariantSchema(
                field_count=19,
                fields=[
                    *SOURCE_TARGET_FIELDS,
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("duration_seconds", float),
                    FieldDefinition("stack_count", int),
                    FieldDefinition("aura_type", str),
                    *EXTENDED_TARGET_STATE_FIELDS,
                    FieldDefinition("source_ability_id", int),
                    FieldDefinition("source_ability_name", str),
                    FieldDefinition("unknown_flag", int),
                ],
            ),
        },
    ),

    # ========================================================
    # INTERRUPTS
    # ========================================================

    "INTERRUPT": EventSchema(
        event_name="INTERRUPT",
        event_class=InterruptEvent,
        variants={
            8: VariantSchema(
                field_count=8,
                fields=[
                    *SOURCE_TARGET_FIELDS,
                    *ABILITY_FIELDS,
                    FieldDefinition("interrupted_ability_id", int),
                    FieldDefinition("interrupted_ability_name", str),
                ],
            ),
        },
    ),

    # ========================================================
    # DEATHS / RESURRECTS
    # ========================================================

    "UNIT_DEATH": EventSchema(
        event_name="UNIT_DEATH",
        event_class=DeathEvent,
        variants={
            8: VariantSchema(
                field_count=8,
                fields=[
                    *SOURCE_TARGET_FIELDS,
                    *RAW_TAIL_FIELDS[:4],
                ],
            ),
        },
    ),

    "RESURRECT": EventSchema(
        event_name="RESURRECT",
        event_class=ResurrectEvent,
        variants={
            7: VariantSchema(
                field_count=7,
                fields=[
                    *SOURCE_TARGET_FIELDS,
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("raw_tail_0", str),
                ],
            ),
        },
    ),

    # ========================================================
    # SUMMONS
    # ========================================================

    "SUMMON": EventSchema(
        event_name="SUMMON",
        event_class=SummonEvent,
        variants={
            6: VariantSchema(
                field_count=6,
                fields=[
                    FieldDefinition("source_guid", str),
                    FieldDefinition("source_name", str),
                    FieldDefinition("summoned_guid", str),
                    FieldDefinition("summoned_name", str),
                    FieldDefinition("target_guid", str),
                    FieldDefinition("target_name", str),
                ],
            ),
        },
    ),

    # ========================================================
    # COMBATANT INFO
    # ========================================================

    "COMBATANT_INFO": EventSchema(
        event_name="COMBATANT_INFO",
        event_class=CombatantInfoEvent,
        variants={
            13: VariantSchema(
                field_count=13,
                fields=[
                    FieldDefinition("snapshot_id", str),
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("flag_0_1", int),
                    FieldDefinition("class_or_archetype_id", int),
                    FieldDefinition("avg_item_level", float),
                    FieldDefinition("stat_block", str),
                    FieldDefinition("talent_ids", str),
                    FieldDefinition("gem_power_block", str),
                    FieldDefinition("equipment", str),
                    FieldDefinition("hero_id", int),
                    FieldDefinition("player_flag_block", str),
                    FieldDefinition("reserved_blob", str),
                ],
            ),
        },
    ),

    # ========================================================
    # ENCOUNTERS
    # ========================================================

    "ENCOUNTER_START": EventSchema(
        event_name="ENCOUNTER_START",
        event_class=EncounterStartEvent,
        variants={
            2: VariantSchema(
                field_count=2,
                fields=[
                    FieldDefinition("encounter_id", int),
                    FieldDefinition("list_blob", str),
                ],
            ),
        },
    ),

    "ENCOUNTER_END": EventSchema(
        event_name="ENCOUNTER_END",
        event_class=EncounterEndEvent,
        variants={
            3: VariantSchema(
                field_count=3,
                fields=[
                    FieldDefinition("encounter_id", int),
                    FieldDefinition("list_blob", str),
                    FieldDefinition("success", int),
                ],
            ),
        },
    ),

    # ========================================================
    # DUNGEONS
    # ========================================================

    "DUNGEON_START": EventSchema(
        event_name="DUNGEON_START",
        event_class=DungeonStartEvent,
        variants={
            5: VariantSchema(
                field_count=5,
                fields=[
                    FieldDefinition("dungeon_name", str),
                    FieldDefinition("zone_id", int),
                    FieldDefinition("difficulty", int),
                    FieldDefinition("dungeon_modifiers", str),
                    FieldDefinition("unknown_flag", int),
                ],
            ),
        },
    ),

    "DUNGEON_END": EventSchema(
        event_name="DUNGEON_END",
        event_class=DungeonEndEvent,
        variants={
            9: VariantSchema(
                field_count=9,
                fields=[
                    FieldDefinition("dungeon_name", str),
                    FieldDefinition("zone_id", int),
                    FieldDefinition("difficulty", int),
                    FieldDefinition("dungeon_modifiers", str),
                    FieldDefinition("success", int),
                    FieldDefinition("score", int),
                    FieldDefinition("duration_seconds", float),
                    FieldDefinition("timed_completion_flag", int),
                    FieldDefinition("unknown_flag", int),
                ],
            ),
        },
    ),
    "COMBAT_START": EventSchema(
        event_name="COMBAT_START",
        event_class=EncounterStartEvent,
        variants={
            3: VariantSchema(
                field_count=3,
                fields=[
                    FieldDefinition("encounter_id", int),
                    FieldDefinition("encounter_name", str),
                    FieldDefinition("difficulty", str),
                ],
            ),
        },
    ),

    "COMBAT_END": EventSchema(
        event_name="COMBAT_END",
        event_class=EncounterEndEvent,
        variants={
            5: VariantSchema(
                field_count=5,
                fields=[
                    FieldDefinition("encounter_id", int),
                    FieldDefinition("encounter_name", str),
                    FieldDefinition("difficulty", str),
                    FieldDefinition("success", bool),
                    FieldDefinition("duration_seconds", float),
                ],
            ),
        },
    ),
    "RESOURCE_CHANGED": EventSchema(
        event_name="RESOURCE_CHANGED",
        event_class=ResourceChangedEvent,
        variants={
            11: VariantSchema(
                field_count=11,
                fields=[
                    FieldDefinition("source_guid", str),
                    FieldDefinition("source_name", str),
                    FieldDefinition("target_guid", str),
                    FieldDefinition("target_name", str),
                    FieldDefinition("modifier_type", int),
                    FieldDefinition("coord_x", float),
                    FieldDefinition("coord_y", float),
                    FieldDefinition("coord_z", float),
                    FieldDefinition("coord_w", float),
                    FieldDefinition("delta", float),
                    FieldDefinition("value", float),
                    FieldDefinition("reserved", str),
                ],
            ),
        },
    ),

    "ZONE_CHANGE": EventSchema(
        event_name="ZONE_CHANGE",
        event_class=ZoneChangeEvent,
        variants={
            4: VariantSchema(
                field_count=4,
                fields=[
                    FieldDefinition("zone_name", str),
                    FieldDefinition("zone_id", int),
                    FieldDefinition("map_id", int),
                    FieldDefinition("raw_tail", str),
                ],
            ),
        },
    ),

    "MAP_CHANGE": EventSchema(
        event_name="MAP_CHANGE",
        event_class=MapChangeEvent,
        variants={
            6: VariantSchema(
                field_count=6,
                fields=[
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("coord_x", float),
                    FieldDefinition("coord_y", float),
                    FieldDefinition("raw_tail_0", str),
                    FieldDefinition("raw_tail_1", str),
                ],
            ),
        },
    ),

    "ABILITY_DISPEL": EventSchema(
        event_name="ABILITY_DISPEL",
        event_class=RawPacketEvent,
        variants={
            10: VariantSchema(
                field_count=10,
                fields=[
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("dst_guid", str),
                    FieldDefinition("dst_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    *RAW_TAIL_FIELDS[:4],
                ],
            ),
        },
    ),

    "ABILITY_INTERRUPT": EventSchema(
        event_name="ABILITY_INTERRUPT",
        event_class=RawPacketEvent,
        variants={
            8: VariantSchema(
                field_count=8,
                fields=[
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("dst_guid", str),
                    FieldDefinition("dst_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    *RAW_TAIL_FIELDS[:2],
                ],
            ),
        },
    ),

    "ABILITY_LIFESTEAL_HEAL": EventSchema(
        event_name="ABILITY_LIFESTEAL_HEAL",
        event_class=RawPacketEvent,
        variants={
            28: VariantSchema(
                field_count=28,
                fields=[
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("dst_guid", str),
                    FieldDefinition("dst_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("primary_amount", float),
                    FieldDefinition("coord_x", float),
                    FieldDefinition("coord_y", float),
                    FieldDefinition("list_blob", str),
                    *RAW_TAIL_FIELDS[:18],
                ],
            ),
        },
    ),

    "ABILITY_PERIODIC_HEAL": EventSchema(
        event_name="ABILITY_PERIODIC_HEAL",
        event_class=RawPacketEvent,
        variants={
            28: VariantSchema(
                field_count=28,
                fields=[
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("dst_guid", str),
                    FieldDefinition("dst_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("primary_amount", float),
                    FieldDefinition("school", str),
                    FieldDefinition("result", str),
                    FieldDefinition("coord_x", float),
                    FieldDefinition("coord_y", float),
                    FieldDefinition("list_blob", str),
                    *RAW_TAIL_FIELDS[:16],
                ],
            ),
        },
    ),

    "ALLY_DEATH": EventSchema(
        event_name="ALLY_DEATH",
        event_class=RawPacketEvent,
        variants={
            8: VariantSchema(
                field_count=8,
                fields=[
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("dst_guid", str),
                    FieldDefinition("dst_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    *RAW_TAIL_FIELDS[:2],
                ],
            ),
        },
    ),

    "DAMAGE_ABSORBED": EventSchema(
        event_name="DAMAGE_ABSORBED",
        event_class=RawPacketEvent,
        variants={
            12: VariantSchema(
                field_count=12,
                fields=[
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("dst_guid", str),
                    FieldDefinition("dst_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("amount", int),
                    *RAW_TAIL_FIELDS[:5],
                ],
            ),
        },
    ),

    "EVENT_INVALID": EventSchema(
        event_name="EVENT_INVALID",
        event_class=RawPacketEvent,
        variants={
            28: VariantSchema(
                field_count=28,
                fields=[
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("dst_guid", str),
                    FieldDefinition("dst_name", str),
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    *RAW_TAIL_FIELDS[:22],
                ],
            ),
        },
    ),

    "LOGGING_STARTED": EventSchema(
        event_name="LOGGING_STARTED",
        event_class=RawPacketEvent,
        variants={
            3: VariantSchema(
                field_count=3,
                fields=[
                    FieldDefinition("ability_id", int),
                    FieldDefinition("ability_name", str),
                    FieldDefinition("raw_tail_0", int),
                ],
            ),
        },
    ),

    "MARKER_PLACED": EventSchema(
        event_name="MARKER_PLACED",
        event_class=RawPacketEvent,
        variants={
            3: VariantSchema(
                field_count=3,
                fields=[
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("raw_tail_0", int),
                ],
            ),
        },
    ),

    "MARKER_REMOVED": EventSchema(
        event_name="MARKER_REMOVED",
        event_class=RawPacketEvent,
        variants={
            3: VariantSchema(
                field_count=3,
                fields=[
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("raw_tail_0", int),
                ],
            ),
        },
    ),

    "UNIT_DESTROYED": EventSchema(
        event_name="UNIT_DESTROYED",
        event_class=RawPacketEvent,
        variants={
            3: VariantSchema(
                field_count=3,
                fields=[
                    FieldDefinition("src_guid", str),
                    FieldDefinition("src_name", str),
                    FieldDefinition("raw_tail_0", float),
                ],
            ),
        },
    ),

    "WORLD_MARKER_PLACED": EventSchema(
        event_name="WORLD_MARKER_PLACED",
        event_class=RawPacketEvent,
        variants={
            3: VariantSchema(
                field_count=3,
                fields=[
                    FieldDefinition("coord_x", float),
                    FieldDefinition("coord_y", float),
                    FieldDefinition("raw_tail_0", int),
                ],
            ),
        },
    ),

    "WORLD_MARKER_REMOVED": EventSchema(
        event_name="WORLD_MARKER_REMOVED",
        event_class=RawPacketEvent,
        variants={
            3: VariantSchema(
                field_count=3,
                fields=[
                    FieldDefinition("coord_x", float),
                    FieldDefinition("coord_y", float),
                    FieldDefinition("raw_tail_0", int),
                ],
            ),
        },
    ),
}


# ============================================================
# Canonical schema loader (docs/schema/combat_field_map.json)
# ============================================================

CANONICAL_MAP: Dict[str, Any] = {}


def _load_canonical_map() -> Dict[str, Any]:

    repo_root = Path(__file__).resolve().parents[2]

    candidate = repo_root / "docs" / "schema" / "combat_field_map.json"

    if not candidate.exists():
        return {}

    try:
        data = json.loads(candidate.read_text(encoding="utf-8"))
        return data or {}
    except Exception:
        return {}


CANONICAL_MAP = _load_canonical_map()


# ============================================================
# Helpers to prefer canonical mapping when available
# ============================================================


def get_canonical_variant(event_name: str, field_count: int) -> Optional[Dict[str, Any]]:

    info = CANONICAL_MAP.get(event_name)

    if not info:
        return None

    variants = info.get("variants", {})

    variant = variants.get(str(field_count))

    return variant



# ============================================================
# Fallback Helpers
# ============================================================


def get_event_schema(event_name: str) -> Optional[EventSchema]:
    return SCHEMAS.get(event_name)



def get_variant_schema(
    event_name: str,
    field_count: int,
) -> Optional[VariantSchema]:

    # Prefer canonical mapping when available
    canonical = get_canonical_variant(event_name, field_count)

    if canonical:

        field_count = int(canonical.get("field_count", field_count))

        # build reverse index map
        idx_to_name: Dict[int, str] = {}

        for name, idx in canonical.get("map", {}).items():
            try:
                idx_to_name[int(idx)] = name
            except Exception:
                continue

        fields: List[FieldDefinition] = []

        for i in range(field_count):
            fname = idx_to_name.get(i, f"field_{i}")
            kind = canonical.get("kinds", {}).get(str(i), "string")
            # map basic kinds to Python types conservatively
            if kind in ("int", "integer"):
                ftype = int
            elif kind in ("float", "double"):
                ftype = float
            elif kind in ("guid", "string", "quoted_string", "listlike"):
                ftype = str
            else:
                ftype = str

            fields.append(FieldDefinition(name=fname, field_type=ftype, optional=True))

        return VariantSchema(field_count=field_count, fields=fields)

    # fallback to in-code registry
    event_schema = get_event_schema(event_name)

    if not event_schema:
        return None

    return event_schema.variants.get(field_count)



def get_event_class(event_name: str):
    schema = get_event_schema(event_name)

    if not schema:
        return UnknownEvent

    return schema.event_class
