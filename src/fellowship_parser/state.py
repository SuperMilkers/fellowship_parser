from __future__ import annotations

from datetime import timedelta
from typing import Dict, Optional

from .events import (
    BaseEvent,
    BuffApplyEvent,
    BuffRefreshEvent,
    BuffRemoveEvent,
    CastFailEvent,
    CastStartEvent,
    CastSuccessEvent,
    ChannelFailEvent,
    ChannelStartEvent,
    ChannelSuccessEvent,
    CombatEvent,
    CombatantInfoEvent,
    DamageEvent,
    DeathEvent,
    DungeonEndEvent,
    DungeonStartEvent,
    EncounterEndEvent,
    EncounterStartEvent,
    HealEvent,
    InterruptEvent,
    MapChangeEvent,
    ResourceChangedEvent,
    ZoneChangeEvent,
)
from .models import (
    AbilityStats,
    BuffState,
    CombatSession,
    DungeonState,
    EncounterState,
    NPCState,
    PlayerState,
    ModifierState,
    TimelineEntry,
)
from .utils import parse_guid


class CombatStateEngine:

    def __init__(self):

        self.session = CombatSession()

        self.current_dungeon: Optional[DungeonState] = None
        self.current_encounter: Optional[EncounterState] = None

        self.current_zone_name: Optional[str] = None
        self.current_zone_id: Optional[int] = None
        self.current_map_id: Optional[int] = None

        self.encounter_timeout_seconds = 10.0

    # ========================================================
    # Public API
    # ========================================================

    def process_event(self, event: BaseEvent):

        self.session.total_events += 1

        if event.timestamp:

            if not self.session.started_at:
                self.session.started_at = event.timestamp

            self.session.ended_at = event.timestamp

        self._tick_encounter_timeout(event)

        self._process_event_by_type(event)

    # ========================================================
    # Event Routing
    # ========================================================

    def _process_event_by_type(self, event: BaseEvent):

        if isinstance(event, DungeonStartEvent):
            self._handle_dungeon_start(event)
            return

        if isinstance(event, DungeonEndEvent):
            self._handle_dungeon_end(event)
            return

        if isinstance(event, EncounterStartEvent):
            self._handle_encounter_start(event)
            return

        if isinstance(event, EncounterEndEvent):
            self._handle_encounter_end(event)
            return

        if isinstance(event, ZoneChangeEvent):
            self._handle_zone_change(event)
            return

        if isinstance(event, MapChangeEvent):
            self._handle_map_change(event)
            return

        if isinstance(event, CombatantInfoEvent):
            self._handle_combatant_info(event)
            return

        if isinstance(event, DamageEvent):
            self._handle_damage(event)
            return

        if isinstance(event, HealEvent):
            self._handle_heal(event)
            return

        if isinstance(event, CastStartEvent):
            self._handle_cast_start(event)
            return

        if isinstance(event, CastSuccessEvent):
            self._handle_cast_success(event)
            return

        if isinstance(event, CastFailEvent):
            self._handle_cast_fail(event)
            return

        if isinstance(event, ChannelStartEvent):
            self._handle_channel_start(event)
            return

        if isinstance(event, ChannelSuccessEvent):
            self._handle_channel_success(event)
            return

        if isinstance(event, ChannelFailEvent):
            self._handle_channel_fail(event)
            return

        if isinstance(event, ResourceChangedEvent):
            self._handle_resource_changed(event)
            return

        if isinstance(event, BuffApplyEvent):
            self._handle_buff_apply(event)
            return

        if isinstance(event, BuffRefreshEvent):
            self._handle_buff_refresh(event)
            return

        if isinstance(event, BuffRemoveEvent):
            self._handle_buff_remove(event)
            return

        if isinstance(event, DeathEvent):
            self._handle_death(event)
            return

        if isinstance(event, InterruptEvent):
            self._handle_interrupt(event)
            return

    # ========================================================
    # Dungeon Handling
    # ========================================================

    def _handle_dungeon_start(self, event: DungeonStartEvent):

        if self.current_dungeon:
            self.current_dungeon.ended_at = event.timestamp
            self.current_dungeon.completed = False

        dungeon = DungeonState(
            dungeon_name=event.dungeon_name or "Unknown Dungeon",
            started_at=event.timestamp,
        )

        dungeon.zone_id = event.zone_id
        dungeon.difficulty = event.difficulty
        dungeon.modifiers = event.modifiers

        if self.current_zone_id is not None:
            dungeon.zone_id = dungeon.zone_id or self.current_zone_id

        self.current_dungeon = dungeon

        self.session.dungeons.append(dungeon)

    def _handle_dungeon_end(self, event: DungeonEndEvent):

        if not self.current_dungeon:
            return

        if self.current_dungeon.ended_at:
            return

        if self.current_encounter:
            self.current_encounter.ended_at = event.timestamp
            self.current_encounter.active = False
            self.current_encounter = None

        self.current_dungeon.ended_at = event.timestamp
        self.current_dungeon.completed = bool(event.success)

        self.current_dungeon.score = event.score
        self.current_dungeon.total_deaths = (
            event.deaths or
            self.current_dungeon.total_deaths
        )

        self.current_dungeon = None

    # ========================================================
    # Encounter Handling
    # ========================================================

    def _handle_encounter_start(self, event: EncounterStartEvent):

        encounter = EncounterState(
            encounter_id=event.encounter_id,
            encounter_name=event.encounter_name or "Unknown Encounter",
            difficulty=event.difficulty,
            started_at=event.timestamp,
        )

        encounter.active = True
        encounter.last_combat_event_at = event.timestamp
        encounter.zone_id = self.current_zone_id

        self.current_encounter = encounter

        if self.current_dungeon:
            self.current_dungeon.encounters.append(encounter)
        else:
            self.session.orphan_encounters.append(encounter)

    def _handle_encounter_end(self, event: EncounterEndEvent):

        if not self.current_encounter:
            return

        self.current_encounter.ended_at = event.timestamp
        self.current_encounter.success = event.success
        self.current_encounter.active = False

        duration_seconds = self.current_encounter.duration_seconds()

        if duration_seconds > 0:

            for player in self.current_encounter.players.values():
                player.combat_time_seconds += duration_seconds
                player.entered_combat_at = None

            for npc in self.current_encounter.npcs.values():
                npc.entered_combat_at = None

        self.current_encounter = None

    # ========================================================
    # Zone / Map Handling
    # ========================================================

    def _handle_zone_change(self, event: ZoneChangeEvent):

        self.current_zone_name = event.zone_name
        self.current_zone_id = event.zone_id

        self.session.current_zone_name = event.zone_name
        self.session.current_zone_id = event.zone_id

    def _handle_map_change(self, event: MapChangeEvent):

        self.current_map_id = event.map_id
        self.session.current_map_id = event.map_id

    # ========================================================
    # Combatant Info
    # ========================================================

    def _handle_combatant_info(self, event: CombatantInfoEvent):

        if not event.combatant_guid:
            return

        player = self._get_or_create_player(
            guid=event.combatant_guid,
            name=event.combatant_name or "Unknown",
        )
        # attach basic identity + class/spec/ilvl
        player.class_id = event.class_id
        player.specialization_id = event.specialization_id
        player.item_level = event.item_level

        # attach decoded combatant info if available
        if getattr(event, "decoded_fields", None):
            player.combatant_info = event.decoded_fields

            # convenience copies for quick access
            try:
                stats = event.decoded_fields.get("stats")
                talents = event.decoded_fields.get("talents")
                equipment = event.decoded_fields.get("equipment")
            except Exception:
                stats = talents = equipment = None

            # store some useful derived things on player where types allow
            # (PlayerState has explicit slots; use combatant_info for complex data)
            if stats:
                # no fixed structure in PlayerState for stats; keep under combatant_info
                pass

    # ========================================================
    # Damage Handling
    # ========================================================


        source = self._get_or_create_entity(
            event.source_guid,
            event.source_name,
        )

        target = self._get_or_create_entity(
            event.target_guid,
            event.target_name,
        )

        amount = event.amount or 0.0

        self._ensure_encounter(event, source, target)

        if self.current_encounter:

            if isinstance(source, PlayerState):
                self.current_encounter.players[source.guid] = source

            if isinstance(target, PlayerState):
                self.current_encounter.players[target.guid] = target

            if isinstance(source, NPCState):
                self.current_encounter.npcs[source.guid] = source

            if isinstance(target, NPCState):
                self.current_encounter.npcs[target.guid] = target

        if event.timestamp:

            if getattr(source, "entered_combat_at", None) is None:
                source.entered_combat_at = event.timestamp

            source.last_seen = event.timestamp
            target.last_seen = event.timestamp

        result = str(event.result or "")

        # event.is_critical = (
        #     "Critical" in result
        # )

        if isinstance(source, PlayerState):
            source.total_damage_done += amount

        if isinstance(target, PlayerState):
            target.total_damage_taken += amount

        if self.current_encounter:
            self.current_encounter.total_damage += amount
            self.current_encounter.last_combat_event_at = event.timestamp

        if self.current_dungeon:
            self.current_dungeon.total_damage += amount

        self._update_ability_stats(
            entity=source,
            event=event,
            damage=amount,
            is_critical=(
                "CriticalStrike" in result or
                "GrievousCriticalStrike" in result
            ),
        )

        self._update_modifiers(source, event.source_modifier_snapshot)
        self._update_modifiers(target, event.target_modifier_snapshot)

        self._update_position(source, event, is_source=True)
        self._update_position(target, event, is_source=False)

        self._append_timeline(source, event)
        self._append_timeline(target, event)

    # ========================================================
    # Heal Handling
    # ========================================================

    def _handle_heal(self, event: HealEvent):

        source = self._get_or_create_entity(
            event.source_guid,
            event.source_name,
        )

        target = self._get_or_create_entity(
            event.target_guid,
            event.target_name,
        )

        amount = (event.amount or event.raw_heal or 0.0)

        self._ensure_encounter(event, source, target)

        if self.current_encounter:

            if isinstance(source, PlayerState):
                self.current_encounter.players[source.guid] = source

            if isinstance(target, PlayerState):
                self.current_encounter.players[target.guid] = target

        if event.timestamp:

            if getattr(source, "entered_combat_at", None) is None:
                source.entered_combat_at = event.timestamp

            source.last_seen = event.timestamp
            target.last_seen = event.timestamp

        result = str(event.result or "")

        # event.is_critical = (
        #     "Critical" in result
        # )

        if isinstance(source, PlayerState):
            source.total_healing_done += amount

        if isinstance(target, PlayerState):
            target.total_healing_received += amount

        if self.current_encounter:
            self.current_encounter.total_healing += amount
            self.current_encounter.last_combat_event_at = event.timestamp

        if self.current_dungeon:
            self.current_dungeon.total_healing += amount

        self._update_ability_stats(
            entity=source,
            event=event,
            healing=amount,
            is_critical=(
                "CriticalStrike" in result or
                "GrievousCriticalStrike" in result
            ),
        )

        self._append_timeline(source, event)
        self._append_timeline(target, event)

    # ========================================================
    # Cast / Channel Handling
    # ========================================================


        source = self._get_or_create_entity(
            event.source_guid,
            event.source_name,
        )

        if event.timestamp:
            if getattr(source, "entered_combat_at", None) is None:
                source.entered_combat_at = event.timestamp
            source.last_seen = event.timestamp

        if isinstance(source, PlayerState):
            source.casts_started = getattr(source, "casts_started", 0) + 1

        self._update_ability_stats(
            entity=source,
            event=event,
            casts_started=1,
        )

        self._update_modifiers(source, event.source_modifier_snapshot)
        self._update_position(source, event, is_source=True)
        self._append_timeline(source, event)


        source = self._get_or_create_entity(
            event.source_guid,
            event.source_name,
        )

        if event.timestamp:
            source.last_seen = event.timestamp

        if isinstance(source, PlayerState):
            source.casts_completed = getattr(source, "casts_completed", 0) + 1
            source.casts += 1

        self._update_ability_stats(
            entity=source,
            event=event,
            casts_completed=1,
        )

        self._update_modifiers(source, event.source_modifier_snapshot)
        self._update_position(source, event, is_source=True)
        self._append_timeline(source, event)


        source = self._get_or_create_entity(
            event.source_guid,
            event.source_name,
        )

        if event.timestamp:
            source.last_seen = event.timestamp

        if isinstance(source, PlayerState):
            source.casts_failed = getattr(source, "casts_failed", 0) + 1

        self._update_ability_stats(
            entity=source,
            event=event,
            casts_failed=1,
        )

        self._update_modifiers(source, event.source_modifier_snapshot)
        self._update_position(source, event, is_source=True)
        self._append_timeline(source, event)


        source = self._get_or_create_entity(
            event.source_guid,
            event.source_name,
        )

        if event.timestamp:
            if getattr(source, "entered_combat_at", None) is None:
                source.entered_combat_at = event.timestamp
            source.last_seen = event.timestamp

        if isinstance(source, PlayerState):
            source.channels_started = getattr(source, "channels_started", 0) + 1

        self._update_ability_stats(
            entity=source,
            event=event,
            channels_started=1,
        )

        self._update_modifiers(source, event.source_modifier_snapshot)
        self._update_position(source, event, is_source=True)
        self._append_timeline(source, event)


        source = self._get_or_create_entity(
            event.source_guid,
            event.source_name,
        )

        if event.timestamp:
            source.last_seen = event.timestamp

        if isinstance(source, PlayerState):
            source.channels_completed = getattr(source, "channels_completed", 0) + 1
            source.casts += 1

        self._update_ability_stats(
            entity=source,
            event=event,
            channels_completed=1,
        )

        self._update_modifiers(source, event.source_modifier_snapshot)
        self._update_position(source, event, is_source=True)
        self._append_timeline(source, event)


        source = self._get_or_create_entity(
            event.source_guid,
            event.source_name,
        )

        if event.timestamp:
            source.last_seen = event.timestamp

        if isinstance(source, PlayerState):
            source.channels_failed = getattr(source, "channels_failed", 0) + 1

        self._update_ability_stats(
            entity=source,
            event=event,
            channels_failed=1,
        )

        self._update_modifiers(source, event.source_modifier_snapshot)
        self._update_position(source, event, is_source=True)
        self._append_timeline(source, event)

    # ========================================================
    # Resource Handling
    # ========================================================

    def _handle_resource_changed(self, event: ResourceChangedEvent):

        if not event.target_guid:
            return

        entity = self._get_or_create_entity(
            event.target_guid,
            event.target_name,
        )

        existing = entity.resources.get(event.resource_type)

        if not existing:

            existing = ModifierState(
                modifier_type=event.resource_type,
            )

            entity.resources[event.resource_type] = existing

        existing.current = event.current
        existing.maximum = event.maximum

    # ========================================================
    # Buff Handling
    # ========================================================

    def _handle_buff_apply(self, event: BuffApplyEvent):

        if not event.target_guid:
            return

        target = self._get_or_create_entity(
            event.target_guid,
            event.target_name,
        )

        key = self._buff_key(event)

        target.active_buffs[key] = BuffState(
            ability_id=event.ability_id,
            ability_name=event.ability_name or "Unknown",
            source_guid=event.source_guid,
            target_guid=event.target_guid,
            applied_at=event.timestamp,
        )

        buff = target.active_buffs[key]

        buff.stack_count = event.stack_count
        buff.aura_type = event.aura_type

    def _handle_buff_refresh(self, event: BuffRefreshEvent):

        if not event.target_guid:
            return

        target = self._get_or_create_entity(
            event.target_guid,
            event.target_name,
        )

        key = self._buff_key(event)

        buff = target.active_buffs.get(key)

        if not buff:
            return

        buff.refreshed_at = event.timestamp

    def _handle_buff_remove(self, event: BuffRemoveEvent):

        if not event.target_guid:
            return

        target = self._get_or_create_entity(
            event.target_guid,
            event.target_name,
        )

        key = self._buff_key(event)

        buff = target.active_buffs.get(key)

        if not buff:
            return

        buff.removed_at = event.timestamp
        buff.active = False

    # ========================================================
    # Death Handling
    # ========================================================

    def _handle_death(self, event: DeathEvent):

        if not event.target_guid:
            return

        target = self._get_or_create_entity(
            event.target_guid,
            event.target_name,
        )
        
        if (
            getattr(target, "last_death_timestamp", None) == event.timestamp
        ):
            return

        target.last_death_timestamp = event.timestamp        

        target.deaths += 1

        if self.current_encounter:
            self.current_encounter.deaths += 1
            self.current_encounter.last_combat_event_at = event.timestamp

        if self.current_dungeon:
            self.current_dungeon.total_deaths += 1

    # ========================================================
    # Interrupt Handling
    # ========================================================

    def _handle_interrupt(self, event: InterruptEvent):

        if not event.source_guid:
            return

        source = self._get_or_create_entity(
            event.source_guid,
            event.source_name,
        )

        if isinstance(source, PlayerState):
            source.interrupts += 1

        if self.current_encounter:
            self.current_encounter.last_combat_event_at = event.timestamp

    # ========================================================
    # Entity Helpers
    # ========================================================

    def _get_or_create_entity(
        self,
        guid: Optional[str],
        name: Optional[str],
    ):

        if not guid:
            raise ValueError("Missing GUID")

        parsed = parse_guid(guid)

        entity_type = parsed["entity_type"]

        if entity_type == "Player":
            return self._get_or_create_player(guid, name)

        return self._get_or_create_npc(guid, name)

    def _get_or_create_player(
        self,
        guid: str,
        name: Optional[str],
    ) -> PlayerState:

        existing = self.session.players.get(guid)

        if existing:
            return existing

        player = PlayerState(
            guid=guid,
            name=name or "Unknown Player",
        )

        self.session.players[guid] = player

        if self.current_encounter:
            self.current_encounter.players[guid] = player

        if self.current_dungeon:
            self.current_dungeon.players[guid] = player

            if guid not in self.current_dungeon.party_snapshot_guids:
                self.current_dungeon.party_snapshot_guids.append(guid)

        return player

    # ========================================================
    # Encounter Reconstruction
    # ========================================================

    def _ensure_encounter(
        self,
        event,
        source,
        target,
    ):

        if self.current_encounter:
            return

        if not self.current_dungeon:
            return


        hostile_combat = (
            isinstance(source, NPCState) or
            isinstance(target, NPCState)
        )

        if not hostile_combat:
            return

        encounter_name = "Combat Encounter"

        npc = None

        if isinstance(source, NPCState):
            npc = source

        elif isinstance(target, NPCState):
            npc = target

        if npc and npc.name:
            encounter_name = npc.name

        encounter = EncounterState(
            encounter_id=0,
            encounter_name=encounter_name,
            difficulty=None,
            started_at=event.timestamp,
        )

        encounter.active = True
        encounter.last_combat_event_at = event.timestamp
        encounter.zone_id = self.current_zone_id

        self.current_encounter = encounter

        if self.current_dungeon:
            self.current_dungeon.encounters.append(encounter)
        else:
            self.session.orphan_encounters.append(encounter)

    def _tick_encounter_timeout(self, event: BaseEvent):

        if not self.current_encounter:
            return

        if not self.current_encounter.last_combat_event_at:
            return

        if not event.timestamp:
            return

        delta = (
            event.timestamp -
            self.current_encounter.last_combat_event_at
        )

        if delta < timedelta(seconds=self.encounter_timeout_seconds):
            return

        self.current_encounter.ended_at = (
            self.current_encounter.last_combat_event_at
        )

        self.current_encounter.active = False

        duration_seconds = self.current_encounter.duration_seconds()

        if duration_seconds > 0:

            for player in self.current_encounter.players.values():
                player.combat_time_seconds += duration_seconds
                player.entered_combat_at = None

            for npc in self.current_encounter.npcs.values():
                npc.entered_combat_at = None

        self.current_encounter = None

    def _get_or_create_npc(self, guid: str, name: Optional[str],) -> NPCState:

        existing = self.session.npcs.get(guid)

        if existing:

            if self.current_encounter:
                self.current_encounter.npcs[guid] = existing

            return existing

        npc = NPCState(guid=guid, name=name or "Unknown NPC",)

        parsed = parse_guid(guid)

        npc.npc_id = parsed.get("id_b")

        self.session.npcs[guid] = npc

        if self.current_encounter:
            self.current_encounter.npcs[guid] = npc

        return npc

    # ========================================================
    # Ability Helpers
    # ========================================================

    def _update_ability_stats(
        self,
        entity,
        event,
        damage: float = 0.0,
        healing: float = 0.0,
        is_critical: bool = False,
        casts_started: int = 0,
        casts_completed: int = 0,
        casts_failed: int = 0,
        channels_started: int = 0,
        channels_completed: int = 0,
        channels_failed: int = 0,
    ):

        if not isinstance(entity, PlayerState):
            return

        ability_name = event.ability_name or "Unknown"

        trigger_ability_id = getattr(
            event,
            "trigger_ability_id",
            None,
        )

        stats = entity.abilities.get(ability_name)

        if not stats:

            stats = AbilityStats(
                ability_id=event.ability_id,
                ability_name=ability_name,
            )

            entity.abilities[ability_name] = stats

        stats.total_damage += damage
        stats.total_healing += healing

        if trigger_ability_id:
            stats.trigger_ability_ids.add(trigger_ability_id)

        stats.casts_started = getattr(stats, "casts_started", 0) + casts_started
        stats.casts_completed = getattr(stats, "casts_completed", 0) + casts_completed
        stats.casts_failed = getattr(stats, "casts_failed", 0) + casts_failed
        stats.channels_started = getattr(stats, "channels_started", 0) + channels_started
        stats.channels_completed = getattr(stats, "channels_completed", 0) + channels_completed
        stats.channels_failed = getattr(stats, "channels_failed", 0) + channels_failed

        successful_uses = (
            casts_completed +
            channels_completed
        )

        instant_use = (
            damage > 0 or
            healing > 0
        ) and successful_uses <= 0

        if instant_use:
            successful_uses = 1

        stats.casts = (
            getattr(stats, "casts", 0) +
            successful_uses
        )

        if damage > 0:
            stats.hits += 1

        result = str(getattr(event, "result", "") or "")

        is_grievous_critical = (
            "GrievousCriticalStrike" in result or
            "GrievousCritical" in result
        )        

        if is_grievous_critical:
            stats.grievous_crits += 1

        if isinstance(event, InterruptEvent):
            stats.interrupts += 1

        if (
            "CriticalStrike" in result or
            is_grievous_critical
        ):
            is_critical = True

        if is_critical:
            stats.crits += 1
            entity.crits += 1

    # ========================================================
    # Modifier Helpers
    # ========================================================

    def _update_modifiers(
        self,
        entity,
        resources,
    ):

        if not resources:
            return
        from .decoders.modifier_snapshot import parse_modifier_entry

        for modifier in resources:

            parsed = parse_modifier_entry(modifier)

            modifier_type = parsed.get("type")
            modifier_value = parsed.get("value")

            if modifier_type is None:
                continue

            existing = entity.modifiers.get(modifier_type)

            if not existing:

                existing = ModifierState(
                    modifier_type=modifier_type,
                )

                entity.modifiers[modifier_type] = existing

            existing.value = float(modifier_value or 0.0)

            if hasattr(entity, "modifier_history"):
                entity.modifier_history.append(existing)

    # ========================================================
    # Position Helpers
    # ========================================================

    def _update_position(
        self,
        entity,
        event,
        is_source: bool = True,
    ):

        if is_source:

            x = getattr(event, "source_x", None)
            y = getattr(event, "source_y", None)
            heading = getattr(event, "source_facing", None)

        else:

            x = getattr(event, "target_x", None)
            y = getattr(event, "target_y", None)
            heading = getattr(event, "target_facing", None)

        if x is None or y is None:
            return

        from .events import PositionSnapshot

        entity.position = PositionSnapshot(
            x=x,
            y=y,
            z=0.0,
            facing=heading or 0.0,
        )

    # ========================================================
    # Timeline Helpers
    # ========================================================

    def _append_timeline(self, entity, event):

        entry = TimelineEntry(
            timestamp=event.timestamp,
            event_name=event.event_name,
            event_id=event.event_id,
            sequence=event.sequence,
        )

        entity.timeline.add_entry(entry)

        if self.current_encounter:
            self.current_encounter.timeline.add_entry(entry)

        if self.current_dungeon:
            self.current_dungeon.timeline.add_entry(entry)

    # ========================================================
    # Misc Helpers
    # ========================================================

    def _buff_key(self, event) -> str:

        return (
            f"{event.source_guid}:" 
            f"{event.target_guid}:" 
            f"{event.ability_id}"
        )
