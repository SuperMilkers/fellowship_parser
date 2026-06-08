"""Fellowship parser package entrypoint.

This package mirrors existing top-level modules and provides a package-oriented
layout for future development. It intentionally keeps implementation parity
with the original modules; imports inside this package use relative imports.
"""

from .parser import FellowshipLogParser

__all__ = [
    "parser",
    "events",
    "schemas",
    "state",
    "models",
    "utils",
    "aggregators",
    "exports",
    "metrics",
    "FellowshipLogParser",
]

__version__ = "0.0.0-migration"
