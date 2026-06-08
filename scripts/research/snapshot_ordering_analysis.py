# tests/snapshot_ordering_analysis.py

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fellowship_parser.parser import FellowshipLogParser


REPORT_WIDTH = 100


@dataclass
class ResetEvent:
    timestamp: float
    entity_name: str
    entity_guid: str
    old_value: float
    new_value: float
    delta: float

    event_name: str
    effect_id: int | None
    effect_name: str | None
    source_ability_id: int | None

    local_lineage_id: int | None
    root_lineage_id: int | None

    nearest_prior: dict | None
    nearest_following: dict | None
    nearest_any: dict | None

    hypothesis: str


def safe_get(obj: Any, key: str, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def load_hero_catalog(path: str = "docs/heroinfo.json") -> dict:
    p = Path(path)

    if not p.exists():
        return {"heroes": []}

    with open(p, "r", encoding="utf-8") as f:
        raw = json.load(f)

    if isinstance(raw, dict):
        heroes = raw.get("heroes", [])

    elif isinstance(raw, list):
        heroes = raw

    else:
        heroes = []

    normalized = []

    for hero in heroes:
        if not isinstance(hero, dict):
            continue

        hero.pop("profiles", None)
        hero.pop("ui_roi", None)

        abilities = []

        raw_abilities = hero.get("abilities", [])

        if isinstance(raw_abilities, dict):
            raw_abilities = list(raw_abilities.values())

        for ab in raw_abilities:
            if not isinstance(ab, dict):
                continue

            effects = ab.get("effects", [])

            if isinstance(effects, dict):
                effects = list(effects.values())

            cleaned_effects = []

            for eff in effects:
                if not isinstance(eff, dict):
                    continue
                cleaned_effects.append(eff)

            ab["effects"] = cleaned_effects
            abilities.append(ab)

        hero["abilities"] = abilities
        normalized.append(hero)

    return {"heroes": normalized}


def build_indexes(catalog: dict):
    hero_by_id = {}
    ability_by_id = {}
    effect_by_id = {}
    ability_owner_by_id = {}
    ultimate_ids = set()

    for hero in catalog.get("heroes", []):
        hero_id = hero.get("id")
        hero_name = hero.get("name")

        if hero_id is not None:
            hero_by_id[int(hero_id)] = hero_name

        for ab in hero.get("abilities", []):
            ab_id = ab.get("id")
            ab_name = ab.get("name")

            if ab_id is not None:
                ability_by_id[int(ab_id)] = ab_name
                ability_owner_by_id[int(ab_id)] = hero_name

            tags = ab.get("tags", []) or []
            role = ab.get("role", "")

            if (
                "ultimate" in tags
                or role == "ultimate"
                or "ult" in ab_name.lower()
            ):
                if ab_id is not None:
                    ultimate_ids.add(int(ab_id))

            for eff in ab.get("effects", []):
                eff_id = eff.get("id")
                eff_name = eff.get("name")

                if eff_id is not None:
                    effect_by_id[int(eff_id)] = eff_name

    return {
        "hero_by_id": hero_by_id,
        "ability_by_id": ability_by_id,
        "effect_by_id": effect_by_id,
        "ultimate_ids": ultimate_ids,
        "ability_owner_by_id": ability_owner_by_id,
    }


class SnapshotOrderingAnalyzer:
    def __init__(
        self,
        logfile: str,
        threshold: float = 25.0,
        reset_to_ceiling: float = 10.0,
        prior_window: float = 5.0,
        following_window: float = 2.0,
    ):
        self.logfile = logfile
        self.threshold = threshold
        self.reset_to_ceiling = reset_to_ceiling
        self.prior_window = prior_window
        self.following_window = following_window

        self.catalog = load_hero_catalog()
        self.indexes = build_indexes(self.catalog)

        self.guid_to_hero_id = {}
        self.guid_to_hero_name = {}

        self.total_events = 0
        self.combat_events = 0
        self.cast_events = 0
        self.samples = 0

        self.resets: list[ResetEvent] = []

        self.prior_events = deque(maxlen=5000)
        self.future_events = []

        self.last_type4 = {}

        self.reset_event_types = Counter()
        self.prior_event_types = Counter()
        self.following_event_types = Counter()
        self.lineage_counter = Counter()
        self.phase_counter = Counter()
        self.hero_phase_counter = defaultdict(Counter)

        self.unknown_effect_ids = Counter()
        self.unknown_ability_ids = Counter()
        self.unknown_hero_ids = Counter()

    def resolve_ability(self, ability_id):
        if ability_id is None:
            return None

        name = self.indexes["ability_by_id"].get(int(ability_id))

        if not name:
            self.unknown_ability_ids[int(ability_id)] += 1

        return name

    def resolve_effect(self, effect_id):
        if effect_id is None:
            return None

        name = self.indexes["effect_by_id"].get(int(effect_id))

        if not name:
            self.unknown_effect_ids[int(effect_id)] += 1

        return name

    def resolve_guid_hero(self, guid, fallback_ability_id=None, fallback_name=None):
        if guid in self.guid_to_hero_name:
            return self.guid_to_hero_name[guid]

        if fallback_ability_id is not None:
            owner = self.indexes.get("ability_owner_by_id", {}).get(
                int(fallback_ability_id)
            )

            if owner:
                return owner

        return fallback_name

    def is_ultimate(self, ability_id):
        if ability_id is None:
            return False

        return int(ability_id) in self.indexes["ultimate_ids"]

    def extract_timestamp(self, event):
        value = (
            safe_get(event, "time")
            or safe_get(event, "timestamp")
            or safe_get(event, "ts")
            or 0.0
        )

        try:
            if hasattr(value, "timestamp"):
                return float(value.timestamp())

            return float(value)

        except Exception:
            return 0.0

    def classify_phase(self, reset_event, prior):
        if not prior:
            return "asynchronous"

        dt = abs(reset_event.timestamp - prior["time"])

        pname = prior["event_name"]

        if pname == "ABILITY_CAST_SUCCESS" and dt <= 0.05:
            return "spend_on_cast_success"

        if pname == "ABILITY_CHANNEL_START" and dt <= 0.05:
            return "spend_on_channel_start"

        if pname == "ABILITY_CAST_START" and dt <= 0.05:
            return "spend_on_cast_start"

        if pname == "ABILITY_DAMAGE":
            return "spend_on_damage"

        if pname == "ABILITY_PERIODIC_DAMAGE":
            return "spend_on_periodic_damage"

        return "asynchronous"

    def process_event(self, event):
        self.total_events += 1

        event_name = safe_get(event, "event_name", "UNKNOWN")
        timestamp = self.extract_timestamp(event)

        if event_name == "COMBATANT_INFO":

            combatant_guid = (
                safe_get(event, "combatant_guid")
                or safe_get(event, "guid")
                or safe_get(event, "source_guid")
            )

            hero_id = (
                safe_get(event, "hero_id")
                or safe_get(event, "class_id")
                or safe_get(event, "archetype_id")
            )

            # coerce hero_id to int when possible
            if hero_id is not None:
                try:
                    hero_id = int(hero_id)
                except Exception:
                    pass

            hero_name = (
                safe_get(event, "hero_name")
                or safe_get(event, "class_name")
                or safe_get(event, "archetype_name")
            )

            # fallback resolve from heroinfo.json
            if hero_name is None and hero_id is not None:
                hero_name = self.indexes["hero_by_id"].get(int(hero_id))

            if combatant_guid:

                if hero_id is not None:
                    self.guid_to_hero_id[combatant_guid] = hero_id

                if hero_name:
                    self.guid_to_hero_name[combatant_guid] = hero_name

            # optional quick debug mapping
            if combatant_guid and hero_name:
                self.guid_to_hero_name[combatant_guid] = hero_name

        if "CAST" in event_name or "CHANNEL" in event_name:
            self.cast_events += 1

        if any(
            x in event_name
            for x in [
                "DAMAGE",
                "HEAL",
                "SWING",
            ]
        ):
            self.combat_events += 1

        source_mods = safe_get(event, "source_modifier_snapshot", []) or []

        if isinstance(source_mods, str):
            return

        entity_name = safe_get(event, "source_name")
        entity_guid = safe_get(event, "source_guid")

        current_type4 = None

        for mod in source_mods:
            mod_type = safe_get(mod, "modifier_type")

            if mod_type == 4:
                current_type4 = float(safe_get(mod, "value", 0.0))
                break

        if current_type4 is None:
            return

        self.samples += 1

        key = entity_guid

        prev = self.last_type4.get(key)

        if prev:
            old_value = prev["value"]

            if (
                old_value >= self.threshold
                and current_type4 <= self.reset_to_ceiling
            ):
                nearest_prior = self.find_prior(timestamp)

                resolved_hero_name = self.resolve_guid_hero(
                    entity_guid,
                    fallback_ability_id=safe_get(event, "ability_id"),
                    fallback_name=entity_name,
                )

                reset = ResetEvent(
                    timestamp=timestamp,
                    entity_name=resolved_hero_name,
                    entity_guid=entity_guid,
                    old_value=old_value,
                    new_value=current_type4,
                    delta=old_value - current_type4,
                    event_name=event_name,
                    effect_id=safe_get(event, "effect_id"),
                    effect_name=self.resolve_effect(
                        safe_get(event, "effect_id")
                    ),
                    source_ability_id=safe_get(
                        event,
                        "source_ability_id",
                    ),
                    local_lineage_id=safe_get(
                        event,
                        "local_lineage_id",
                    ),
                    root_lineage_id=safe_get(
                        event,
                        "root_lineage_id",
                    ),
                    nearest_prior=nearest_prior,
                    nearest_following=None,
                    nearest_any=nearest_prior,
                    hypothesis="",
                )

                phase = self.classify_phase(reset, nearest_prior)

                reset.hypothesis = phase

                self.phase_counter[phase] += 1
                self.hero_phase_counter[resolved_hero_name][phase] += 1

                self.reset_event_types[
                    (
                        reset.effect_id,
                        reset.effect_name,
                        reset.event_name,
                    )
                ] += 1

                if nearest_prior:
                    self.prior_event_types[
                        (
                            nearest_prior.get("ability_id"),
                            nearest_prior.get("ability_name"),
                            nearest_prior.get("event_name"),
                        )
                    ] += 1

                self.lineage_counter[
                    (
                        reset.local_lineage_id,
                        reset.root_lineage_id,
                    )
                ] += 1

                self.resets.append(reset)

        self.last_type4[key] = {
            "value": current_type4,
            "time": timestamp,
        }

        # build prior event entry with normalized hero_id
        prior_hero_id = safe_get(event, "hero_id")
        if prior_hero_id is not None:
            try:
                prior_hero_id = int(prior_hero_id)
            except Exception:
                pass

        self.prior_events.append(
            {
                "time": timestamp,
                "event_name": event_name,
                "ability_id": safe_get(event, "ability_id"),
                "ability_name": self.resolve_ability(
                    safe_get(event, "ability_id")
                ),
                "effect_id": safe_get(event, "effect_id"),
                "effect_name": self.resolve_effect(
                    safe_get(event, "effect_id")
                ),
                "hero_id": prior_hero_id,
            }
        )

    def find_prior(self, ts):
        for ev in reversed(self.prior_events):
            if ts - ev["time"] <= self.prior_window:
                return ev
        return None

    def run(self):
        parser = FellowshipLogParser()

        for event in parser.parse_file(self.logfile):
            self.process_event(event)

        self.write_report()

    def write_report(self):
        output_path = Path("outputs/snapshot_ordering_report.txt")
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", encoding="utf-8") as f:
            def w(line=""):
                f.write(line + "\n")

            w("=" * REPORT_WIDTH)
            w("SNAPSHOT ORDERING ANALYSIS")
            w("=" * REPORT_WIDTH)
            w()

            w(f"Logfile: {self.logfile}")
            w(f"Threshold: {self.threshold}")
            w(f"Reset-to ceiling: {self.reset_to_ceiling}")
            w()

            w("SUMMARY")
            w("-" * REPORT_WIDTH)
            w(f"Total events parsed:        {self.total_events}")
            w(f"Combat packet events:       {self.combat_events}")
            w(f"Cast/channel events:        {self.cast_events}")
            w(f"Type 4 samples:             {self.samples}")
            w(f"Detected resets:            {len(self.resets)}")
            w()

            w("SPEND PHASE DISTRIBUTION")
            w("-" * REPORT_WIDTH)

            for phase, count in self.phase_counter.most_common():
                w(f"{count:8d}  {phase}")

            w()

            w("RESET EVENT TYPES")
            w("-" * REPORT_WIDTH)

            for item, count in self.reset_event_types.most_common(50):
                w(f"{count:8d}  {item}")

            w()

            w("NEAREST PRIOR EVENTS")
            w("-" * REPORT_WIDTH)

            for item, count in self.prior_event_types.most_common(50):
                w(f"{count:8d}  {item}")

            w()

            w("LINEAGE CORRELATIONS")
            w("-" * REPORT_WIDTH)

            for item, count in self.lineage_counter.most_common(50):
                w(f"{count:8d}  {item}")

            w()

            w("HERO SPEND PATTERNS")
            w("-" * REPORT_WIDTH)

            hero_rollup = defaultdict(Counter)

            for reset in self.resets:
                hero_rollup[reset.entity_name][reset.hypothesis] += 1

            for hero, phases in sorted(
                hero_rollup.items(),
                key=lambda x: sum(x[1].values()),
                reverse=True,
            ):
                dominant = phases.most_common(1)[0]

                total = sum(phases.values())

                confidence = "LOW"

                if dominant[1] >= 10:
                    confidence = "HIGH"
                elif dominant[1] >= 5:
                    confidence = "MEDIUM"

                w(
                    f"{hero}: "
                    f"dominant={dominant[0]} "
                    f"count={dominant[1]} "
                    f"total={total} "
                    f"confidence={confidence}"
                )

            w()

            w("UNKNOWN EFFECT IDS")
            w("-" * REPORT_WIDTH)

            for eff, count in self.unknown_effect_ids.most_common(25):
                w(f"{count:8d}  effect_id={eff}")

            w()

            w("UNKNOWN ABILITY IDS")
            w("-" * REPORT_WIDTH)

            for ab, count in self.unknown_ability_ids.most_common(25):
                w(f"{count:8d}  ability_id={ab}")

            w()

            w("UNKNOWN HERO IDS")
            w("-" * REPORT_WIDTH)

            for hero_id, count in self.unknown_hero_ids.most_common(25):
                w(f"{count:8d}  hero_id={hero_id}")

            w()

            w("GUID -> HERO MAPPINGS")
            w("-" * REPORT_WIDTH)

            for guid, hero in sorted(self.guid_to_hero_name.items())[:100]:
                w(f"{guid} -> {hero}")

            w()

            w("FINAL HYPOTHESIS")
            w("-" * REPORT_WIDTH)
            w(
                "Type 4 behaves like a spendable hero resource "
                "whose consumption timing varies by hero and ability."
            )

        print(f"Report written to: {output_path}")


def main():
    ap = argparse.ArgumentParser()

    ap.add_argument(
        "logfile",
        nargs="?",
        default="sample_logs/combatlog.txt",
    )
    ap.add_argument("--threshold", type=float, default=25.0)
    ap.add_argument("--reset-to", type=float, default=10.0)

    args = ap.parse_args()

    analyzer = SnapshotOrderingAnalyzer(
        logfile=args.logfile,
        threshold=args.threshold,
        reset_to_ceiling=args.reset_to,
    )

    analyzer.run()


if __name__ == "__main__":
    main()