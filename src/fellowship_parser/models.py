from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Set

from .events import PositionSnapshot


# ============================================================
# Ability Models
# ============================================================


@dataclass(slots=True)
class AbilityStats:
    ability_id: Optional[int]
    ability_name: str

    total_damage: float = 0.0
    total_healing: float = 0.0

    casts: int = 0
    casts_started: int = 0
    casts_completed: int = 0
    casts_failed: int = 0

    channels_started: int = 0
    channels_completed: int = 0
    channels_failed: int = 0

    hits: int = 0
    crits: int = 0

    misses: int = 0
    dodges: int = 0
    parries: int = 0
    blocks: int = 0

    grievous_crits: int = 0

    interrupts: int = 0

    absorbed: float = 0.0
    overhealing: float = 0.0

    damage_taken: float = 0.0
    healing_received: float = 0.0

    trigger_ability_ids: Set[int] = field(default_factory=set)
    lineage_ids_seen: Set[int] = field(default_factory=set)
    root_lineage_ids_seen: Set[int] = field(default_factory=set)

    auxiliary_modifier_ids_seen: Set[int] = field(default_factory=set)
    auxiliary_payloads_seen: Set[int] = field(default_factory=set)

    results_seen: Set[str] = field(default_factory=set)


# ============================================================
# Buff Models
# ============================================================


@dataclass(slots=True)
class BuffState:
    ability_id: Optional[int]
    ability_name: str

    source_guid: Optional[str]
    target_guid: Optional[str]

    applied_at: Optional[datetime] = None
    refreshed_at: Optional[datetime] = None
    removed_at: Optional[datetime] = None

    stack_count: int = 1

    aura_type: Optional[str] = None

    source_ability_id: Optional[int] = None
    source_ability_name: Optional[str] = None

    active: bool = True


# ============================================================
# Modifier Models
# ============================================================


@dataclass(slots=True)
class ModifierState:
    modifier_type: int

    value: float = 0.0

    last_updated: Optional[datetime] = None

    last_source_event: Optional[str] = None


@dataclass(slots=True)
class ModifierTransition:
    modifier_type: int

    previous_value: float
    current_value: float

    timestamp: Optional[datetime] = None

    source_event: Optional[str] = None


# ============================================================
# Timeline Models
# ============================================================


@dataclass(slots=True)
class TimelineEntry:
    timestamp: Optional[datetime]
    event_name: str
    event_id: Optional[int]
    sequence: Optional[int]


@dataclass(slots=True)
class CombatTimeline:
    entries: List[TimelineEntry] = field(default_factory=list)

    def add_entry(self, entry: TimelineEntry):
        self.entries.append(entry)


# ============================================================
# Entity Models
# ============================================================


@dataclass(slots=True)
class EntityState:
    guid: str
    name: str

    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None

    current_health: Optional[float] = None
    max_health: Optional[float] = None

    position: Optional[PositionSnapshot] = None

    modifiers: Dict[int, ModifierState] = field(default_factory=dict)

    active_buffs: Dict[str, BuffState] = field(default_factory=dict)

    timeline: CombatTimeline = field(default_factory=CombatTimeline)
    modifier_history: List[ModifierTransition] = field(default_factory=list)

    deaths: int = 0


# ============================================================
# Player Models
# ============================================================


@dataclass(slots=True)
class PlayerState(EntityState):

    class_id: Optional[int] = None
    specialization_id: Optional[int] = None

    item_level: Optional[float] = None

    # Store latest decoded COMBATANT_INFO payload
    combatant_info: Optional[Dict[str, Any]] = None

    total_damage_done: float = 0.0
    total_healing_done: float = 0.0

    total_damage_taken: float = 0.0
    total_healing_received: float = 0.0

    casts: int = 0
    casts_started: int = 0
    casts_completed: int = 0
    casts_failed: int = 0

    channels_started: int = 0
    channels_completed: int = 0
    channels_failed: int = 0

    crits: int = 0

    interrupts: int = 0

    abilities: Dict[str, AbilityStats] = field(default_factory=dict)

    targets: Dict[str, float] = field(default_factory=dict)

    combat_time_seconds: float = 0.0
    total_buff_uptime_seconds: float = 0.0

    entered_combat_at: Optional[datetime] = None

    exited_combat_at: Optional[datetime] = None

    last_death_timestamp: Optional[datetime] = None


# ============================================================
# NPC Models
# ============================================================


@dataclass(slots=True)
class NPCState(EntityState):

    npc_id: Optional[int] = None

    hostile: bool = True

    total_damage_done: float = 0.0
    total_damage_taken: float = 0.0

    crits: int = 0

    combat_time_seconds: float = 0.0

    entered_combat_at: Optional[datetime] = None
    exited_combat_at: Optional[datetime] = None

    last_death_timestamp: Optional[datetime] = None


# ============================================================
# Encounter Models
# ============================================================


@dataclass(slots=True)
class EncounterState:
    encounter_id: Optional[int]
    encounter_name: str

    difficulty: Optional[str] = None

    zone_id: Optional[int] = None

    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None

    success: Optional[bool] = None

    active: bool = False

    last_combat_event_at: Optional[datetime] = None

    players: Dict[str, PlayerState] = field(default_factory=dict)
    npcs: Dict[str, NPCState] = field(default_factory=dict)

    total_damage: float = 0.0
    total_healing: float = 0.0

    deaths: int = 0

    timeline: CombatTimeline = field(default_factory=CombatTimeline)

    def duration_seconds(self) -> float:

        if not self.started_at or not self.ended_at:
            return 0.0

        return (
            self.ended_at - self.started_at
        ).total_seconds()


# ============================================================
# Dungeon Models
# ============================================================


@dataclass(slots=True)
class DungeonState:
    dungeon_name: str

    zone_id: Optional[int] = None
    difficulty: Optional[int] = None

    dungeon_modifiers: Optional[str] = None

    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None

    completed: Optional[bool] = None

    score: Optional[int] = None

    encounters: List[EncounterState] = field(default_factory=list)

    players: Dict[str, PlayerState] = field(default_factory=dict)
    party_snapshot_guids: List[str] = field(default_factory=list)

    total_damage: float = 0.0
    total_healing: float = 0.0

    total_deaths: int = 0

    timeline: CombatTimeline = field(default_factory=CombatTimeline)

    def duration_seconds(self) -> float:

        if not self.started_at or not self.ended_at:
            return 0.0

        return (
            self.ended_at - self.started_at
        ).total_seconds()


# ============================================================
# Combat Session Models
# ============================================================


@dataclass(slots=True)
class CombatSession:

    log_path: Optional[str] = None

    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None

    current_zone_name: Optional[str] = None
    current_zone_id: Optional[int] = None
    current_map_id: Optional[int] = None

    dungeons: List[DungeonState] = field(default_factory=list)

    orphan_encounters: List[EncounterState] = field(default_factory=list)

    players: Dict[str, PlayerState] = field(default_factory=dict)
    npcs: Dict[str, NPCState] = field(default_factory=dict)

    total_events: int = 0

    unknown_events: int = 0

    unknown_variants: int = 0

    event_type_counts: Dict[str, int] = field(default_factory=dict)
