"""The player notices when it is getting nowhere, and can go back to where the story went on."""
import pathlib
import sys

from backseat.gate import Level
from backseat.ports import Event
from backseat.progress import LONG, VERY_LONG, Progress

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "games" / "archolos"))


def walk(p, n, where="cliff"):
    for _ in range(n):
        p.observe(Event("decision", f"go_to {{'target': '{where}'}}: it is close and costs little", "ai"))
        p.observe(Event("result", "go_to done the hero is at the point", "game"))


def test_only_new_things_are_progress():
    """@relation(R-MIND-8, scope=function)"""
    p = Progress()
    walk(p, LONG - 1)
    assert not p.lost and p.hint() == ""
    p.observe(Event("dialogue", "Fabio: Follow me.", "screen"))
    walk(p, LONG - 1)
    assert not p.lost
    p.observe(Event("dialogue", "Fabio: Follow me.", "screen"))        # the same words again
    p.observe(Event("goal", "new goal: find the way out", "ai"))       # what it wants is not what happened
    p.observe(Event("result", "interact failed stood at it 3 times", "game"))
    walk(p, 1)
    assert p.lost and "Fabio: Follow me." in p.hint() and "go_to 'cliff' (10 times)" in p.hint()
    p.observe(Event("result", "interact done used chest, look what changed", "game"))
    assert not p.lost


def test_the_human_starts_the_count_again():
    """@relation(R-MIND-8, scope=function)"""
    p = Progress()
    walk(p, VERY_LONG)
    assert p.should_ask() and not p.should_ask()        # only once
    p.observe(Event("human", "stop", "human"))
    assert p.lost
    p.observe(Event("human", "look behind the rocks", "human"))
    assert not p.lost


def test_the_mind_hears_it_and_the_human_is_asked():
    """@relation(R-MIND-8, scope=function)"""
    from fakegame import engine_adapter
    from test_core import make
    for preset, asks in (("watch", False), ("highlights", True)):
        _, s, _ = make(engine_adapter, preset=preset)
        s.progress.since = VERY_LONG
        s.turn()
        assert "getting nowhere" in s.mind.saw[-1].hint
        made = [e for e in s.diary.replay() if e.kind == "decision"][-1]
        assert (made.data["level"] == Level.ASK.name) == asks


def test_the_good_save_is_not_the_one_in_the_sea(tmp_path, monkeypatch):
    """@relation(R-MIND-8, scope=function)"""
    import saves
    monkeypatch.setattr(saves, "SAVES", tmp_path / "game")
    monkeypatch.setattr(saves, "ROOT", tmp_path)
    quick, p = tmp_path / "game" / "quicksave", Progress()
    quick.mkdir(parents=True)
    good = saves.GoodSave(tmp_path / "run", p)
    (tmp_path / "run").mkdir()
    (quick / "world.sav").write_text("shore")
    good.saved()
    walk(p, LONG)
    (quick / "world.sav").write_text("sea")
    good.saved()
    assert good.is_lost()
    good.bring_back()
    assert (quick / "world.sav").read_text() == "shore" and not good.is_lost()
    assert [f.read_text() for f in (tmp_path / "runs" / "saves").rglob("world.sav")] == ["sea"]      # nothing is lost


def test_the_program_saves_and_not_the_mind():
    """@relation(R-BODY-10, scope=function)"""
    from saves import AutoSave
    p, count, safe = Progress(), [], [True]
    auto = AutoSave(p, lambda: count.append(1), lambda: safe[0])
    assert [auto.after_decision() for _ in range(7)] == [False] * 5 + [True, False]
    p.observe(Event("dialogue", "Fabio: Follow me.", "screen"))
    safe[0] = False                                 # for example in a conversation, or under water
    assert not auto.after_decision()
    safe[0] = True
    assert auto.after_decision() and len(count) == 2


def test_a_save_in_the_middle_of_a_danger_is_left(tmp_path, monkeypatch):
    """@relation(R-BODY-10, scope=function)"""
    import saves
    monkeypatch.setattr(saves, "SAVES", tmp_path / "game")
    quick = tmp_path / "game" / "quicksave"
    quick.mkdir(parents=True)
    (tmp_path / "run").mkdir()
    before = saves.SaveBefore(tmp_path / "run")
    assert not before.bring_back()                  # there is none yet
    (quick / "world.sav").write_text("calm")
    before.keep()
    (quick / "world.sav").write_text("in the jaws of an animal")
    assert before.bring_back() and (quick / "world.sav").read_text() == "calm"
    assert not before.bring_back()                  # once, then it is for the player to decide
