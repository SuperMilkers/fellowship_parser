from __future__ import annotations

import argparse
from pathlib import Path
from typing import List

from .parser import FellowshipLogParser
from .state import CombatStateEngine
from .aggregators import SessionAggregator
from .exports import JSONExporter


class ReplayEngine:

    def __init__(self) -> None:
        self.parser = FellowshipLogParser()
        self.state = CombatStateEngine()
        self.events: List = []

    def process_file(self, path: str | Path):

        path = Path(path)

        for event in self.parser.parse_file(path):
            self.events.append(event)
            self.state.process_event(event)

        return self.state.session


def replay_file(path: str | Path):
    engine = ReplayEngine()
    return engine.process_file(path)


def main():

    parser = argparse.ArgumentParser(description="Replay Fellowship combat log into state engine")

    parser.add_argument(
        "logfile",
        type=str,
        nargs="?",
        default="sample_logs/combatlog.txt",
        help="Path to Fellowship combat log",
    )

    parser.add_argument(
        "--json",
        type=str,
        default=None,
        help="Path to write session JSON summary",
    )

    args = parser.parse_args()

    session = replay_file(args.logfile)

    print("Processed events:", len(session.players) + len(session.npcs))

    if args.json:
        JSONExporter.export_session(session, Path(args.json))


if __name__ == "__main__":
    main()
