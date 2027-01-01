"""Carries out commands, and makes sure that only one player holds the controls.

@relation(R-BODY-1, R-BODY-2, R-BODY-3, R-STEER-1, R-STEER-2, R-STEER-4, scope=file)
"""
from __future__ import annotations

import difflib

from .ports import Command, InputDevice, Result, Skill, SkillRun, Status
from .skills import RecipeRun, SkillBook
from .world import World


def free(value) -> bool:
    """An offered value in angle brackets, like "<what you look for>", stands for the player's own words."""
    return isinstance(value, str) and value.startswith("<") and value.endswith(">")


def fits(offer: Command, command: Command) -> bool:
    """Is this command one of the offered ones? Free words have to be said, and not left as they were offered."""
    return offer.verb == command.verb and offer.args.keys() == command.args.keys() and all(
        (isinstance(mine, str) and bool(mine.strip()) and not free(mine)) if free(offer.args[k]) else mine == offer.args[k]
        for k, mine in command.args.items())


def nearest(command: Command, possible: list[Command], enough: float = 0.6) -> Command | None:
    """The possible command that is meant, when the player named its target a little differently: other words in
    another order, or only the name. None when no one is clearly the nearest."""
    def score(c: Command) -> float:
        if c.verb != command.verb or c.args.keys() != command.args.keys() or not c.args:
            return 0.0
        fixed = {k: mine for k, mine in command.args.items() if not free(c.args[k])}
        if not fixed or any(free(mine) for mine in command.args.values()):
            return 0.0
        total = 0.0
        for k, mine in fixed.items():
            a, b = str(mine).lower(), str(c.args[k]).lower()
            head = a.split(",")[0].strip() == b.split(",")[0].strip() and len(a.split(",")[0].strip()) >= 3
            total += 1.0 if a == b else max(0.9 if head else 0.0, difflib.SequenceMatcher(None, a, b).ratio())
        return total / len(fixed)
    best = sorted(possible, key=score, reverse=True)[:2]
    if not best or score(best[0]) < enough or (len(best) > 1 and score(best[1]) >= score(best[0])):
        return None
    said = {k: command.args[k] for k, v in best[0].args.items() if free(v)}
    return Command(best[0].verb, {**best[0].args, **said}) if said else best[0]


class Body:
    def __init__(self, blocks: list[Skill], device: InputDevice, world: World,
                 book: SkillBook | None = None):
        self.blocks, self.device, self.world = blocks, device, world
        self.book = book or SkillBook()
        self.owner = "ai"
        self.news: list[str] = []
        self.stops, self.stop_reason = 0, ""   # counted, so that no stop can be lost

    def block_verbs(self) -> set[str]:
        return {b.verb for b in self.blocks}

    def verbs(self) -> list[str]:
        """Everything this player can try in this game."""
        return sorted(self.block_verbs() | set(self.book.usable()))

    def category(self, verb: str) -> str | None:
        """The least important category that this block may be treated as, if it has one."""
        return next((b.category for b in self.blocks
                     if b.verb == verb and getattr(b, "category", None)), None)

    def offers(self, verb: str, view=None) -> list[Command]:
        view, found = view or self.world.for_mind(), []
        for b in self.blocks:
            if b.verb == verb:
                found += [c for c in b.offers(view) if c not in found]
        return found

    def possible_now(self) -> list[Command]:
        """Concrete commands that make sense at this moment, from visible facts only."""
        view, found = self.world.for_mind(), []

        def offers(verb: str) -> list[Command]:
            return self.offers(verb, view)
        for verb in sorted(self.block_verbs()):
            found += [c for c in offers(verb) if c not in found]
        for name, entry in sorted(self.book.usable().items()):
            r = entry.recipe
            options = [{}]
            if r.params:
                seen = [c.args for step in r.steps for c in offers(step.verb)]
                options = [{p: a[p] for p in r.params} for a in seen if all(p in a for p in r.params)]
            for args in options:
                command = Command(name, args)
                if command not in found and all(c.holds(view, args) for c in r.needs):
                    found.append(command)
        return found

    def take_over(self) -> None:
        self.stop("human took the controls")
        self.owner = "human"

    def hand_back(self) -> None:
        self.owner = "ai"

    def stop(self, reason: str = "human said stop") -> None:
        self.stops, self.stop_reason = self.stops + 1, reason
        if self.owner == "ai":        # never let go of keys that the human holds
            self.device.release_all()

    def _known(self, command: Command) -> bool:
        """Only things that the player has seen or heard of can be named. Whether an unknown
        name exists in the game stays a secret: both get the same answer."""
        view = self.world.for_mind()
        names = [v for v in command.args.values() if isinstance(v, str)]
        return all(map(self.world.knows, names)) or any(
            fits(c, command) for c in self.offers(command.verb, view))

    def _start_step(self, command: Command) -> SkillRun | Result | None:
        if self.category(command.verb):
            return Result(Status.INTERRUPTED, f"{command.verb} needs its own decision")
        return self._start(command)

    def _start(self, command: Command) -> SkillRun | None:
        if not self._known(command):
            return None
        view = self.world.for_skills()
        for block in self.blocks:
            if block.verb == command.verb and block.ready(command, view):
                return block.start(command, view)
        entry = self.book.usable().get(command.verb)
        if entry is None or set(entry.recipe.params) - set(command.args):
            return None
        seen = self.world.for_mind()
        if not all(c.holds(seen, command.args) for c in entry.recipe.needs):
            return None
        return RecipeRun(entry.recipe, command.args, self.world, self._start_step)

    def run(self, command: Command, on_tick=lambda: None, since: int | None = None) -> Result:
        """`since`: the value of `stops` when the decision began. A later stop counts for it."""
        since = self.stops if since is None else since
        if self.owner != "ai":
            return Result(Status.INTERRUPTED, "human has the controls")
        if self.stops != since:
            return Result(Status.INTERRUPTED, self.stop_reason)
        run, meant = self._start(command), None
        if run is None and (meant := nearest(command, self.possible_now())) is not None:
            run = self._start(meant)                       # the same thing, named a little differently
        if run is None:
            can = ", ".join(sorted({c.verb for c in self.possible_now()})) or "nothing"
            same = [" ".join(map(str, c.args.values())) for c in self.possible_now() if c.verb == command.verb and c.args]
            return Result(Status.UNSUPPORTED, f"{command.verb} is not possible now, or you do not know its target. Possible now: {can}"
                          + (f". {command.verb} is possible with: " + " | ".join(same[:12]) if same else ""))
        result = self._finish(run, meant or command, on_tick, since)
        if meant is not None:
            result = Result(result.status, f"(taken as {' '.join(map(str, meant.args.values()))}) {result.reason}")
        # An interruption says nothing about the skill, so it is not counted.
        # A success that the check cannot show is not counted either.
        if isinstance(run, RecipeRun) and result.status is not Status.INTERRUPTED \
                and (run.proves or result.status is not Status.DONE):
            news = self.book.note(command.verb, result.status is Status.DONE)
            if news:
                self.news.append(news)
        return result

    def _finish(self, run: SkillRun, command: Command, on_tick, since: int) -> Result:
        # A block can know that it needs longer, for example for a long conversation.
        limit = max(command.max_ticks, getattr(run, "needs_ticks", 0))
        try:
            for _ in range(limit):
                on_tick()
                if self.stops != since:
                    run.cancel()
                    self.device.release_all()
                    return Result(Status.INTERRUPTED, self.stop_reason)
                result = run.poll()
                if result is not None:
                    return result
        except BaseException:             # no key may stay down
            run.cancel()
            self.device.release_all()
            raise
        run.cancel()
        self.device.release_all()
        return Result(Status.TIMEOUT, f"not finished after {limit} ticks")
