from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict

from .aggregators import (
    DungeonAggregator,
    EncounterAggregator,
    PlayerAggregator,
    SessionAggregator,
)
from .models import (
    CombatSession,
    DungeonState,
    EncounterState,
    PlayerState,
)


# ============================================================
# Base Export Helpers
# ============================================================


def ensure_parent_dir(path: Path):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )



def write_json(
    payload: Dict[str, Any],
    path: Path,
):

    ensure_parent_dir(path)

    with open(path, "w", encoding="utf-8") as handle:

        json.dump(
            payload,
            handle,
            indent=2,
            default=str,
        )


# ============================================================
# JSON Exporters
# ============================================================


class JSONExporter:

    @staticmethod
    def export_session(
        session: CombatSession,
        path: str | Path,
    ):

        payload = {
            "session": SessionAggregator.summarize_session(
                session
            ),
            "dungeons": [
                DungeonAggregator.summarize_dungeon(dungeon)
                for dungeon in session.dungeons
            ],
            "orphan_encounters": [
                EncounterAggregator.summarize_encounter(encounter)
                for encounter in session.orphan_encounters
            ],
        }

        write_json(payload, Path(path))

    @staticmethod
    def export_dungeon(
        dungeon: DungeonState,
        path: str | Path,
    ):

        payload = DungeonAggregator.summarize_dungeon(
            dungeon
        )

        write_json(payload, Path(path))

    @staticmethod
    def export_encounter(
        encounter: EncounterState,
        path: str | Path,
    ):

        payload = EncounterAggregator.summarize_encounter(
            encounter
        )

        write_json(payload, Path(path))

    @staticmethod
    def export_player(
        player: PlayerState,
        path: str | Path,
    ):

        payload = PlayerAggregator.summarize_player(
            player
        )

        write_json(payload, Path(path))


# ============================================================
# CSV Exporters
# ============================================================


class CSVExporter:

    @staticmethod
    def export_player_table(
        session: CombatSession,
        path: str | Path,
    ):

        ensure_parent_dir(Path(path))

        players = []

        for dungeon in session.dungeons:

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

            seen = set()

            for encounter in dungeon.encounters:
                for player in encounter.players.values():

                    if player.guid in seen:
                        continue

                    seen.add(player.guid)

                    players.append(
                        PlayerAggregator.summarize_player(
                            player,
                            encounter_duration=duration,
                        )
                    )

        with open(path, "w", newline="", encoding="utf-8") as handle:

            writer = csv.writer(handle)

            writer.writerow([
                "Name",
                "Damage Done",
                "Healing Done",
                "Damage Taken",
                "Healing Received",
                "DPS",
                "HPS",
                "Crit Rate",
                "Casts Started",
                "Casts Completed",
                "Casts Failed",
                "Channels Started",
                "Channels Completed",
                "Channels Failed",
                "Interrupts",
                "Deaths",
                "Active Time Seconds",
            ])

            for player in players:

                writer.writerow([
                    player["name"],
                    player["damage_done"],
                    player["healing_done"],
                    player["damage_taken"],
                    player["healing_received"],
                    player.get("dps", 0),
                    player.get("hps", 0),
                    player["crit_rate"],
                    player.get("casts_started", 0),
                    player.get("casts_completed", 0),
                    player.get("casts_failed", 0),
                    player.get("channels_started", 0),
                    player.get("channels_completed", 0),
                    player.get("channels_failed", 0),
                    player["interrupts"],
                    player["deaths"],
                    player.get("active_time_seconds", 0),
                ])


# ============================================================
# SQLite Exporters
# ============================================================


class SQLiteExporter:

    @staticmethod
    def export_session(
        session: CombatSession,
        path: str | Path,
    ):

        path = Path(path)

        ensure_parent_dir(path)

        connection = sqlite3.connect(path)

        try:

            cursor = connection.cursor()

            SQLiteExporter._create_tables(cursor)
            SQLiteExporter._insert_players(cursor, session)
            SQLiteExporter._insert_dungeons(cursor, session)

            connection.commit()

        finally:
            connection.close()

    # --------------------------------------------------------
    # Table Creation
    # --------------------------------------------------------

    @staticmethod
    def _create_tables(cursor):

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS players (
                guid TEXT PRIMARY KEY,
                name TEXT,
                damage_done REAL,
                healing_done REAL,
                damage_taken REAL,
                healing_received REAL,
                dps REAL,
                hps REAL,
                crits INTEGER,
                crit_rate REAL,
                casts_started INTEGER,
                casts_completed INTEGER,
                casts_failed INTEGER,
                channels_started INTEGER,
                channels_completed INTEGER,
                channels_failed INTEGER,
                interrupts INTEGER,
                deaths INTEGER,
                active_time_seconds REAL
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS dungeons (
                dungeon_name TEXT,
                zone_id INTEGER,
                difficulty INTEGER,
                modifiers TEXT,
                completed INTEGER,
                score INTEGER,
                duration_seconds REAL,
                total_damage REAL,
                total_healing REAL,
                total_deaths INTEGER
            )
            """
        )

    # --------------------------------------------------------
    # Inserts
    # --------------------------------------------------------

    @staticmethod
    def _insert_players(
        cursor,
        session: CombatSession,
    ):

        summaries = {
            player.guid: PlayerAggregator.summarize_player(player)
            for player in session.players.values()
        }

        for player in session.players.values():

            summary = summaries[player.guid]

            cursor.execute(
                """
                INSERT OR REPLACE INTO players (
                    guid,
                    name,
                    damage_done,
                    healing_done,
                    damage_taken,
                    healing_received,
                    dps,
                    hps,
                    crits,
                    crit_rate,
                    casts_started,
                    casts_completed,
                    casts_failed,
                    channels_started,
                    channels_completed,
                    channels_failed,
                    interrupts,
                    deaths,
                    active_time_seconds
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    player.guid,
                    player.name,
                    player.total_damage_done,
                    player.total_healing_done,
                    player.total_damage_taken,
                    player.total_healing_received,
                    summary.get("dps", 0),
                    summary.get("hps", 0),
                    player.crits,
                    summary.get("crit_rate", 0),
                    summary.get("casts_started", 0),
                    summary.get("casts_completed", 0),
                    summary.get("casts_failed", 0),
                    summary.get("channels_started", 0),
                    summary.get("channels_completed", 0),
                    summary.get("channels_failed", 0),
                    player.interrupts,
                    player.deaths,
                    summary.get("active_time_seconds", 0),
                ),
            )

    @staticmethod
    def _insert_dungeons(
        cursor,
        session: CombatSession,
    ):

        for dungeon in session.dungeons:

            cursor.execute(
                """
                INSERT INTO dungeons (
                    dungeon_name,
                    zone_id,
                    difficulty,
                    modifiers,
                    completed,
                    score,
                    duration_seconds,
                    total_damage,
                    total_healing,
                    total_deaths
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dungeon.dungeon_name,
                    dungeon.zone_id,
                    dungeon.difficulty,
                    str(dungeon.dungeon_modifiers),
                    int(bool(dungeon.completed)),
                    dungeon.score,
                    dungeon.duration_seconds(),
                    dungeon.total_damage,
                    dungeon.total_healing,
                    dungeon.total_deaths,
                ),
            )


# ============================================================
# Replay Exporters
# ============================================================


class ReplayExporter:

    @staticmethod
    def export_positions(
        session: CombatSession,
        path: str | Path,
    ):

        payload = {
            "zone_name": session.current_zone_name,
            "zone_id": session.current_zone_id,
            "map_id": session.current_map_id,
            "dungeons": [
                {
                    "dungeon_name": dungeon.dungeon_name,
                    "started_at": str(dungeon.started_at),
                    "ended_at": str(dungeon.ended_at),
                    "encounter_count": len(dungeon.encounters),
                }
                for dungeon in session.dungeons
            ],
            "players": [],
        }

        for player in session.players.values():

            if not player.position:
                continue

            payload["players"].append({
                "guid": player.guid,
                "name": player.name,
                "current_health": player.current_health,
                "max_health": player.max_health,
                "entered_combat_at": str(player.entered_combat_at),
                "last_seen": str(player.last_seen),
                "x": player.position.x,
                "y": player.position.y,
                    "z": player.position.z,
                    "facing": player.position.facing,
            })

        write_json(payload, Path(path))
