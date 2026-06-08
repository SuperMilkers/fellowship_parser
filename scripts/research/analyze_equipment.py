from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path
import sys

# prefer package imports from src
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from fellowship_parser.parser import FellowshipLogParser
from fellowship_parser.enums.rarity_ids import RARITY as RARITY_MAP
from fellowship_parser.enums.stat_ids import STAT_IDS as BONUS_MAP


ROOT = Path(__file__).resolve().parents[2]
LOG_PATH = ROOT / "sample_logs" / "combatlog.txt"
OUTPUT_DIR = ROOT / "outputs"


COMBATANT_RE = re.compile(r"COMBATANT_INFO\|(.*)")


RARITY_MAP = {
    0: "unknown",
    1: "Common",
    2: "Uncommon",
    3: "Rare",
    4: "Epic",
    5: "Champion",
    6: "Heroic",
    7: "Legendary",
}


BONUS_MAP = {
    1: "stamina",
    2: "strength",
    3: "intellect",
    4: "agility",
    10: "crit",
    14: "haste",
    15: "expertise",
    23: "spirit",
    26: "armor",
}


EQUIPMENT_PATTERN = re.compile(
    r"\((\d+),(\d+),(\d+),(\d+),(\d+),(\d+),(\d+),\[(.*?)\]\)",
    re.DOTALL,
)


BONUS_PATTERN = re.compile(r"\((\d+),(\d+)\)")


KNOWN_ITEMS = {
    176: "Epic Tariq Relic (Sinbinding Stone)",
    1488: "Epic Agility Relic (Ancient Wardstone)",
    1826: "Epic Elarion Weapon",
    2693: "Epic Elarion Shoulders",
    2701: "Epic Elarion Ring",
    2712: "Epic Elarion Boots",
    2872: "Epic Ardeos Boots",
    2867: "Epic Ardeos Gloves",
    2902: "Champion Ardeos Weapon",
    3400: "Epic Sylvie Pants",
    3402: "Epic Sylvie Ring",
    3403: "Epic Sylvie Shoulders",
    3420: "Epic Sylvie Pants",
    3431: "Legendary Sylvie Necklace",
    3473: "Epic Sylvie Gloves",
    3493: "Epic Sylvie Ring",
    3512: "Epic Sylvie Cloak",
    3555: "Champion Sylvie Weapon",
    3690: "Legendary Vigour Cloak",
    3850: "Epic Helena Helmet",
    3860: "Epic Helena Ring",
    3871: "Legendary Helena Boots",
    3956: "Epic Helena Gloves",
    3963: "Epic Helena Helmet",
    3998: "Epic Helena Weapon",
}

KNOWN_ITEM_SLOTS = {
    176: "relic",
    1488: "relic",
    1826: "weapon",
    2693: "shoulders",
    2701: "ring",
    2712: "boots",
    2872: "boots",
    2867: "gloves",
    2902: "weapon",
    3400: "pants",
    3402: "ring",
    3403: "shoulders",
    3420: "pants",
    3431: "necklace",
    3473: "gloves",
    3493: "ring",
    3512: "cloak",
    3555: "weapon",
    3690: "cloak",
    3850: "helmet",
    3860: "ring",
    3871: "boots",
    3956: "gloves",
    3963: "helmet",
    3998: "weapon",
}


class EquipmentRow:
    def __init__(
        self,
        player_name: str,
        item_id: int,
        item_level: int,
        a1: int,
        a2: int,
        a3: int,
        a4: int,
        a5: int,
        bonuses: list[tuple[int, int]],
    ):
        self.player_name = player_name
        self.item_id = item_id
        self.item_level = item_level
        self.a1 = a1
        self.a2 = a2
        self.a3 = a3
        self.a4 = a4
        self.a5 = a5
        self.bonuses = bonuses



def extract_equipment_blob(line: str) -> str | None:
    # legacy helper retained for raw-line workflows; prefer using parser below
    return None



def extract_player_name(line: str) -> str:
    # prefer parsing via FellowshipLogParser; fallback to raw extraction
    try:
        parts = line.strip().split("|")
        return parts[4].strip('"')
    except Exception:
        return "UNKNOWN"



def parse_equipment_blob(blob: str, player_name: str) -> list[EquipmentRow]:
    # Parse an already-decoded equipment list (from parser.decoded_fields)
    rows: list[EquipmentRow] = []

    if not blob:
        return rows

    # blob expected to be a list of item dicts produced by the package decoder
    for item in blob:
        item_id = item.get("item_id")

        item_level = item.get("item_level")
        a1 = item.get("rarity_id")
        # a2..a6 map to other tuple indexes - preserve as-is
        a2 = item.get("upgrade_track_bucket")
        a3 = item.get("item_flags")
        a4 = item.get("current_upgrade_level")
        a5 = item.get("enhancement_template_id")

        bonuses = []
        for b in item.get("bonuses", []):
            bonuses.append((b.get("bonus_type_id"), b.get("value")))

        rows.append(
            EquipmentRow(
                player_name=player_name,
                item_id=int(item_id) if item_id is not None else None,
                item_level=int(item_level) if item_level is not None else None,
                a1=int(a1) if a1 is not None else None,
                a2=int(a2) if a2 is not None else None,
                a3=int(a3) if a3 is not None else None,
                a4=int(a4) if a4 is not None else None,
                a5=int(a5) if a5 is not None else None,
                bonuses=bonuses,
            )
        )

    return rows


def write_equipment_csv(rows: list[EquipmentRow]) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIR / "equipment_analysis.csv"

    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)

        writer.writerow(
            [
                "player",
                "item_id",
                "known_item",
                "known_slot",
                "item_level",
                "a1_rarity?",
                "a1_rarity_name",
                "a2_unknown",
                "a3_unknown",
                "a4_upgrade?",
                "a5_unknown",
                "bonuses",
            ]
        )

        for row in rows:
            formatted_bonuses = []

            for bonus_type, value in row.bonuses:
                stat_name = BONUS_MAP.get(bonus_type, "unknown")
                formatted_bonuses.append(f"{bonus_type}:{stat_name}={value}")

            writer.writerow(
                [
                    row.player_name,
                    row.item_id,
                    KNOWN_ITEMS.get(row.item_id, ""),
                    KNOWN_ITEM_SLOTS.get(row.item_id, ""),
                    row.item_level,
                    row.a1,
                    RARITY_MAP.get(row.a1, "unknown"),
                    row.a2,
                    row.a3,
                    row.a4,
                    row.a5,
                    " | ".join(formatted_bonuses),
                ]
            )

    return output_path



def write_summary(rows: list[EquipmentRow]) -> Path:
    output_path = OUTPUT_DIR / "equipment_summary.txt"

    attr1_counter = Counter()
    attr2_counter = Counter()
    attr3_counter = Counter()
    attr4_counter = Counter()
    attr5_counter = Counter()

    attr2_items = defaultdict(list)

    slot_by_a2 = defaultdict(Counter)
    slot_by_a3 = defaultdict(Counter)
    slot_by_a5 = defaultdict(Counter)

    for row in rows:
        attr1_counter[row.a1] += 1
        attr2_counter[row.a2] += 1
        attr3_counter[row.a3] += 1
        attr4_counter[row.a4] += 1
        attr5_counter[row.a5] += 1

        attr2_items[row.a2].append(
            (
                row.item_id,
                KNOWN_ITEMS.get(row.item_id, "unknown"),
                row.player_name,
            )
        )

        known_slot = KNOWN_ITEM_SLOTS.get(row.item_id)

        if known_slot:
            slot_by_a2[row.a2][known_slot] += 1
            slot_by_a3[row.a3][known_slot] += 1
            slot_by_a5[row.a5][known_slot] += 1

    with output_path.open("w", encoding="utf-8") as f:
        f.write("=== ATTRIBUTE VALUE COUNTS ===\n\n")

        f.write(f"a1 values: {dict(attr1_counter)}\n")
        f.write(f"a2 values: {dict(attr2_counter)}\n")
        f.write(f"a3 values: {dict(attr3_counter)}\n")
        f.write(f"a4 values: {dict(attr4_counter)}\n")
        f.write(f"a5 values: {dict(attr5_counter)}\n")

        f.write("\n=== a2 GROUPINGS ===\n\n")

        for attr2_value in sorted(attr2_items.keys()):
            f.write(f"a2={attr2_value}\n")

            for item_id, known_name, player_name in sorted(attr2_items[attr2_value]):
                f.write(
                    f"  item_id={item_id} known={known_name} player={player_name}\n"
                )

            f.write("\n")

        f.write("\n=== SLOT DISTRIBUTION BY a2 ===\n\n")

        for value in sorted(slot_by_a2.keys()):
            f.write(f"a2={value} -> {dict(slot_by_a2[value])}\n")

        f.write("\n=== SLOT DISTRIBUTION BY a3 ===\n\n")

        for value in sorted(slot_by_a3.keys()):
            f.write(f"a3={value} -> {dict(slot_by_a3[value])}\n")

        f.write("\n=== SLOT DISTRIBUTION BY a5 ===\n\n")

        for value in sorted(slot_by_a5.keys()):
            f.write(f"a5={value} -> {dict(slot_by_a5[value])}\n")

    return output_path



def main() -> None:
    if not LOG_PATH.exists():
        raise FileNotFoundError(f"Combat log not found: {LOG_PATH}")

    rows: list[EquipmentRow] = []

    with LOG_PATH.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if "|COMBATANT_INFO|" not in line:
                continue

            equipment_blob = extract_equipment_blob(line)

            if not equipment_blob:
                continue

            player_name = extract_player_name(line)

            print(f"Processing player={player_name} equipment_len={len(equipment_blob)}")
            parsed = parse_equipment_blob(equipment_blob, player_name)
            rows.extend(parsed)

    csv_path = write_equipment_csv(rows)
    summary_path = write_summary(rows)

    print(f"Parsed {len(rows)} equipment entries")
    print(f"CSV written to: {csv_path}")
    print(f"Summary written to: {summary_path}")


if __name__ == "__main__":
    main()