"""Common tuple/index constants and small helpers for decoder migration.

Keep tuple index constants here so code avoids magic numeric indexes.
"""

# Modifier snapshot tuple indexes: (type, value, maximum)
MODIFIER_IDX_TYPE = 0
MODIFIER_IDX_VALUE = 1
MODIFIER_IDX_MAXIMUM = 2

# Equipment tuple indexes used in COMBATANT_INFO equipment tuples
EQUIP_IDX_ITEM_ID = 0
EQUIP_IDX_ITEM_LEVEL = 1
EQUIP_IDX_RARITY = 2
EQUIP_IDX_UPGRADE_BUCKET = 3
EQUIP_IDX_ITEM_FLAGS = 4
EQUIP_IDX_CURRENT_UPGRADE = 5
EQUIP_IDX_ENHANCEMENT_TEMPLATE = 6
EQUIP_IDX_BONUSES = 7
