from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from statistics import mean
from typing import Any, Dict, List, Optional

from .models import (
    AbilityStats,
    BuffState,
    CombatTimeline,
    EncounterState,
    PlayerState,
)


# ============================================================
# Helper Functions
# ============================================================


def safe_divide(a: float, b: float) -> float:

    if not b:
        return 0.0

    return a / b


# ============================================================
# Time Metrics
# ============================================================


class TimeMetrics:

    @staticmethod
    def active_time_seconds(player: PlayerState) -> float:

        if not player.entered_combat_at:
            return 0.0

        if not player.last_seen:
            return 0.0

        return (
            player.last_seen - player.entered_combat_at
        ).total_seconds()

    @staticmethod
    def encounter_duration(encounter: EncounterState) -> float:
        return encounter.duration_seconds()


# ============================================================
# Damage Metrics
# ============================================================


class DamageMetrics:

    @staticmethod
    def dps(
        damage: float,
        duration_seconds: float,
    ) -> float:

        return safe_divide(
            damage,
            duration_seconds,
        )

    @staticmethod
    def damage_per_cast(
        stats: AbilityStats,
    ) -> float:

        total_executions = (
            getattr(stats, "casts_completed", 0) +
            getattr(stats, "channels_completed", 0)
        )

        if total_executions <= 0:
            total_executions = stats.casts

        return safe_divide(
            stats.total_damage,
            max(total_executions, 1),
        )

    @staticmethod
    def crit_rate(stats: AbilityStats) -> float:

        total_hits = max(
            stats.hits + stats.crits,
            1,
        )

        return (
            safe_divide(stats.crits, total_hits)
            * 100.0
        )

    @staticmethod
    def average_hit(stats: AbilityStats) -> float:

        return safe_divide(
            stats.total_damage,
            stats.hits,
        )

    @staticmethod
    def burst_dps_windows(
        samples: List[float],
        window_size: int = 5,
    ) -> List[float]:

        if not samples:
            return []

        windows = []

        for index in range(len(samples)):

            chunk = samples[
                index:index + window_size
            ]

            if not chunk:
                continue

            windows.append(mean(chunk))

        return windows


# ============================================================
# Healing Metrics
# ============================================================


class HealingMetrics:

    @staticmethod
    def hps(
        healing: float,
        duration_seconds: float,
    ) -> float:

        return safe_divide(
            healing,
            duration_seconds,
        )

    @staticmethod
    def overhealing_percent(
        stats: AbilityStats,
    ) -> float:

        total = (
            stats.total_healing +
            stats.overhealing
        )

        return (
            safe_divide(stats.overhealing, total)
            * 100.0
        )

    @staticmethod
    def effective_healing(
        stats: AbilityStats,
    ) -> float:

        return max(
            0.0,
            stats.total_healing - stats.overhealing,
        )

    @staticmethod
    def healing_per_cast(
        stats: AbilityStats,
    ) -> float:

        total_executions = (
            getattr(stats, "casts_completed", 0) +
            getattr(stats, "channels_completed", 0)
        )

        if total_executions <= 0:
            total_executions = stats.casts

        return safe_divide(
            stats.total_healing,
            max(total_executions, 1),
        )


# ============================================================
# Cast Metrics
# ============================================================


class CastMetrics:

    @staticmethod
    def casts_per_minute(
        casts: int,
        duration_seconds: float,
    ) -> float:

        minutes = duration_seconds / 60.0

        return safe_divide(casts, minutes)

    @staticmethod
    def actions_per_minute(
        timeline: CombatTimeline,
        duration_seconds: float,
    ) -> float:

        total_actions = len(timeline.entries)

        minutes = duration_seconds / 60.0

        return safe_divide(total_actions, minutes)

    @staticmethod
    def cast_success_rate(
        started: int,
        completed: int,
    ) -> float:

        return (
            safe_divide(completed, started)
            * 100.0
        )

    @staticmethod
    def channel_success_rate(
        started: int,
        completed: int,
    ) -> float:

        return (
            safe_divide(completed, started)
            * 100.0
        )


# ============================================================
# Buff Metrics
# ============================================================


class BuffMetrics:

    @staticmethod
    def uptime_seconds(buff: BuffState) -> float:

        if not buff.applied_at:
            return 0.0

        end_time = (
            buff.removed_at or
            buff.refreshed_at
        )

        if not end_time:
            return 0.0

        return (
            end_time - buff.applied_at
        ).total_seconds()

    @staticmethod
    def uptime_percent(
        buff: BuffState,
        encounter_duration: float,
    ) -> float:

        uptime = BuffMetrics.uptime_seconds(buff)

        return (
            safe_divide(uptime, encounter_duration)
            * 100.0
        )


# ============================================================
# Modifier Metrics
# ============================================================


class ModifierMetrics:

    @staticmethod
    def modifier_percent(
        current: float,
        maximum: float,
    ) -> float:

        return (
            safe_divide(current, maximum)
            * 100.0
        )

    @staticmethod
    def missing_modifier_capacity(
        current: float,
        maximum: float,
    ) -> float:

        return max(0.0, maximum - current)

    @staticmethod
    def modifier_delta_per_second(
        delta: float,
        duration_seconds: float,
    ) -> float:

        return safe_divide(
            delta,
            duration_seconds,
        )


# ============================================================
# Timeline Metrics
# ============================================================


class TimelineMetrics:

    @staticmethod
    def events_per_second(
        timeline: CombatTimeline,
        duration_seconds: float,
    ) -> float:

        return safe_divide(
            len(timeline.entries),
            duration_seconds,
        )

    @staticmethod
    def event_counts(
        timeline: CombatTimeline,
    ) -> Dict[str, int]:

        counts = defaultdict(int)

        for entry in timeline.entries:
            counts[entry.event_name] += 1

        return dict(counts)


# ============================================================
# Encounter Metrics
# ============================================================


class EncounterMetrics:

    @staticmethod
    def effective_duration(
        encounter: EncounterState,
    ) -> float:

        duration = encounter.duration_seconds()

        if (
            duration <= 0 and
            encounter.started_at and
            encounter.last_combat_event_at
        ):
            duration = max(
                (
                    encounter.last_combat_event_at -
                    encounter.started_at
                ).total_seconds(),
                0.001,
            )

        return max(duration, 0.001)

    @staticmethod
    def raid_dps(
        encounter: EncounterState,
    ) -> float:

        duration = EncounterMetrics.effective_duration(encounter)

        return safe_divide(
            encounter.total_damage,
            duration,
        )
