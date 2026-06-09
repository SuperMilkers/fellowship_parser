from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class CombatResult(str, Enum):
    HIT = "Hit"
    CRITICAL_STRIKE = "CriticalStrike"
    GRIEVOUS_CRITICAL_STRIKE = "GrievousCriticalStrike"
    BLOCK = "Block"
    MISS = "Miss"
    DODGE = "Dodge"
    PARRY = "Parry"
    IMMUNE = "Immune"
    UNKNOWN = "Unknown"


class DamageType(str, Enum):
    PHYSICAL = "Physical"
    MAGICAL = "Magical"
    TRUE = "True"
    NONE = "None"
    UNKNOWN = "Unknown"


@dataclass(slots=True, frozen=True)
class ModifierSnapshot:
    modifier_type: int
    value: float


@dataclass(slots=True, frozen=True)
class PositionSnapshot:
    x: float
    y: float
    z: Optional[float] = None
    facing: Optional[float] = None


@dataclass(slots=True, frozen=True)
class BaseEvent:
    timestamp_raw: str
    event_name: str
    raw_fields: List[str]

    timestamp: Optional[datetime] = None
    variant: Optional[int] = None
    event_id: Optional[int] = None
    sequence: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(slots=True, frozen=True)
class UnknownEvent(BaseEvent):
    pass


@dataclass(slots=True, frozen=True)
class CombatEvent(BaseEvent):
    source_guid: Optional[str] = None
    source_name: Optional[str] = None

    target_guid: Optional[str] = None
    target_name: Optional[str] = None

    position: Optional[PositionSnapshot] = None

    target_current_hp: Optional[float] = None
    target_max_hp: Optional[float] = None
    target_absorb_or_shield: Optional[float] = None

    source_x: Optional[float] = None
    source_y: Optional[float] = None
    source_facing: Optional[float] = None

    target_x: Optional[float] = None
    target_y: Optional[float] = None
    target_facing: Optional[float] = None

    source_modifier_snapshot: Any = None
    target_modifier_snapshot: Any = None


@dataclass(slots=True, frozen=True)
class AbilityEvent(CombatEvent):
    ability_id: Optional[int] = None
    ability_name: Optional[str] = None
    duration_seconds: Optional[float] = None
    stack_count: Optional[int] = None
    aura_type: Optional[str] = None
    source_ability_id: Optional[int] = None
    source_ability_name: Optional[str] = None
    unknown_flag: Optional[int] = None


@dataclass(slots=True, frozen=True)
class DamageEvent(AbilityEvent):
    effect_id: Optional[int] = None
    effect_name: Optional[str] = None

    auxiliary_modifier_id: Optional[int] = None
    auxiliary_damage_payload: Optional[int] = None
    optional_sentinel_payload: Optional[int] = None
    rare_auxiliary_payload: Optional[int] = None

    primary_amount: Optional[float] = None

    school: DamageType = DamageType.UNKNOWN
    result: CombatResult = CombatResult.UNKNOWN

    local_lineage_id: Optional[int] = None
    root_lineage_id: Optional[int] = None

    unknown_int: Optional[int] = None

    is_periodic: bool = False

    @property
    def is_critical(self) -> bool:
        return self.result in {
            CombatResult.CRITICAL_STRIKE,
            CombatResult.GRIEVOUS_CRITICAL_STRIKE,
        }


@dataclass(slots=True, frozen=True)
class HealEvent(AbilityEvent):
    effect_id: Optional[int] = None
    effect_name: Optional[str] = None

    auxiliary_modifier_id: Optional[int] = None
    auxiliary_damage_payload: Optional[int] = None
    optional_sentinel_payload: Optional[int] = None
    rare_auxiliary_payload: Optional[int] = None

    primary_amount: Optional[float] = None

    school: DamageType = DamageType.UNKNOWN
    result: CombatResult = CombatResult.UNKNOWN

    local_lineage_id: Optional[int] = None
    root_lineage_id: Optional[int] = None

    unknown_int: Optional[int] = None

    @property
    def is_critical(self) -> bool:
        return self.result in {
            CombatResult.CRITICAL_STRIKE,
            CombatResult.GRIEVOUS_CRITICAL_STRIKE,
        }


@dataclass(slots=True, frozen=True)
class CastStartEvent(AbilityEvent):
    unknown_flag: Optional[int] = None
    cast_time_seconds: Optional[float] = None


@dataclass(slots=True, frozen=True)
class CastSuccessEvent(AbilityEvent):
    unknown_flag: Optional[int] = None


@dataclass(slots=True, frozen=True)
class GenericEvent(AbilityEvent):
    unknown_flag: Optional[int] = None


@dataclass(slots=True, frozen=True)
class CastFailEvent(AbilityEvent):
    target_guid: Optional[str] = None
    target_name: Optional[str] = None
    source_x: Optional[float] = None
    source_y: Optional[float] = None
    source_facing: Optional[float] = None
    source_modifier_snapshot: Any = None
    fail_reason: Optional[str] = None


@dataclass(slots=True, frozen=True)
class ChannelStartEvent(AbilityEvent):
    unknown_flag: Optional[int] = None
    channel_duration_seconds: Optional[float] = None


@dataclass(slots=True, frozen=True)
class ChannelSuccessEvent(AbilityEvent):
    unknown_flag: Optional[int] = None


@dataclass(slots=True, frozen=True)
class ChannelFailEvent(AbilityEvent):
    unknown_flag: Optional[int] = None
    fail_reason: Optional[str] = None


@dataclass(slots=True, frozen=True)
class BuffEvent(AbilityEvent):
    duration_seconds: Optional[float] = None
    stack_count: Optional[int] = None
    aura_type: Optional[str] = None

    source_ability_id: Optional[int] = None
    source_ability_name: Optional[str] = None


@dataclass(slots=True, frozen=True)
class BuffApplyEvent(BuffEvent):
    pass


@dataclass(slots=True, frozen=True)
class BuffRefreshEvent(BuffEvent):
    refresher_guid: Optional[str] = None
    refresher_name: Optional[str] = None


@dataclass(slots=True, frozen=True)
class BuffRemoveEvent(BuffEvent):
    pass


@dataclass(slots=True, frozen=True)
class InterruptEvent(AbilityEvent):
    interrupted_ability_id: Optional[int] = None
    interrupted_ability_name: Optional[str] = None


@dataclass(slots=True, frozen=True)
class DeathEvent(CombatEvent):
    killing_blow: bool = False
    ability_id: Optional[int] = None
    ability_name: Optional[str] = None
    raw_tail_0: Optional[str] = None
    raw_tail_1: Optional[str] = None
    raw_tail_2: Optional[str] = None
    raw_tail_3: Optional[str] = None


@dataclass(slots=True, frozen=True)
class ResurrectEvent(CombatEvent):
    ability_id: Optional[int] = None
    ability_name: Optional[str] = None
    raw_tail_0: Optional[str] = None


@dataclass(slots=True, frozen=True)
class SummonEvent(CombatEvent):
    summoned_guid: Optional[str] = None
    summoned_name: Optional[str] = None


@dataclass(slots=True, frozen=True)
class CombatantInfoEvent(BaseEvent):
    snapshot_id: Optional[str] = None
    src_guid: Optional[str] = None
    src_name: Optional[str] = None
    flag_0_1: Optional[int] = None
    class_or_archetype_id: Optional[int] = None
    avg_item_level: Optional[float] = None

    # Decoded/normalized payload sections. Prefer these over raw tuple indexes.
    decoded_fields: Optional[Dict[str, Any]] = None

    stat_block: Any = None
    talent_ids: Any = None
    gem_power_block: Any = None
    equipment: Any = None
    hero_id: Optional[int] = None
    player_flag_block: Any = None
    reserved_blob: Any = None


@dataclass(slots=True, frozen=True)
class EncounterEvent(BaseEvent):
    encounter_id: Optional[int] = None
    encounter_name: Optional[str] = None
    difficulty: Optional[str] = None
    list_blob: Optional[str] = None


@dataclass(slots=True, frozen=True)
class EncounterStartEvent(EncounterEvent):
    pass


@dataclass(slots=True, frozen=True)
class EncounterEndEvent(EncounterEvent):
    success: Optional[bool] = None
    duration_seconds: Optional[float] = None


@dataclass(slots=True, frozen=True)
class DungeonEvent(BaseEvent):
    dungeon_name: Optional[str] = None
    zone_id: Optional[int] = None
    difficulty: Optional[int] = None
    dungeon_modifiers: Any = None
    unknown_flag: Optional[int] = None


@dataclass(slots=True, frozen=True)
class DungeonStartEvent(DungeonEvent):
    pass


@dataclass(slots=True, frozen=True)
class DungeonEndEvent(DungeonEvent):
    success: Optional[int] = None
    score: Optional[int] = None
    duration_seconds: Optional[float] = None
    timed_completion_flag: Optional[int] = None
    unknown_flag: Optional[int] = None


@dataclass(slots=True, frozen=True)
class ResourceChangedEvent(CombatEvent):
    modifier_type: Optional[int] = None
    coord_x: Optional[float] = None
    coord_y: Optional[float] = None
    coord_z: Optional[float] = None
    coord_w: Optional[float] = None
    delta: Optional[float] = None
    value: Optional[float] = None
    reserved: Optional[str] = None


@dataclass(slots=True, frozen=True)
class SwingDamageEvent(DamageEvent):
    pass


@dataclass(slots=True, frozen=True)
class ZoneChangeEvent(BaseEvent):
    zone_name: Optional[str] = None
    zone_id: Optional[int] = None
    map_id: Optional[int] = None
    raw_tail: Optional[str] = None


@dataclass(slots=True, frozen=True)
class MapChangeEvent(BaseEvent):
    ability_id: Optional[int] = None
    ability_name: Optional[str] = None
    coord_x: Optional[float] = None
    coord_y: Optional[float] = None
    raw_tail_0: Optional[str] = None
    raw_tail_1: Optional[str] = None


@dataclass(slots=True, frozen=True)
class RawPacketEvent(BaseEvent):
    src_guid: Optional[str] = None
    src_name: Optional[str] = None
    dst_guid: Optional[str] = None
    dst_name: Optional[str] = None

    source_guid: Optional[str] = None
    source_name: Optional[str] = None
    target_guid: Optional[str] = None
    target_name: Optional[str] = None

    ability_id: Optional[int] = None
    ability_name: Optional[str] = None
    amount: Optional[float] = None
    school: Optional[str] = None
    result: Optional[str] = None

    dungeon_name: Optional[str] = None
    zone_id: Optional[int] = None
    difficulty: Optional[str] = None
    dungeon_modifiers: Optional[str] = None
    success: Optional[int] = None
    score: Optional[int] = None
    duration_seconds: Optional[float] = None
    deaths: Optional[int] = None
    unknown_flag: Optional[int] = None

    zone_name: Optional[str] = None
    map_id: Optional[int] = None
    map_name: Optional[str] = None
    min_x: Optional[float] = None
    max_x: Optional[float] = None
    min_y: Optional[float] = None
    max_y: Optional[float] = None

    snapshot_id: Optional[str] = None
    flag_0_1: Optional[int] = None
    class_or_archetype_id: Optional[int] = None
    avg_item_level: Optional[float] = None
    stat_block: Optional[str] = None
    talent_ids: Optional[str] = None
    gem_power_block: Optional[str] = None
    equipment: Optional[str] = None
    hero_id: Optional[int] = None
    player_flag_block: Optional[str] = None
    reserved_blob: Optional[str] = None

    coord_x: Optional[float] = None
    coord_y: Optional[float] = None

    list_blob: Optional[str] = None
    raw_tail_0: Optional[str] = None
    raw_tail_1: Optional[str] = None
    raw_tail_2: Optional[str] = None
    raw_tail_3: Optional[str] = None
    raw_tail_4: Optional[str] = None
    raw_tail_5: Optional[str] = None
    raw_tail_6: Optional[str] = None
    raw_tail_7: Optional[str] = None
    raw_tail_8: Optional[str] = None
    raw_tail_9: Optional[str] = None
    raw_tail_10: Optional[str] = None
    raw_tail_11: Optional[str] = None
    raw_tail_12: Optional[str] = None
    raw_tail_13: Optional[str] = None
    raw_tail_14: Optional[str] = None
    raw_tail_15: Optional[str] = None
    raw_tail_16: Optional[str] = None
    raw_tail_17: Optional[str] = None
    raw_tail_18: Optional[str] = None
    raw_tail_19: Optional[str] = None
    raw_tail_20: Optional[str] = None
    raw_tail_21: Optional[str] = None
    raw_tail_22: Optional[str] = None
    raw_tail_23: Optional[str] = None
    raw_tail_24: Optional[str] = None
    raw_tail_25: Optional[str] = None
    raw_tail_26: Optional[str] = None
    raw_tail_27: Optional[str] = None
