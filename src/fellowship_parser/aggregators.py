from __future__ import annotations

from typing import Any, Dict, List

from .models import (
    AbilityStats,
    CombatSession,
    DungeonState,
    EncounterState,
    NPCState,
    PlayerState,
)


# ============================================================
# Helper Functions
# ============================================================


def safe_divide(a: float, b: float) -> float:

    if not b:
        return 0.0

    return a / b


# ------------------------------------------------------------
# Ability Filtering
# ------------------------------------------------------------

def is_combat_ability(name: str) -> bool:

    if not name:
        return False

    lowered = name.lower()

    blocked_terms = {
        "mount",
        "revive",
        "making camp",
        "campfire",
        "teleport",
        "travel",
        "hearth",
    }

    return not any(term in lowered for term in blocked_terms)


# ============================================================
# Ability Aggregation
# ============================================================


class AbilityAggregator:

    @staticmethod
    def summarize_ability(
        stats: AbilityStats,
    ) -> Dict[str, Any]:

        total_hits = max(
            stats.hits + stats.crits,
            1,
        )

        crit_rate = safe_divide(
            stats.crits,
            total_hits,
        ) * 100.0

        return {
            "ability_id": stats.ability_id,
            "ability_name": stats.ability_name,
            "total_damage": round(stats.total_damage, 2),
            "total_healing": round(stats.total_healing, 2),
            "casts": stats.casts,
            "casts_started": getattr(stats, "casts_started", 0),
            "casts_completed": getattr(stats, "casts_completed", 0),
            "casts_failed": getattr(stats, "casts_failed", 0),
            "channels_started": getattr(stats, "channels_started", 0),
            "channels_completed": getattr(stats, "channels_completed", 0),
            "channels_failed": getattr(stats, "channels_failed", 0),
            "hits": stats.hits,
            "crits": stats.crits,
            "crit_rate": round(crit_rate, 2),
            "misses": stats.misses,
            "dodges": stats.dodges,
            "parries": stats.parries,
            "results_seen": sorted(list(getattr(stats, "results_seen", set()))),
            "trigger_ability_ids": sorted(list(getattr(stats, "trigger_ability_ids", set()))),
            "lineage_ids_seen": sorted(list(getattr(stats, "lineage_ids_seen", set()))),
            "root_lineage_ids_seen": sorted(list(getattr(stats, "root_lineage_ids_seen", set()))),
            "auxiliary_modifier_ids_seen": sorted(list(getattr(stats, "auxiliary_modifier_ids_seen", set()))),
            "auxiliary_payloads_seen": sorted(list(getattr(stats, "auxiliary_payloads_seen", set()))),
        }


# ============================================================
# Player Aggregation
# ============================================================


class PlayerAggregator:

    @staticmethod
    def summarize_player(
        player: PlayerState,
        encounter_duration: float = 0.0,
    ) -> Dict[str, Any]:

        active_duration = max(
            encounter_duration,
            0.001,
        )

        if (
            active_duration <= 0.001 and
            player.entered_combat_at and
            player.last_seen
        ):

            active_duration = max(
                (
                    player.last_seen -
                    player.entered_combat_at
                ).total_seconds(),
                0.001,
            )

        dps = safe_divide(
            player.total_damage_done,
            active_duration,
        )

        hps = safe_divide(
            player.total_healing_done,
            active_duration,
        )

        crit_rate = 0.0

        total_hits = sum(
            ability.hits + ability.crits
            for ability in player.abilities.values()
        )

        if total_hits > 0:
            crit_rate = (
                player.crits / total_hits
            ) * 100.0

        abilities = sorted(
            (
                AbilityAggregator.summarize_ability(a)
                for a in player.abilities.values()
                if is_combat_ability(a.ability_name)
            ),
            key=lambda x: (
                x["total_damage"] +
                x["total_healing"]
            ),
            reverse=True,
        )

        modifier_summary = {}

        for modifier_type, modifier in getattr(player, "modifiers", {}).items():
            modifier_summary[str(modifier_type)] = {
                "value": getattr(modifier, "value", 0.0),
                "last_updated": str(getattr(modifier, "last_updated", None)),
                "last_source_event": getattr(modifier, "last_source_event", None),
            }

        return {
            "guid": player.guid,
            "name": player.name,
            "class_id": player.class_id,
            "specialization_id": player.specialization_id,
            "item_level": player.item_level,
            "combatant_info": getattr(player, "combatant_info", None),
            "entered_combat_at": str(player.entered_combat_at),
            "last_seen": str(player.last_seen),
            "active_time_seconds": round(active_duration, 2),
            "damage_done": round(player.total_damage_done, 2),
            "healing_done": round(player.total_healing_done, 2),
            "damage_taken": round(player.total_damage_taken, 2),
            "healing_received": round(player.total_healing_received, 2),
            "dps": round(dps, 2),
            "hps": round(hps, 2),
            "casts": player.casts,
            "casts_started": getattr(player, "casts_started", 0),
            "casts_completed": getattr(player, "casts_completed", 0),
            "casts_failed": getattr(player, "casts_failed", 0),
            "channels_started": getattr(player, "channels_started", 0),
            "channels_completed": getattr(player, "channels_completed", 0),
            "channels_failed": getattr(player, "channels_failed", 0),
            "crits": player.crits,
            "crit_rate": round(crit_rate, 2),
            "interrupts": player.interrupts,
            "deaths": player.deaths,
            "modifier_summary": modifier_summary,
            "modifier_history_entries": len(getattr(player, "modifier_history", [])),
            "abilities": abilities,
        }


# ============================================================
# NPC Aggregation
# ============================================================


class NPCAggregator:

    @staticmethod
    def summarize_npc(
        npc: NPCState,
    ) -> Dict[str, Any]:

        return {
            "guid": npc.guid,
            "name": npc.name,
            "npc_id": npc.npc_id,
            "damage_done": round(npc.total_damage_done, 2),
            "damage_taken": round(npc.total_damage_taken, 2),
            "deaths": npc.deaths,
        }


# ============================================================
# Encounter Aggregation
# ============================================================


class EncounterAggregator:

    @staticmethod
    def summarize_encounter(
        encounter: EncounterState,
    ) -> Dict[str, Any]:

        duration = encounter.duration_seconds()

        if duration <= 0 and encounter.last_combat_event_at and encounter.started_at:
            duration = max(
                (
                    encounter.last_combat_event_at -
                    encounter.started_at
                ).total_seconds(),
                0.001,
            )

        players = sorted(
            (
                PlayerAggregator.summarize_player(
                    player,
                    encounter_duration=duration,
                )
                for player in encounter.players.values()
            ),
            key=lambda x: x["damage_done"],
            reverse=True,
        )

        npcs = sorted(
            (
                NPCAggregator.summarize_npc(npc)
                for npc in encounter.npcs.values()
            ),
            key=lambda x: x["damage_taken"],
            reverse=True,
        )

        return {
            "encounter_id": encounter.encounter_id,
            "encounter_name": encounter.encounter_name,
            "difficulty": encounter.difficulty,
            "zone_id": encounter.zone_id,
            "success": encounter.success,
            "started_at": str(encounter.started_at),
            "ended_at": str(encounter.ended_at),
            "last_combat_event_at": str(encounter.last_combat_event_at),
            "duration_seconds": round(duration, 2),
            "total_damage": round(encounter.total_damage, 2),
            "total_healing": round(encounter.total_healing, 2),
            "deaths": encounter.deaths,
            "players": players,
            "npcs": npcs,
        }


# ============================================================
# Dungeon Aggregation
# ============================================================


class DungeonAggregator:

    @staticmethod
    def summarize_dungeon(
        dungeon: DungeonState,
    ) -> Dict[str, Any]:

        encounters = [
            EncounterAggregator.summarize_encounter(e)
            for e in dungeon.encounters
        ]

        duration = dungeon.duration_seconds()

        if (
            duration <= 0 and
            dungeon.started_at and
            dungeon.ended_at
        ):
            duration = max(
                (
                    dungeon.ended_at -
                    dungeon.started_at
                ).total_seconds(),
                0.001,
            )

        player_map = {}

        for encounter in dungeon.encounters:
            for guid, player in encounter.players.items():
                player_map[guid] = player

        players = sorted(
            (
                PlayerAggregator.summarize_player(
                    player,
                    encounter_duration=duration,
                )
                for player in player_map.values()
            ),
            key=lambda x: x["damage_done"],
            reverse=True,
        )

        npc_map = {}

        for encounter in dungeon.encounters:
            for guid, npc in encounter.npcs.items():
                npc_map[guid] = npc

        npcs = sorted(
            (
                NPCAggregator.summarize_npc(npc)
                for npc in npc_map.values()
            ),
            key=lambda x: x["damage_taken"],
            reverse=True,
        )


        return {
            "dungeon_name": dungeon.dungeon_name,
            "zone_id": dungeon.zone_id,
            "difficulty": dungeon.difficulty,
            "dungeon_modifiers": dungeon.dungeon_modifiers,
            "score": dungeon.score,
            "completed": dungeon.completed,
            "started_at": str(dungeon.started_at),
            "ended_at": str(dungeon.ended_at),
            "duration_seconds": round(duration, 2),
            "total_damage": round(dungeon.total_damage, 2),
            "total_healing": round(dungeon.total_healing, 2),
            "total_deaths": dungeon.total_deaths,
            "encounters": encounters,
            "players": players,
            "npcs": npcs,
        }


# ============================================================
# Session Aggregation
# ============================================================


class SessionAggregator:

    @staticmethod
    def summarize_session(
        session: CombatSession,
    ) -> Dict[str, Any]:

        dungeons = [
            DungeonAggregator.summarize_dungeon(d)
            for d in session.dungeons
        ]

        orphan_encounters = [
            EncounterAggregator.summarize_encounter(e)
            for e in session.orphan_encounters
        ]

        players = sorted(
            (
                PlayerAggregator.summarize_player(
                    player,
                    encounter_duration=0.0,
                )
                for player in session.players.values()
            ),
            key=lambda x: x["damage_done"],
            reverse=True,
        )

        return {
            "log_path": session.log_path,
            "started_at": str(session.started_at),
            "ended_at": str(session.ended_at),
            "current_zone_name": session.current_zone_name,
            "current_zone_id": session.current_zone_id,
            "current_map_id": session.current_map_id,
            "total_events": session.total_events,
            "unknown_events": session.unknown_events,
            "unknown_variants": session.unknown_variants,
            "players": players,
            "dungeons": dungeons,
            "orphan_encounters": orphan_encounters,
        }
