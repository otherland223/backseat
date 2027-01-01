"""One turn: look, remember, decide, maybe ask, act, record.

@relation(R-ASK-10, R-ASK-11, R-STEER-2, R-STEER-11, R-MIND-1, R-STEER-3, R-STEER-4, R-TELL-1, R-TELL-2, R-ASK-3, R-ASK-7, R-MEM-4, R-MEM-12, R-SKILL-4, R-SKILL-8, R-CHAR-1, R-CHAR-3, R-MIND-7, R-MIND-8, R-MIND-5, scope=file)
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field, replace
from typing import Callable, Protocol

from .body import Body
from .character import Character
from .gate import PRESETS, Decision, Gate, Level, seconds
from .goals import GoalChange, Goals
from .memory import Diary
from .ports import Command, Event, Memory, ModelError, Result, Status
from .primer import primer
from .progress import Progress
from .skills import Recipe, SelfModification
from .world import World


METHOD_SPACE = 800       # characters


@dataclass(frozen=True)
class Situation:
    """Everything the mind gets. There is no other way in."""
    seen: dict
    news: list[str]
    recent: list[str]            # the last events, the same for every memory
    memories: list[str]
    verbs: list[str]             # everything it can try in this game
    possible_now: list[Command]  # what makes sense at this moment
    me: dict                     # the hero's state, and how good the player is at what
    human_said: list[str]
    primer: str
    goals: list[dict] = field(default_factory=list)
    hint: str = ""               # something the player should notice about its own play
    notebook: dict | None = None # the space in each drawer, when the player writes its memory itself
    store: str = ""              # how its memory works, as the memory itself describes it
    method: str = ""             # advice on how to use the memory
    may_change_method: bool = False  # the player may rewrite this advice
    pictures: list[bytes] = field(default_factory=list)      # from encoders that give a picture
    numbers: dict[str, tuple] = field(default_factory=dict)  # from encoders that give numbers, by their name


class Mind(Protocol):
    def decide(self, situation: Situation) -> Decision: ...


class Human(Protocol):
    def ask(self, decision: Decision, patience: Callable[[], float | None]) -> int | str | None: ...
    # The index of an option, an answer in own words, -1 for "decide yourself", or None for no answer.
    # `decision.choice` is -1 when the AI is still thinking. `patience()` gives the seconds
    # that the human has, or None for no limit. It can change while the question is open.
    def approve(self, recipe: Recipe) -> bool: ...


class Thinking:
    """The mind at work while the human sees the question already."""

    def __init__(self, mind: Mind, situation: Situation, then: Callable[[Decision], None]):
        self.decision: Decision | None = None
        self.error: Exception | None = None

        def work():
            try:
                self.decision = mind.decide(situation)
                then(self.decision)
            except Exception as e:           # raised again by result(), where somebody can handle it
                self.error = e
        self._thread = threading.Thread(target=work, daemon=True)
        self._thread.start()

    def result(self) -> Decision:
        self._thread.join()
        if self.decision is None:
            raise self.error
        return self.decision


@dataclass
class Turn:
    """One decision on its way, with what must not get lost when it is thrown away."""
    decision: Decision
    seen: dict
    news: list[str]
    said: list[str]
    possible: list[Command]
    recalled: list[str]     # what the memory brought back for it
    asked: bool = False
    only_one: bool = False  # the game left no choice


class Session:
    MAINTAIN_EVERY = 50    # events between two calls of memory.maintain
    OWN = ("decision", "question", "result", "skill", "character", "goal", "note", "setting")   # not learned from the game
    MOST_NEWS = 40         # after a long time of watching, only the latest

    def __init__(self, world: World, body: Body, mind: Mind, human: Human, gate: Gate,
                 memory: Memory, diary: Diary, narrate: Callable[[str], None] = print,
                 on_tick: Callable[[], None] = lambda: None, game_notes: str = "",
                 character: Character | None = None, recent: int = 12, hints: bool = True,
                 notes_apart: bool = True, method: str = "", own_method: bool = False,
                 keep: Callable[[Situation], None] = lambda s: None):
        self.world, self.body, self.mind, self.human = world, body, mind, human
        self.gate, self.memory, self.diary = gate, memory, diary
        self.narrate, self.on_tick, self.silent = narrate, on_tick, False
        self.game_notes, self.recent, self.hints = game_notes, recent, hints
        self.method = method                        # advice on how to use the memory. The memory itself only describes
        self.own_method = own_method                # the player may rewrite this advice, and follows its own text from then on
        self.keep = keep                            # the recording gets all that the mind got
        self.notes_apart = notes_apart              # its own changes of notes do not fill the list of the last events
        self.writes = hasattr(memory, "check")      # the player writes this memory itself, and its goals are notes too
        self.character = character or Character()
        self.goals, self.progress = Goals(), Progress()
        self.paused = False
        self.answering = False                 # the human has the controls only to choose a line in the game
        self.on_controls: Callable[[str], None] = lambda who: None    # "human", "answer" or "ai"
        self._took = 0.0
        self.decisions = 0                     # carried out until now, with those of a run that goes on
        self.helped = False                    # the human took part, so the run is no fair test of the player
        self._waiting: Turn | None = None      # a question without an answer
        self.last_seen: dict = {}
        self._done: list[str] = []             # verbs that worked, in a row
        self._events = 0
        self._lock = threading.RLock()         # the human can speak while the mind thinks
        for e in diary.replay():               # what was known in the last session is still known
            self.decisions += e.kind == "decision"
            self.progress.observe(e)
            if e.kind == "goal":
                self.goals.restore(e.data)
            for key in e.data.get("seen", ()):
                world.learn(key)
            if e.kind not in self.OWN:
                world.learn(e.text)
        self.writing = False            # the human is writing to it, so it waits
        self._said: list[str] = []
        self._news: list[str] = []

    def say(self, text: str) -> None:
        """The human speaks or types. What the AI is doing ends, and it thinks again."""
        with self._lock:
            self._said.append(text)
            self.helped = True
            self._record(Event("human", text, "human"))
            self.world.learn(text)
            self.paused = False
            self.body.stop("the human said something")

    def stop(self) -> None:
        """Stop now, and do nothing until the human says something or calls go_on()."""
        self.paused = self.helped = True
        self.body.stop("stopped by the human")
        self._record(Event("human", "stop", "human"))

    def write(self, on: bool) -> None:
        """The human begins or ends to write in the game. Meanwhile the AI presses no key, and an open question stays open."""
        q = getattr(self.human, "question", None)
        self.writing = on
        if on and q:
            self.human.hold(q["number"])
        elif on and self.body.owner == "ai":
            self.body.stop("the human is writing")

    @property
    def waits_for_human(self) -> bool:
        return self.paused or self.writing or self._waiting is not None or self.body.owner != "ai"

    def take_over(self, answering: bool = False) -> None:
        """The human plays from now on. The AI lets go of all keys and only watches."""
        with self._lock:
            if self.body.owner == "human" and not (self.answering and not answering):
                return
            first = self.body.owner == "ai"
            self.answering, self.helped, self.paused = answering, True, False
            if first:
                self._took = time.monotonic()
                self.body.take_over()
            if not answering:
                self._record(Event("human", "took the controls and plays", "human"))
        self.on_controls("answer" if answering else "human")
        if first and hasattr(self.human, "wake"):
            self.human.wake()               # an open question is closed

    def hand_back(self, answer: str = "") -> None:
        """The AI plays again. `answer`: the line that the human chose in the game."""
        with self._lock:
            if self.body.owner == "ai":
                return
            seconds = round(time.monotonic() - self._took)
            long = f"{seconds // 60} minutes" if seconds >= 120 else f"{seconds} seconds"
            text = f"answered in the game: {answer}" if self.answering else f"gave the controls back after {long}"
            self._record(Event("human", text, "human"))
            self._news.append(f"The human {text}. " + ("" if self.answering else
                              "You were only watching. The hero can be somewhere else now, so look first."))
            self.answering = False
            self.on_controls("ai")          # before the AI acts, so that it does not use an old look
            self.body.hand_back()

    def go_on(self) -> None:
        self.hand_back()
        with self._lock:
            if self.paused:             # it has to hear this, or it believes that "stop" still counts
                self._said.append("go on")
                self._record(Event("human", "go on", "human"))
            self.paused = False

    def show(self) -> dict:
        """What the player knows and is, for a human to read. The same form for every memory."""
        with self._lock:
            pages = list(self.memory.show())
        pages.append(self.goals.show())
        pages.append({"title": "Its character", "about": "" if self.character.on else "Switched to neutral.",
                      "items": [{"text": f"{n}: {c['text']}", "note": f"strength {c['strength']}, because: {c['because']}"}
                                for n, c in self.character.show().items()]})
        pages.append({"title": "Its skills", "about": f"Changing its own skills: {self.body.book.mode.name.lower()}.",
                      "items": [{"text": f"{n}: {e.recipe.about}", "note": f"{e.stage.value}, worked {e.record()}"}
                                for n, e in self.body.book.entries.items()]})
        return {"memory": self.memory.name, "pages": pages}

    def set_goal(self, change: GoalChange, by: str = "human") -> str:
        """The human or the mind changes what the player wants."""
        with self._lock:
            self.helped |= by == "human"
            text, data = self.goals.change(change, human_spoke=by == "human")
            if text:
                self._record(Event("goal", text, by, data))
        return text

    def set_asking(self, preset: str | None = None, **waits) -> None:
        """The human changes how often it is asked, and how long an answer may take: wait=60, wait_big="always"."""
        if preset is not None and preset not in PRESETS:
            raise ValueError(f"unknown preset {preset}")
        waits = {k: seconds(waits[k]) for k in ("wait", "wait_big") if k in waits}
        with self._lock:
            self.gate.preset = preset or self.gate.preset
            for name, value in waits.items():
                setattr(self.gate, name, value)
            g = self.gate
            how = [f"{x:g} s" if x else "always" for x in (g.wait, g.wait_big)]
            self.diary.add(Event("setting", f"asks: {g.preset}, waits: {how[0]}, in big decisions: {how[1]}", "human"))

    def close(self) -> None:
        self.memory.maintain("end")

    def _record(self, event: Event) -> None:
        with self._lock:
            self.diary.add(event)
            self.progress.observe(event)
            if event.kind != "goal":         # a change of the memory must not change what the player wants
                self.memory.observe(event)
            self._events += 1
            if self._events % self.MAINTAIN_EVERY == 0:
                self.memory.maintain("events")

    def _listen(self) -> None:
        for event in self.world.events():
            if event.kind == "quest" and not self.writes:        # the log shows old entries again and again
                with self._lock:
                    text, data = self.goals.from_log(event.data["quest"], event.data["state"], event.data.get("text", ""))
                    if not text:
                        continue
                    self._record(Event("goal", text, "game", data))
            self._news.append(event.text)
            self._record(event)

    def _tell(self, text: str) -> None:
        if not self.silent:
            self.narrate(text)

    def _me(self, seen: dict) -> dict:
        """Two different selves: the hero in the game, and the player who controls the hero."""
        return {"character": self.character.show(),
                "hero": {k.removeprefix("hero."): v for k, v in seen.items()
                         if k.startswith("hero.")},
                "skills": {n: {"stage": e.stage.value, "worked": e.record(), "about": e.recipe.about}
                           for n, e in self.body.book.entries.items()}}

    def _approved(self, recipe: Recipe) -> bool:
        self.helped = True
        return self.human.approve(recipe)

    def _learn(self, recipe: Recipe) -> None:
        book = self.body.book
        problem = book.problem(recipe, self.body.block_verbs())
        if book.mode is SelfModification.OFF:
            problem = "self-modification is off"
        elif not problem and book.mode is SelfModification.APPROVE and not self._approved(recipe):
            problem = "the human said no"
        if not problem:
            book.add(recipe)
        text = f"new skill {recipe.name}: {problem or 'accepted, now trying it'}"
        self._news.append(text)
        self._record(Event("skill", text, "ai"))
        self._tell(text)

    def _note_changes(self, seen: dict) -> None:
        """While the human plays there are no decisions, so changes tell what happened.
        Only simple values: positions change all the time and say little."""
        for key, new in seen.items():
            old = self.last_seen.get(key)
            if old is not None and old != new and isinstance(new, (bool, int, str)):
                text = f"{key}: {old} -> {new}"
                self._news.append(text)
                self._record(Event("change", text))

    def _rewrite(self, method: str) -> None:
        """The player changes how it takes notes. The text is kept word for word, so that one can read how its way developed."""
        method = " ".join(method.split())
        if method == self.method:
            return
        if len(method) > METHOD_SPACE:
            self._news.append(f"your method holds at most {METHOD_SPACE} characters, so it was not changed")
            return
        self._record(Event("method", f"changed how it takes notes: {method}", "ai", {"text": method, "before": self.method}))
        self.method = method
        self._tell(f"From now on I take notes like this: {method}")

    def _hint(self) -> str:
        """It is getting nowhere. Or: the same steps twice in a row, and no skill for them yet."""
        if not self.hints:
            return ""
        if self.progress.lost:
            return self.progress.hint()
        if self.body.book.mode is SelfModification.OFF:
            return ""
        for n in range(5, 1, -1):
            steps = self._done[-n:]
            if len(self._done) >= 2 * n and steps == self._done[-2 * n:-n] and len(set(steps)) > 1:
                known = [[s.verb for s in e.recipe.steps] for e in self.body.book.usable().values()]
                return "" if steps in known else (
                    f"You did these steps twice in a row: {', '.join(steps)}. "
                    "Propose them as new_skill, then one decision is enough.")
        return ""

    def _look(self) -> tuple[Turn, Situation | None]:
        """What the mind gets for the next decision. No situation: there is nothing to think about."""
        with self._lock:
            news, said = self._news[-self.MOST_NEWS:], self._said
            self._news, self._said = [], []
        seen, possible = self.world.for_mind().as_dict(), self.body.possible_now()
        query = " ".join([*news, *said, *(k.replace(".", " ") for k in seen)])
        apart = ("note", "method") if self.writes and self.notes_apart else ()
        recent, memories = self.diary.recent(self.recent, apart), self.memory.recall(query)
        if not self.character.on:     # neutral also means: not reminded of old values
            recent, memories = ([x for x in lines if "/character] " not in x]
                                for lines in (recent, memories))
        turn = Turn(None, seen, news, said, possible, memories)
        if len(possible) == 1 and not said and self.body.category(possible[0].verb):
            # One line in a dialogue is no decision, so nobody has to think about it.
            turn.decision = Decision("routine", (possible[0],), why="there is only one answer", reversible=True)
            turn.only_one = True
            return turn, None
        shown = self.world.shown()
        situation = Situation(
            seen, news, recent, memories, self.body.verbs(), possible, self._me(seen), said,
            primer(self.game_notes, self.character.primer()), self._wishes(), self._hint(),
            self.memory.room() if self.writes else None, self.memory.describe() if self.writes else "",
            self.method if self.writes else "", self.writes and self.own_method, [o.picture for o in shown if o.picture],
            {o.by: o.numbers for o in shown if o.numbers})
        self.keep(situation)
        return turn, situation

    def _wishes(self) -> list[dict]:
        """With a notebook the player notes its own goals. Only what the human wants stands beside it, and it cannot delete this."""
        return [g for g in self.goals.for_mind() if not self.writes or g["from"] == "human" and g["state"] == "open"]

    def _think(self, turn: Turn, situation: Situation) -> None:
        try:
            turn.decision = self.mind.decide(situation)
        except Exception:
            self._put_back(turn)
            raise

    def _known_question(self, t: Turn) -> Decision | None:
        """The game offers a choice that is the human's for sure, so it can be asked before the mind has thought."""
        offers = tuple(c for c in t.possible if self.body.category(c.verb))      # for example the lines of a conversation
        if t.said or len(offers) < 2 or len({c.verb for c in offers}) != 1:
            return None
        d = Decision(self.body.category(offers[0].verb), offers, choice=-1)
        return d if self.gate.level(d) >= Level.ASK else None

    def _ask_at_once(self, t: Turn, first: Decision, situation: Situation) -> int | str | None:
        """The human sees the choice while the mind still thinks. Whoever is ready first counts."""
        thinking = Thinking(self.mind, situation, getattr(self.human, "opinion", lambda d: None))

        def patience():
            d = thinking.decision or first
            return self.gate.patience(d, self.gate.level(d, first.category))
        t.decision, stops = first, self.body.stops
        answer = self.human.ask(first, patience)
        if isinstance(answer, str) or self.body.stops != stops:
            return answer                    # the decision is thrown away, so nobody waits for the mind
        chosen = None if answer is None or answer < 0 else first.options[answer]
        if chosen is not None and thinking.decision is None:
            with self._lock:                 # the mind did not finish, so it hears the news with the next decision
                self._news = t.news + self._news
            t.decision = replace(first, why="the human chose before the AI had finished thinking")
            return answer
        try:
            t.decision = thinking.result()
        except Exception:
            self._put_back(t)
            raise
        self._accept(t)
        if chosen is None:
            return answer
        if chosen not in t.decision.options:
            t.decision = replace(t.decision, options=(*t.decision.options, chosen))
        return t.decision.options.index(chosen)

    def _put_back(self, t: Turn) -> None:
        """The decision is thrown away, so the next one has to hear the same things again."""
        with self._lock:
            self._waiting = None
            self._news, self._said = t.news + self._news, t.said + self._said

    def _accept(self, t: Turn) -> None:
        """What comes with a new decision, whether it is carried out or not."""
        d = t.decision
        if d.thought:
            self._tell(d.thought)
        if d.new_skill is not None:
            self._learn(d.new_skill)
        if d.character is not None:
            changed = self.character.apply(d.character, human_spoke=bool(t.said))
            if changed:
                self._record(Event("character", changed, "ai"))
                self._tell(f"My character: {changed}")
        for change in d.notes if self.writes else ():
            text, data = self.memory.check(change)
            if data:
                self._record(Event("note", text, "ai", data))
                self._tell(f"In my notebook: {text}")
            elif text:
                self._news.append(f"notebook: {text}")
        if d.method and self.writes and self.own_method:
            self._rewrite(d.method)
        for change in d.goals if not self.writes else ():
            # What the human said a moment ago can be behind it
            text = self.set_goal(change, by="human" if t.said and change.source == "human" else "ai")
            if text:
                self._tell(text[0].upper() + text[1:])
        # Where the game offers a choice, the human sees all of it, in the order of the game.
        command = d.options[d.choice]
        if self.body.category(command.verb):
            offers = self.body.offers(command.verb)
            if command in offers:
                others = [o for o in d.options if o.verb != command.verb]
                t.decision = replace(d, options=(*offers, *others), choice=offers.index(command))

    def _log(self, kind: str, t: Turn, choice: int, level: Level, by: str) -> None:
        d, c = t.decision, t.decision.options[choice]
        self._record(Event(kind, f"{c.verb} {c.args}: {d.why}", by, {
            "category": d.category, "level": level.name, "by": by, "choice": choice,
            "ai_choice": d.choice, "options": [[o.verb, o.args] for o in d.options],
            "reversible": d.reversible, "unsure": d.unsure, "thought": d.thought, "seen": t.seen,
            "recalled": t.recalled, "for_goal": g.text if (g := self.goals.all.get(d.for_goal)) else ""}))

    def turn(self) -> Result:
        since = self.body.stops
        self.helped |= self.body.owner != "ai"
        self._listen()
        now = self.world.for_mind().as_dict()
        if self.body.owner != "ai":
            self._note_changes(now)      # it still watches while the human plays
        self.last_seen = now
        if self.body.owner != "ai":
            return Result(Status.INTERRUPTED, "human has the controls")
        if self.paused or self.writing:
            return Result(Status.INTERRUPTED, "stopped by the human" if self.paused else "the human is writing")

        t, answer, asked = self._waiting, None, False
        if t is not None:
            possible = self.body.possible_now()
            if self._said or any(o in t.possible and o not in possible for o in t.decision.options):
                self._put_back(t)        # new words, or the moment has passed
                t = None
        if t is None:
            t, situation = self._look()
            if situation and (first := self._known_question(t)):
                answer, asked = self._ask_at_once(t, first, situation), True
                if isinstance(answer, str):
                    self.say(answer)
            elif situation:
                self._think(t, situation)
            if self.body.stops != since:
                self._put_back(t)
                return Result(Status.INTERRUPTED, self.body.stop_reason)
            if not asked:
                self._accept(t)

        d = t.decision
        choice, by = d.choice, "ai"
        level = Level.DO if t.only_one else self.gate.level(d, self.body.category(d.options[choice].verb))
        if self.gate.preset != "watch" and not t.only_one and self.hints and self.progress.should_ask():
            level = max(level, Level.ASK)
            d = t.decision = replace(d, why=f"It is getting nowhere: nothing new for {self.progress.since} decisions. {d.why}")
        if level is Level.ANNOUNCE:
            self._tell(f"Next: {d.options[choice].verb}. {d.why}")
        if level >= Level.ASK or asked:
            def patience():
                return self.gate.patience(d, level)
            if not asked:
                answer = self.human.ask(d, patience)
            if isinstance(answer, str):
                self.say(answer)
            if self.body.stops != since:
                self._put_back(t)
                return Result(Status.INTERRUPTED, self.body.stop_reason)
            if answer is not None and 0 <= answer < len(d.options):
                choice, by, self.helped = answer, "human", True
            elif answer is None and patience() is None:
                if not t.asked:
                    self._log("question", t, choice, level, "ai")
                t.asked, self._waiting = True, t
                return Result(Status.INTERRUPTED, "waiting for the human")
        self._waiting = None
        command = d.options[choice]
        self._log("decision", t, choice, level, by)
        self.decisions += 1
        try:
            result = self.body.run(command, self.on_tick, since)
        except ModelError as e:          # the player has to know that its action broke off
            self._finish(command, Result(Status.FAILED, "broke off, because a look at the game gave no answer"))
            raise e
        self._listen()
        self._finish(command, result)
        return result

    def _finish(self, command: Command, result: Result) -> None:
        self._done = [*self._done, command.verb][-10:] if result.status is Status.DONE else []
        text = f"{command.verb} {result.status.value} {result.reason}".strip()
        self._news.append(text)
        self._record(Event("result", text))
        self._tell(text)
        for text in self.body.news:
            self._news.append(text)
            self._record(Event("skill", text, "ai"))
            self._tell(text)
        self.body.news.clear()
