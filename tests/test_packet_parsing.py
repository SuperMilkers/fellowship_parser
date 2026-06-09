from __future__ import annotations

from fellowship_parser.aggregators import DungeonAggregator
from fellowship_parser.parser import FellowshipLogParser
from fellowship_parser.state import CombatStateEngine


def test_dungeon_end_parses_score_and_completion_duration():
    parser = FellowshipLogParser()
    event = parser.parse_line(
        '2026-06-07T00:00:00Z|DUNGEON_END|"Stormwatch"|12|46|[4,6,25,19]|1|408340|865.000000|1|0'
    )

    assert event.score == 408340
    assert event.duration_seconds == 865.0
    assert event.success == 1
    assert event.timed_completion_flag == 1
    assert event.unknown_flag == 0


def test_dungeon_end_score_survives_state_and_summary_serialization():
    parser = FellowshipLogParser()
    engine = CombatStateEngine()

    start_event = parser.parse_line(
        '2026-06-07T00:00:00Z|DUNGEON_START|"Stormwatch"|12|46|[4,6,25,19]|0'
    )
    end_event = parser.parse_line(
        '2026-06-07T00:00:10Z|DUNGEON_END|"Stormwatch"|12|46|[4,6,25,19]|1|408340|865.000000|1|0'
    )

    engine.process_event(start_event)
    engine.process_event(end_event)

    assert len(engine.session.dungeons) == 1
    dungeon = engine.session.dungeons[0]
    summary = DungeonAggregator.summarize_dungeon(dungeon)

    assert dungeon.score == 408340
    assert summary["score"] == 408340


def test_periodic_damage_uses_primary_ability_id_field():
    parser = FellowshipLogParser()
    event = parser.parse_line(
        '2026-06-07T19:59:44.046-04:00|ABILITY_PERIODIC_DAMAGE|Player-77071456|"Nuuvv"|Npc-506463200-12|"Pillager"|2616|"Echoes of Ruin"|1887|797|0|-1|0|797|Magical|Hit|246109|246109|0|-22705.562500|22288.859375|1.304688|[]|1801920|1921058|0|-22541.101562|22991.593750|4.970685|[]'
    )

    assert event.ability_id == 2616
    assert event.ability_name == "Echoes of Ruin"
