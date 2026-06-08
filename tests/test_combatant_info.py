from fellowship_parser.combatant_info import (
    decode_stats_block,
    decode_talent_block,
)


def test_decode_stats_block_empty():
    assert decode_stats_block(None) == []


def test_decode_talent_block_empty():
    assert decode_talent_block("") == []
