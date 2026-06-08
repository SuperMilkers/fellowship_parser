from __future__ import annotations

import sys

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import argparse
import json
from typing import Dict, List

from fellowship_parser.aggregators import SessionAggregator
from fellowship_parser.exports import JSONExporter
from fellowship_parser.parser import FellowshipLogParser
from fellowship_parser.state import CombatStateEngine


# ============================================================
# Helpers
# ============================================================


def print_banner():

    print()
    print("=" * 80)
    print(" Fellowship Parser - Output Comparison Tool")
    print("=" * 80)
    print()



def print_session_summary(summary: Dict):

    print("=== SESSION SUMMARY ===")
    print()

    print(f"Total Events:      {summary['session']['total_events']}")
    print(f"Unknown Events:    {summary['session']['unknown_events']}")
    print(f"Unknown Variants:  {summary['session']['unknown_variants']}")
    print()

    print(f"Players:           {len(summary['session']['players'])}")
    print(f"Dungeons:          {len(summary['dungeons'])}")
    print(f"Orphan Encounters: {len(summary['orphan_encounters'])}")
    print()



def print_top_players(summary: Dict, limit: int = 10):

    print("=== TOP PLAYERS ===")
    print()

    players = summary["session"]["players"][:limit]

    for index, player in enumerate(players, start=1):

        print(
            f"{index:>2}. "
            f"{player['name']:<24} "
            f"DPS={player['dps']:>10,.2f} "
            f"Damage={player['damage_done']:>14,.0f} "
            f"Crit={player['crit_rate']:>6.2f}%"
        )

    print()



def print_dungeon_summary(summary: Dict):

    print("=== DUNGEONS ===")
    print()

    from fellowship_parser.aggregators import DungeonAggregator

    for dungeon_state in summary["dungeons"]:

        dungeon = DungeonAggregator.summarize_dungeon(
            dungeon_state
        )

        print(
            f"{dungeon['dungeon_name']} | "
            f"Duration={dungeon['duration_seconds']:.2f}s | "
            f"Damage={dungeon['total_damage']:.0f} | "
            f"Healing={dungeon['total_healing']:.0f} | "
            f"Deaths={dungeon['total_deaths']}"
        )

        for encounter in dungeon["encounters"]:

            print(
                f"    - {encounter['encounter_name']} | "
                f"Success={encounter['success']} | "
                f"Duration={encounter['duration_seconds']:.2f}s | "
                f"Raid DPS={safe_divide(encounter['total_damage'], encounter['duration_seconds']):.2f}"
            )

    print()



def safe_divide(a: float, b: float) -> float:

    if not b:
        return 0.0

    return a / b


# ============================================================
# Validation
# ============================================================


class ValidationReport:

    def __init__(self):

        self.warnings: List[str] = []
        self.errors: List[str] = []

    def add_warning(self, message: str):
        self.warnings.append(message)

    def add_error(self, message: str):
        self.errors.append(message)

    def print_report(self):

        print("=== VALIDATION REPORT ===")
        print()

        if not self.errors and not self.warnings:
            print("No validation issues detected")
            print()
            return

        if self.errors:

            print("Errors:")

            for error in self.errors:
                print(f"  - {error}")

            print()

        if self.warnings:

            print("Warnings:")

            for warning in self.warnings:
                print(f"  - {warning}")

            print()


# ============================================================
# Validation Logic
# ============================================================


class OutputValidator:

    @staticmethod
    def validate(summary: Dict) -> ValidationReport:

        report = ValidationReport()

        OutputValidator._validate_events(summary, report)
        OutputValidator._validate_players(summary, report)
        OutputValidator._validate_dungeons(summary, report)

        return report

    # --------------------------------------------------------

    @staticmethod
    def _validate_events(summary: Dict, report: ValidationReport):

        total_events = summary.get("total_events", 0)

        if total_events <= 0:
            report.add_error("No events parsed")

        unknown_events = summary.get("unknown_events", 0)

        if unknown_events > 0:
            report.add_warning(
                f"Unknown events detected: {unknown_events}"
            )

    # --------------------------------------------------------

    @staticmethod
    def _validate_players(summary: Dict, report: ValidationReport):

        players = summary.get("players", [])

        if not players:
            report.add_warning("No players detected")
            return

        for player in players:

            if player["damage_done"] < 0:
                report.add_error(
                    f"Negative damage for {player['name']}"
                )

            if player["healing_done"] < 0:
                report.add_error(
                    f"Negative healing for {player['name']}"
                )

            if player["crit_rate"] > 100:
                report.add_warning(
                    f"Crit rate > 100% for {player['name']}"
                )

    # --------------------------------------------------------

    @staticmethod
    def _validate_dungeons(summary: Dict, report: ValidationReport):

        from fellowship_parser.aggregators import DungeonAggregator

        for dungeon_state in summary.get("dungeons", []):

            dungeon = DungeonAggregator.summarize_dungeon(
                dungeon_state
            )

            if dungeon["duration_seconds"] < 0:
                report.add_error(
                    f"Negative dungeon duration: {dungeon['dungeon_name']}"
                )

            for encounter in dungeon["encounters"]:

                if encounter["duration_seconds"] < 0:
                    report.add_error(
                        f"Negative encounter duration: {encounter['encounter_name']}"
                    )


# ============================================================
# Main Comparison Pipeline
# ============================================================


class ComparisonRunner:

    def __init__(self, logfile: Path):

        self.logfile = logfile

        self.parser = FellowshipLogParser()
        self.state_engine = CombatStateEngine()

    def run(self) -> Dict:

        parsed_events = 0

        for event in self.parser.parse_file(self.logfile):

            if event is None:
                continue

            parsed_events += 1

            if parsed_events <= 25:
                print(
                    f"PARSED {parsed_events}: "
                    f"{event.event_name}"
                )

            self.state_engine.process_event(event)

        print()
        print(f"Parsed Events: {parsed_events}")
        print()

        session = self.state_engine.session

        session.log_path = str(self.logfile)

        return {
            "session": SessionAggregator.summarize_session(session),
            "dungeons": [
                dungeon
                for dungeon in session.dungeons
            ],
            "orphan_encounters": [
                encounter
                for encounter in session.orphan_encounters
            ],
        }


# ============================================================
# CLI
# ============================================================


def build_argument_parser() -> argparse.ArgumentParser:

    parser = argparse.ArgumentParser(
        description="Compare Fellowship Parser Outputs"
    )

    parser.add_argument(
        "logfile",
        type=str,
        nargs="?",
        default="sample_logs/combatlog.txt",
        help="Path to combat log",
    )

    parser.add_argument(
        "--export-json",
        type=str,
        default=None,
        help="Export aggregated session JSON",
    )

    parser.add_argument(
        "--top",
        type=int,
        default=10,
        help="Number of top players to print",
    )

    return parser


# ============================================================
# Main
# ============================================================


def main():

    argument_parser = build_argument_parser()

    args = argument_parser.parse_args()

    logfile = Path(args.logfile)

    if not logfile.is_absolute():
        candidate_paths = [
            Path.cwd() / logfile,
            PROJECT_ROOT / logfile,
            PROJECT_ROOT / "sample_logs" / logfile.name,
            PROJECT_ROOT / "tests" / logfile,
            PROJECT_ROOT / "tests" / "sample_logs" / logfile.name,
        ]
        resolved = None
        for candidate in candidate_paths:
            if candidate.exists():
                resolved = candidate.resolve()
                break
        if resolved:
            logfile = resolved

    if not logfile.exists():
        raise FileNotFoundError(logfile)

    print_banner()

    print(f"Parsing: {logfile}")
    print()

    runner = ComparisonRunner(logfile)

    summary = runner.run()

    print_session_summary(summary)
    print_top_players(summary, limit=args.top)
    print_dungeon_summary(summary)

    validation = OutputValidator.validate(summary)
    validation.print_report()

    if args.export_json:

        output_path = Path(args.export_json)

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        JSONExporter.export_session(
            runner.state_engine.session,
            output_path,
        )

        print(f"Exported JSON -> {output_path}")
        print()


if __name__ == "__main__":
    main()