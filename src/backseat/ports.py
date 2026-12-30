"""The contracts between the general core and one particular game.

Nothing here may name a game. A game adapter supplies Sensors, an InputDevice and
Skills. The core never knows which implementation is behind them.

@relation(R-SEE-1, R-BODY-1, R-MEM-2, scope=file)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Protocol


class Access(Enum):
    PLAYER = "player"          # a human at the screen could know this now
    PRIVILEGED = "privileged"  # only for skills and scoring, never for the mind


@dataclass(frozen=True)
class Fact:
    key: str                   # e.g. "hero.health", "npc.farmer.pos"
    value: Any
    source: str                # e.g. "engine", "hud", "screen", "ram"
    access: Access = Access.PRIVILEGED  # a forgotten label hides a fact, never leaks it
    confidence: float = 1.0


@dataclass(frozen=True)
class Event:
    kind: str                  # "dialogue", "result", "human", "decision", ...
    text: str
    source: str = "game"
    data: dict = field(default_factory=dict)
    access: Access = Access.PRIVILEGED  # as for facts: a sensor must say that a player could notice it


@dataclass(frozen=True)
class Command:
    """What the mind asks for: a verb, its arguments and when to stop."""
    verb: str                  # e.g. "go_to", "talk", "fight"
    args: dict = field(default_factory=dict)
    max_ticks: int = 200


class ModelError(RuntimeError):
    """A model gave no usable answer. The play loop tries again."""


class Status(Enum):
    DONE = "done"
    FAILED = "failed"
    INTERRUPTED = "interrupted"
    TIMEOUT = "timeout"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class Result:
    status: Status
    reason: str = ""


class Sensor(Protocol):
    """One way to look at the game: engine plugin, HUD reader, screenshot model, RAM."""
    name: str

    def read(self) -> list[Fact]: ...
    def events(self) -> list[Event]: ...
    # Optional: shown() -> list[Observation], what its encoders give beside facts: pictures and numbers.


@dataclass(frozen=True)
class Observation:
    """What one encoder makes of one moment of the game. An encoder fills what it can give, and leaves the rest empty."""
    by: str = ""                 # the name of the encoder
    facts: tuple = ()            # (key, value) in words, for the mind
    targets: dict = field(default_factory=dict)   # name -> what an action block needs to get there
    picture: bytes | None = None # a JPEG, for a mind that can see
    numbers: tuple = ()          # a vector, for a part that can read numbers


class Encoder(Protocol):
    """Turns the game as it is now into an observation. Any number of encoders work side by side.

    `moment` is the game as the adapter has it, for example a picture of the screen.
    """
    name: str

    def encode(self, moment: Any) -> Observation: ...


class InputDevice(Protocol):
    """Raw keys. Used by skills and as a last resort, not by the mind."""

    def press(self, key: str) -> None: ...
    def release_all(self) -> None: ...


class SkillRun(Protocol):
    def poll(self) -> Result | None: ...   # None means: still running
    def cancel(self) -> None: ...


class Skill(Protocol):
    """An action block: one way to carry out one verb. Behind it can be a key press,
    a script, an engine command or a trained model. Several may offer the same verb.

    A block that can decide something for the story, such as an answer in a dialogue, also has
    `category`, for example "story". Then the human is asked at least as often as for that
    category, whatever the mind says, and no recipe can use the block without a new decision."""
    verb: str
    name: str

    def offers(self, world: "WorldView") -> list[Command]: ...  # possible now, as the player sees it
    def ready(self, command: Command, world: "WorldView") -> bool: ...
    def start(self, command: Command, world: "WorldView") -> SkillRun: ...


class WorldView(Protocol):
    def get(self, key: str, default: Any = None) -> Any: ...


class Memory(Protocol):
    """Swappable. Sees only events that the player could experience."""
    name: str

    def observe(self, event: Event) -> None: ...
    def recall(self, query: str, limit: int = 5) -> list[str]: ...
    def maintain(self, trigger: str) -> None: ...
    def snapshot(self) -> bytes: ...
    def restore(self, data: bytes) -> None: ...

    def show(self) -> list[dict]:
        """All that it knows, for a human to read, in pages of any number:
        {"title": ..., "about": ..., "items": [text or {"text": ..., "note": ...}]}"""
        ...
