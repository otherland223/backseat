"""What the player wants, over a long time."""
import dataclasses

from fakegame import engine_adapter
from test_claude_mind import BASE
from test_core import make

from backseat.claude_mind import parse
from backseat.goals import MOST_OPEN, GoalChange, Goals
from backseat.memory import Diary
from backseat.ports import Access, Event
from backseat.watch.server import events


def wants(s, *changes, for_goal=0):
    decide = s.mind.decide
    s.mind.decide = lambda x: dataclasses.replace(decide(x), goals=changes, for_goal=for_goal)


def test_goals_survive_a_restart(tmp_path):
    """@relation(R-MIND-5, scope=function)"""
    path = str(tmp_path / "diary.sqlite")
    _, s, said = make(engine_adapter, preset="watch")
    s.diary = Diary(path)
    wants(s, GoalChange(0, "Find out who killed the sheep", source="person", why="the farmer asked"), for_goal=1)
    s.turn()
    assert "New goal: Find out who killed the sheep" in said
    _, again, _ = make(engine_adapter, preset="watch")
    again = type(s)(again.world, again.body, again.mind, None, again.gate, again.memory, Diary(path), lambda t: None)
    assert again.goals.all == s.goals.all and again.decisions == 1
    again.turn()
    assert again.mind.saw[-1].goals == [{"id": 1, "text": "Find out who killed the sheep", "state": "open", "from": "person"}]
    assert "sheep" in str(again.show()["pages"])                 # the human can read them
    assert [e["for_goal"] for e in events(tmp_path) if e["kind"] == "decision"] == ["Find out who killed the sheep", ""]


def test_goals_are_no_part_of_the_memory():
    """@relation(R-MIND-5, scope=function)"""
    _, s, _ = make(engine_adapter, preset="watch")
    wants(s, GoalChange(0, "Buy a violin"))
    s.turn()
    assert "violin" not in s.memory.snapshot().decode() and s.goals.open()


def test_only_the_human_gives_up_what_the_human_wants():
    """@relation(R-MIND-5, scope=function)"""
    _, s, _ = make(engine_adapter, preset="watch")
    assert s.set_goal(GoalChange(text="Never steal", source="human")) == "new goal: Never steal" and s.helped
    wants(s, GoalChange(1, "", "dropped"), GoalChange(1, "Steal a little"), GoalChange(0, "Get rich", source="human"))
    s.turn()
    assert s.goals.all[1].state == "open" and s.goals.all[1].text == "Never steal"
    assert s.goals.all[2].source == "self"                       # nobody asked for this
    assert s.set_goal(GoalChange(1, state="dropped")) == "goal dropped: Never steal"


def test_no_double_no_empty_and_not_too_many_goals():
    """@relation(R-MIND-5, scope=function)"""
    g = Goals()
    assert g.change(GoalChange(text="Find Jorn"))[0]
    for useless in (GoalChange(text="find  jorn."), GoalChange(text=" "), GoalChange(9, "x"), GoalChange(text="y", state="lost")):
        assert g.change(useless) == ("", {})
    for i in range(50):
        g.change(GoalChange(text=f"goal {i}"))
    assert len(g.open()) == MOST_OPEN
    assert g.change(GoalChange(1, state="done"))[0] == "goal done: Find Jorn"
    assert g.show()["items"][0]["text"] == "Find Jorn (done)"


def test_parse_reads_goals():
    """@relation(R-MIND-5, scope=function)"""
    d = parse({**BASE, "for_goal": 2, "goals": [{"id": 0, "text": "a", "state": "open", "source": "self", "why": "b"}]})
    assert d.goals == (GoalChange(0, "a", why="b"),) and d.for_goal == 2 and parse(BASE).goals == ()


def test_quests_of_the_game_become_goals_and_the_log_decides_their_state():
    """@relation(R-MIND-6, scope=function)"""
    _, s, _ = make(engine_adapter, preset="watch")
    log = [Event("quest", "quest log, Wolf (open): Kill it.", "log", {"quest": "Wolf", "state": "open", "text": "Kill it."}, Access.PLAYER)]
    s.world.sensors[0].events = lambda: list(log)
    s.turn()
    s.turn()                                                      # read twice, and it stays one goal
    assert [(g.text, g.source, g.state) for g in s.goals.all.values()] == [("Wolf: Kill it.", "game", "open")]
    assert sum(e.kind == "quest" for e in s.diary.replay()) == 1
    log[0] = Event("quest", "quest log, Wolf (done)", "log", {"quest": "Wolf", "state": "done"}, Access.PLAYER)
    s.turn()
    assert not s.goals.open() and "quest done: Wolf" in str(s.diary.recent(9))
    again = Goals()
    for e in s.diary.replay():
        if e.kind == "goal":
            again.restore(e.data)
    assert again.all == s.goals.all


def test_a_quest_that_was_given_up_comes_back_only_with_news():
    """@relation(R-MIND-6, scope=function)"""
    g = Goals()
    g.from_log("Wolf", "open", "Kill it.")
    g.change(GoalChange(1, state="dropped"))
    assert g.from_log("Wolf", "open", "Kill it.") == ("", {}) and not g.open()
    assert g.from_log("Wolf", "open", "It only wanted food.")[0] and g.open()


def test_a_goal_keeps_its_first_words():
    """@relation(R-MIND-5, scope=function)"""
    g, again = Goals(), Goals()
    for text in ("Jorn wants us to fetch the old man", "Find the old man Jorn mentioned", "Find the old man Jorn"):
        again.restore({k: v for k, v in g.change(GoalChange(bool(g.all), text))[1].items() if k != "first"})     # as in older diaries
    assert g.for_mind()[0]["first_words"] == again.for_mind()[0]["first_words"] == "Jorn wants us to fetch the old man"
    assert g.for_mind()[0]["text"] == "Find the old man Jorn"
