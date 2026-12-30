import json
import dataclasses
import pathlib

import pytest
from fakegame import Game, engine_adapter, screen_adapter

from backseat.body import Body
from backseat.gate import PRESETS, Decision, Gate, Level
from backseat.memory import Diary, DiarySearch, NoMemory
from backseat.ports import Command, Fact, Status
from backseat.session import Session
from backseat.world import World

ROOT = pathlib.Path(__file__).parents[1]


class ScriptedMind:
    """Stands in for the language model. Uses only what a Situation contains."""
    def __init__(self):
        self.saw = []

    def decide(self, s):
        self.saw.append(s)
        if "dialogue.choices" in s.seen:
            n = len(s.seen["dialogue.choices"])
            return Decision("moral", tuple(Command("choose", {"index": i}) for i in range(n)),
                            choice=1, why="wolves are dangerous")
        hx, hy = s.seen["hero.pos"]
        fx, fy = s.seen["npc.farmer.pos"]
        if max(abs(hx - fx), abs(hy - fy)) <= 1:
            return Decision("routine", (Command("talk"),))
        return Decision("routine", (Command("go_to", {"target": "farmer"}),))


class ScriptedHuman:
    def __init__(self, answer=None):
        self.answer, self.asked = answer, []

    def ask(self, decision, patience):
        self.asked.append((decision, patience()))
        return self.answer

    def approve(self, recipe):
        return False


def make(adapter, answer=0, preset="coop", memory=None, **kw):
    game = Game()
    sensors, device, skills = adapter(game)
    world = World(sensors)
    said = []
    s = Session(world, Body(skills, device, world), ScriptedMind(), ScriptedHuman(answer),
                Gate(preset), memory or DiarySearch(), Diary(), said.append, **kw)
    return game, s, said


ADAPTERS = pytest.mark.parametrize("adapter", [engine_adapter, screen_adapter])


@ADAPTERS
def test_same_mind_plays_through_either_adapter(adapter):
    """@relation(R-SEE-1, R-MIND-1, R-MIND-2, R-ASK-1, R-BODY-1, scope=function)"""
    game, s, _ = make(adapter)
    assert [s.turn().status for _ in range(3)] == [Status.DONE] * 3
    assert game.quest == "I will help"          # the human overruled the AI
    assert len(s.human.asked) == 1              # walking and talking were not asked


@ADAPTERS
def test_mind_never_learns_of_hidden_npc(adapter):
    """@relation(R-SEE-2, scope=function)"""
    _, s, _ = make(adapter)
    for _ in range(3):
        s.turn()
    assert not any("bandit" in str(x) for x in s.mind.saw)
    assert not any("bandit" in e.text for e in s.diary.replay())


def test_skills_may_use_hidden_facts_and_unlabelled_facts_stay_hidden():
    """@relation(R-SEE-2, scope=function)"""
    world = World(engine_adapter(Game())[0])
    assert world.for_skills().get("npc.bandit.pos") == (9, 9)
    assert world.for_mind().get("npc.bandit.pos") is None

    class Careless:
        name = "ram"
        def read(self): return [Fact("secret", 1, "ram")]
        def events(self): return []
    assert World([Careless()]).for_mind().get("secret") is None


def test_falls_back_to_second_skill_for_the_same_verb():
    """@relation(R-BODY-1, scope=function)"""
    game = Game()
    sensors, _, engine = engine_adapter(game)
    _, keys, sight = screen_adapter(game)
    engine[0].ready = lambda c, w: False
    result = Body(engine + sight, keys, World(sensors)).run(Command("go_to", {"target": "farmer"}))
    assert result.status is Status.DONE and keys.pressed


def test_takeover_stops_mid_walk_and_needs_explicit_hand_back():
    """@relation(R-STEER-1, R-STEER-2, scope=function)"""
    game, s, _ = make(screen_adapter)
    ticks = []
    def tick():
        ticks.append(1)
        if len(ticks) == 2:
            s.body.take_over()
    s.on_tick = tick
    assert s.turn().status is Status.INTERRUPTED
    where = game.hero
    assert s.turn().status is Status.INTERRUPTED and game.hero == where
    assert s.body.device.released >= 1
    s.body.hand_back()
    s.on_tick = lambda: None
    assert s.turn().status is Status.DONE


def test_ai_watches_and_remembers_while_the_human_plays():
    """@relation(R-STEER-3, scope=function)"""
    game, s, _ = make(engine_adapter)
    s.body.take_over()
    game.hero = (3, 1)
    game.talk()
    s.turn()
    assert any("sheep" in m for m in s.memory.recall("sheep"))


def test_no_answer_waits_on_moral_choice():
    """@relation(R-ASK-3, scope=function)"""
    game, s, _ = make(engine_adapter, answer=None)
    for _ in range(3):
        result = s.turn()
    assert result.reason == "waiting for the human" and game.quest is None


def test_watch_mode_never_asks():
    """@relation(R-ASK-1, scope=function)"""
    game, s, _ = make(engine_adapter, preset="watch")
    for _ in range(3):
        s.turn()
    assert not s.human.asked and game.quest == "Not my problem"


def test_silent_mode_hides_narration_but_still_asks():
    """@relation(R-TELL-2, scope=function)"""
    _, s, said = make(engine_adapter)
    s.silent = True
    for _ in range(3):
        s.turn()
    assert not said and s.human.asked


def test_gate_rules():
    """@relation(R-ASK-1, R-ASK-2, scope=function)"""
    two = (Command("a"), Command("b"))
    assert Gate().level(Decision("economy", two)) is Level.ANNOUNCE
    assert Gate().level(Decision("economy", two, reversible=False)) is Level.ASK
    assert Gate().level(Decision("typo", two)) is Level.WAIT
    assert Gate(overrides={"moral": Level.DO}).level(Decision("moral", two)) is Level.DO
    for low, high in zip(list(PRESETS), list(PRESETS)[1:]):
        assert all(PRESETS[low][c] <= PRESETS[high][c] for c in PRESETS[low])


def test_human_words_reach_the_next_decision():
    """@relation(R-STEER-4, scope=function)"""
    _, s, _ = make(engine_adapter)
    s.say("be kind to the farmer")
    s.turn()
    assert s.mind.saw[0].human_said == ["be kind to the farmer"]


def test_memories_are_swappable_and_replayable():
    """@relation(R-MEM-1, R-MEM-2, R-MEM-3, R-MEM-8, scope=function)"""
    _, s, _ = make(engine_adapter)
    for _ in range(3):
        s.turn()
    fresh, none = DiarySearch(), NoMemory()
    for e in s.diary.replay():
        fresh.observe(e); none.observe(e)
    assert fresh.recall("sheep") == s.memory.recall("sheep") != []
    assert none.recall("sheep") == []
    for memory in (fresh, none):                         # each can show itself in the same form
        for page in memory.show():
            assert page["title"] and all(isinstance(x, str) or x["text"] for x in page["items"])
    assert "sheep" in json.dumps(fresh.show()) and none.show() == []
    shown = s.show()
    assert shown["memory"] == "diary-search" and [p["title"] for p in shown["pages"]][-2:] == ["Its character", "Its skills"]
    assert all("recalled" in e.data for e in s.diary.replay() if e.kind == "decision")
    copy = DiarySearch()
    copy.restore(fresh.snapshot())
    assert copy.recall("sheep") == fresh.recall("sheep")


def test_timeout_and_unknown_verb():
    """@relation(R-BODY-3, scope=function)"""
    game = Game()
    sensors, device, skills = engine_adapter(game)
    body = Body(skills, device, World(sensors))
    assert body.run(Command("go_to", {"target": "farmer"}, max_ticks=2)).status is Status.TIMEOUT
    assert body.run(Command("fly")).status is Status.UNSUPPORTED


def test_thought_and_start_text_arrive():
    """@relation(R-TELL-1, R-MIND-3, scope=function)"""
    _, s, said = make(engine_adapter, game_notes="Press E to talk")
    decide = s.mind.decide
    s.mind.decide = lambda x: dataclasses.replace(decide(x), thought="I walk to the farmer")
    s.turn()
    assert said == ["I walk to the farmer", "go_to done"]
    assert "Press E to talk" in s.mind.saw[0].primer


def test_core_knows_no_game():
    """@relation(R-GAME-1, scope=function)"""
    files = [f for f in (ROOT / "src/backseat").rglob("*") if f.suffix in (".py", ".html")]
    assert {"walk.py", "server.py", "index.html"} <= {f.name for f in files}
    text = "".join(f.read_text() for f in files).lower()
    for word in ("rupert", "archolos", "gothic", "fakegame", "village"):
        assert word not in text


def one_answer(monkeypatch, preset="director"):
    """In front of a person who leaves the hero only one line, and nothing else is possible."""
    import fakegame
    game, s, _ = make(engine_adapter, preset=preset)
    while "dialogue.choices" not in s.world.for_mind().as_dict():
        s.turn()
    monkeypatch.setattr(fakegame, "CHOICES", fakegame.CHOICES[:1])
    only = [c for c in s.body.possible_now() if c.verb == "choose"]
    monkeypatch.setattr(s.body, "possible_now", lambda: only)
    thought = []
    monkeypatch.setattr(s.mind, "decide", lambda situation: thought.append(situation) or Decision("routine", (only[0],)))
    return game, s, only, thought


def test_one_answer_is_no_decision(monkeypatch):
    """@relation(R-MIND-7, scope=function)"""
    game, s, only, thought = one_answer(monkeypatch)
    asked = len(s.human.asked)
    assert len(only) == 1 and s.turn().status is Status.DONE
    assert thought == [] and len(s.human.asked) == asked and game.quest


def test_words_of_the_human_are_heard_also_with_one_answer(monkeypatch):
    """@relation(R-MIND-7, R-STEER-4, scope=function)"""
    _, s, _, thought = one_answer(monkeypatch)
    s.say("wait a moment")
    s.turn()
    assert thought[0].human_said == ["wait a moment"]
