"""Player skills: recipes made of action blocks, which can develop during play.

An action block is any `Skill` of the adapter: a key press, a script, an engine
command or a trained model. A recipe only combines blocks and other recipes. It is
data, not code, so it can be read, checked, stopped and repaired.

@relation(R-SKILL-1, R-SKILL-2, R-SKILL-3, R-SKILL-4, R-SKILL-5, scope=file)
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from .ports import Command, Result, Status

OPS = {
    "exists": lambda a, b: a is not None,
    "missing": lambda a, b: a is None,
    "is": lambda a, b: a == b,
    "below": lambda a, b: a is not None and a < b,
    "at_least": lambda a, b: a is not None and a >= b,
}


def fill(value: Any, args: dict) -> Any:
    """'{target}' alone keeps the type of the argument, inside a text it becomes text."""
    if not isinstance(value, str):
        return value
    for name, arg in args.items():
        if value == "{" + name + "}":
            return arg
        value = value.replace("{" + name + "}", str(arg))
    return value


@dataclass(frozen=True)
class Condition:
    key: str
    op: str
    value: Any = None

    def holds(self, view, args: dict) -> bool:
        return OPS[self.op](view.get(fill(self.key, args)), fill(self.value, args))


@dataclass(frozen=True)
class Recipe:
    name: str
    steps: tuple[Command, ...]
    success: tuple[Condition, ...]          # checked in the game, not by asking the model
    params: tuple[str, ...] = ()
    needs: tuple[Condition, ...] = ()
    stop: tuple[Condition, ...] = ()        # give up when one of these holds
    about: str = ""
    author: str = "ai"

    @classmethod
    def from_dict(cls, d: dict) -> "Recipe":
        conditions = {k: tuple(Condition(**c) for c in d.get(k, ()))
                      for k in ("success", "needs", "stop")}
        return cls(d["name"], tuple(Command(**s) for s in d["steps"]),
                   params=tuple(d.get("params", ())), about=d.get("about", ""),
                   author=d.get("author", "ai"), **conditions)


class SelfModification(Enum):
    OFF = "off"          # skills are fixed. Use this for the memory study
    APPROVE = "approve"  # the AI proposes, the human decides
    ON = "on"            # the AI decides


class Stage(Enum):
    TRYING = "trying"
    TRUSTED = "trusted"
    RETIRED = "retired"


@dataclass
class Entry:
    recipe: Recipe
    stage: Stage = Stage.TRYING
    outcomes: list[bool] = field(default_factory=list)

    def record(self) -> str:
        return f"{sum(self.outcomes)}/{len(self.outcomes)}"


class SkillBook:
    TRUST_AFTER = 3      # wins in a row
    RETIRE_WINDOW = 5    # retire when fewer than 2 of the last 5 worked

    def __init__(self, mode: SelfModification = SelfModification.OFF, starters: tuple[Recipe, ...] = ()):
        self.mode = mode
        self.entries = {r.name: Entry(r, Stage.TRUSTED) for r in starters}
        self.replaced: list[Entry] = []

    def usable(self) -> dict[str, Entry]:
        return {n: e for n, e in self.entries.items() if e.stage is not Stage.RETIRED}

    def problem(self, r: Recipe, blocks: set[str]) -> str:
        """Why this recipe cannot be accepted, or '' when it can."""
        if r.name in blocks:
            return f"{r.name} is an action block and cannot be replaced"
        if not r.steps or not r.success:
            return "a skill needs steps and a success check"
        if any(c.op not in OPS for c in (*r.success, *r.needs, *r.stop)):
            return "unknown kind of condition"
        usable = self.usable()
        for step in r.steps:
            if step.verb not in blocks and (step.verb not in usable or step.verb == r.name):
                return f"unknown step: {step.verb}"

        def reaches(name: str) -> bool:
            entry = usable.get(name)
            return entry is not None and any(
                s.verb == r.name or reaches(s.verb) for s in entry.recipe.steps)
        return "the skill would call itself" if any(reaches(s.verb) for s in r.steps) else ""

    def add(self, r: Recipe) -> None:
        if self.mode is SelfModification.OFF:
            raise PermissionError("self-modification is off")
        if r.name in self.entries:
            self.replaced.append(self.entries[r.name])   # old versions are kept
        self.entries[r.name] = Entry(r)

    def note(self, name: str, worked: bool) -> str:
        """Count a result. Returns news when the skill changes its stage."""
        entry = self.entries[name]
        entry.outcomes.append(worked)
        if self.mode is SelfModification.OFF:
            return ""
        before, recent = entry.stage, entry.outcomes[-self.RETIRE_WINDOW:]
        if len(entry.outcomes) >= self.TRUST_AFTER and all(entry.outcomes[-self.TRUST_AFTER:]):
            entry.stage = Stage.TRUSTED
        elif len(recent) == self.RETIRE_WINDOW and sum(recent) < 2:
            entry.stage = Stage.RETIRED
        return "" if entry.stage is before else f"skill {name} is now {entry.stage.value}"

    def dump(self) -> str:
        def plain(entries):
            return [{"recipe": asdict(e.recipe), "stage": e.stage.value, "outcomes": e.outcomes}
                    for e in entries]
        return json.dumps({"skills": plain(self.entries.values()),
                           "replaced": plain(self.replaced)}, indent=1)

    def load(self, text: str) -> None:
        data = json.loads(text)
        made = {k: [Entry(Recipe.from_dict(d["recipe"]), Stage(d["stage"]), d["outcomes"])
                    for d in data[k]] for k in ("skills", "replaced")}
        self.entries = {e.recipe.name: e for e in made["skills"]}
        self.replaced = made["replaced"]


class RecipeRun:
    """Runs the steps in order. Sees only what the player sees, so that a recipe
    written by the AI cannot be used to look behind walls."""

    def __init__(self, recipe: Recipe, args: dict, world, start_step):
        self.recipe, self.args, self.world, self.start_step = recipe, args, world, start_step
        self.index, self.current, self.ticks = 0, None, 0
        self.needs_ticks = 100_000      # each step has its own limit
        # A check that is true before the first step cannot show that the steps did anything.
        view = world.for_mind()
        self.proves = not all(c.holds(view, args) for c in recipe.success)

    def poll(self) -> Result | None:
        view = self.world.for_mind()
        for c in self.recipe.stop:
            if c.holds(view, self.args):
                self.cancel()
                return Result(Status.FAILED, f"gave up: {fill(c.key, self.args)} {c.op} {c.value}")
        if self.index == len(self.recipe.steps):
            ok = all(c.holds(view, self.args) for c in self.recipe.success)
            if ok and not self.proves:
                return Result(Status.DONE, "but the success check was true before, so it proves nothing")
            return Result(Status.DONE) if ok else Result(
                Status.FAILED, "all steps ran, but the success check failed")
        step = self.recipe.steps[self.index]
        if self.current is None:
            command = Command(step.verb, {k: fill(v, self.args) for k, v in step.args.items()},
                              step.max_ticks)
            started, self.ticks = self.start_step(command), 0
            if isinstance(started, Result):     # this step belongs to the mind or the human
                return started
            if started is None:
                return Result(Status.FAILED, f"step {step.verb} is not possible now")
            self.current = started
        self.ticks += 1
        result = self.current.poll()
        if result is None:
            if self.ticks >= max(step.max_ticks, getattr(self.current, "needs_ticks", 0)):
                self.cancel()
                return Result(Status.FAILED, f"step {step.verb} took too long")
            return None
        if result.status is Status.INTERRUPTED:
            return result
        if result.status is not Status.DONE:
            return Result(Status.FAILED, f"step {step.verb}: {result.reason}")
        self.index, self.current = self.index + 1, None
        return None

    def cancel(self) -> None:
        if self.current is not None:
            self.current.cancel()
            self.current = None
