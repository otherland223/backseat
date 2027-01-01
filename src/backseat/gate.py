"""Decides whether the human is asked. The mind describes, this code decides.

@relation(R-ASK-1, R-ASK-2, R-ASK-4, scope=file)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum

from .character import Change
from .goals import GoalChange
from .ports import Command
from .skills import Recipe


class Level(IntEnum):
    DO = 0        # just do it
    ANNOUNCE = 1  # say it and do it
    ASK = 2       # ask. Gate.wait says how long
    WAIT = 3      # ask in a big decision. Gate.wait_big says how long


CATEGORIES = ("routine", "exploration", "economy", "combat", "quest",
              "character", "relationship", "story", "moral")

_D, _N, _A, _W = Level
PRESETS = {
    "watch":      dict(zip(CATEGORIES, (_D, _D, _D, _D, _D, _D, _N, _N, _N))),
    "highlights": dict(zip(CATEGORIES, (_D, _D, _D, _D, _N, _N, _N, _W, _W))),
    "coop":       dict(zip(CATEGORIES, (_D, _D, _N, _D, _A, _W, _A, _W, _W))),
    "director":   dict(zip(CATEGORIES, (_D, _A, _A, _A, _W, _W, _W, _W, _W))),
}


@dataclass(frozen=True)
class Decision:
    category: str
    options: tuple[Command, ...]
    choice: int = 0
    why: str = ""
    reversible: bool | None = None   # None means unknown, and unknown is not "yes"
    unsure: bool = False
    thought: str = ""               # for the narrative stream. A stated reason, not a proof
    new_skill: Recipe | None = None  # a proposal, used only when the switch allows it
    character: Change | None = None  # a wish to change its own values
    goals: tuple[GoalChange, ...] = ()
    notes: tuple = ()                # NoteChange: what it writes into its own notebook
    method: str = ""                 # its own advice on how to take notes, when it may change it
    for_goal: int = 0                # the number of the goal that this serves


@dataclass
class Gate:
    preset: str = "coop"
    overrides: dict[str, Level] = field(default_factory=dict)
    # Seconds until the AI decides by itself, or None: it waits until the human answers.
    wait: float | None = None
    wait_big: float | None = None

    def level(self, d: Decision, at_least: str | None = None) -> Level:
        """`at_least`: the category that the action block itself has, if it has one."""
        return max(self._level(c, d) for c in (d.category, at_least) if c is not None)

    def _level(self, category: str, d: Decision) -> Level:
        if category in self.overrides:
            return Level(self.overrides[category])      # the human said it explicitly
        # An unknown category is treated like the most important one.
        level = PRESETS[self.preset].get(category, PRESETS[self.preset]["moral"])
        if self.preset == "watch":
            return level
        # Doubt and "no way back" can only add a question. In small things they add none,
        # because then the human would be asked all the time.
        small = level is Level.DO
        if d.reversible is False:
            level = max(level, Level.ANNOUNCE if small else Level.ASK)
        if d.unsure and len(d.options) > 1 and not small:
            level = max(level, Level.ASK)
        return level

    def patience(self, d: Decision, level: Level) -> float | None:
        """How long the human has for an answer. What cannot be undone counts as big."""
        return self.wait_big if level is Level.WAIT or d.reversible is False else self.wait


def seconds(text) -> float | None:
    """A time to wait as the human writes it: "always", or a number of seconds."""
    if str(text) == "always":
        return None
    value = float(text)
    if not 1 <= value <= 86400:         # also refuses "nan"
        raise ValueError("a time to wait is 'always', or from 1 to 86400 seconds")
    return value
