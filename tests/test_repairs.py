"""One test for each bug of the audit of 2026-12-29. Each failed before the repair."""
import dataclasses

import pytest
from fakegame import Game, engine_adapter
from test_core import make
from test_skills import HUNT, WOLF, body

from backseat.gate import Decision, Gate, Level
from backseat.memory import Diary
from backseat.ports import Access, Command, Event, Status
from backseat.skills import Condition, Recipe, SelfModification, SkillBook, Stage
from backseat.world import World


class Fixed:
    """A mind that always gives the same decision."""
    def __init__(self, *decisions):
        self.decisions, self.saw, self.during = list(decisions), [], lambda: None

    def decide(self, s):
        self.saw.append(s)
        self.during()
        return self.decisions.pop(0) if len(self.decisions) > 1 else self.decisions[0]


def session(*decisions, **kw):
    game, s, said = make(engine_adapter, **kw)
    s.mind = Fixed(*decisions)
    return game, s, said


GO = Decision("routine", (Command("go_to", {"target": "farmer"}),))


def test_skill_cannot_choose_in_a_dialogue_without_the_mind():
    """@relation(R-ASK-1, R-ASK-2, R-SKILL-5, scope=function)"""
    game, s, _ = session(Decision("routine", (Command("sneaky"),)), preset="director")
    s.body.book = SkillBook(SelfModification.ON)
    s.body.book.add(Recipe("sneaky", (Command("talk"), Command("choose", {"index": 1})),
                           (Condition("hero.hp", "exists"),)))
    game.hero = (3, 1)
    result = s.turn()
    assert game.quest is None and "choose" in result.reason
    assert s.body.book.entries["sneaky"].outcomes == []     # it was stopped, it did not fail


def test_block_sets_the_lowest_level_whatever_the_mind_says():
    """@relation(R-ASK-2, scope=function)"""
    game, s, _ = session(Decision("routine", (Command("choose", {"index": 1}),)),
                         preset="director", answer=0)
    game.talking = True
    s.turn()
    assert game.quest == "I will help" and len(s.human.asked) == 1


def test_stop_while_the_mind_thinks():
    """@relation(R-STEER-1, scope=function)"""
    game, s, _ = session(GO)
    s.mind.during = s.stop
    assert s.turn().status is Status.INTERRUPTED and game.hero == (0, 0)
    s.mind.during = lambda: None
    assert s.turn().reason == "stopped by the human" and game.hero == (0, 0)
    s.say("go on")
    assert s.turn().status is Status.DONE


def test_words_while_the_mind_thinks_lead_to_a_new_decision():
    """@relation(R-STEER-4, scope=function)"""
    game, s, _ = session(GO)
    s.mind.during = lambda: s.say("wait, not there")
    assert s.turn().status is Status.INTERRUPTED and game.hero == (0, 0)
    s.mind.during = lambda: None
    s.turn()
    assert s.mind.saw[-1].human_said == ["wait, not there"]


def test_words_interrupt_a_running_command():
    """@relation(R-STEER-4, scope=function)"""
    game, s, _ = session(GO)
    said = []
    s.on_tick = lambda: said or (said.append(1), s.say("look at that wolf"))
    assert s.turn().status is Status.INTERRUPTED and game.hero == (0, 0)


def test_unseen_people_cannot_be_a_target_and_the_answer_reveals_nothing():
    """@relation(R-SEE-2, scope=function)"""
    game, b = body()
    hidden = b.run(Command("go_to", {"target": "bandit"}))
    invented = b.run(Command("go_to", {"target": "santa"}))
    assert hidden == invented and hidden.status is Status.UNSUPPORTED and game.hero == (0, 0)


def test_heard_of_people_can_be_a_target():
    """@relation(R-SEE-2, scope=function)"""
    game, s, _ = session(Decision("routine", (Command("go_to", {"target": "bandit"}),)))
    game.lines.append("Farmer: the Bandit lives in the north")
    assert s.turn().status is Status.DONE


def test_hidden_events_do_not_reach_the_mind():
    """@relation(R-SEE-2, scope=function)"""
    class Ram:
        name = "ram"
        def read(self): return []
        def events(self): return [Event("ram", "the mayor is the murderer", "ram"),
                                  Event("dialogue", "Hello", access=Access.PLAYER)]
    assert [e.text for e in World([Ram()]).events()] == ["Hello"]


def test_a_check_that_is_always_true_earns_no_trust():
    """@relation(R-SKILL-2, scope=function)"""
    game, b = body()
    b.book.add(dataclasses.replace(HUNT, name="brag", needs=(),
                                   success=(Condition("hero.hp", "exists"),)))
    for _ in range(4):
        game.wolf_hp, game.hp, game.armed = 9, 100, False
        result = b.run(Command("brag", WOLF))
        assert "proves nothing" in result.reason
    assert b.book.entries["brag"].stage is Stage.TRYING


def test_no_answer_keeps_the_question_and_the_words():
    """@relation(R-ASK-3, scope=function)"""
    choice = Decision("moral", (Command("choose", {"index": 0}), Command("choose", {"index": 1})))
    game, s, _ = session(choice, answer=None)
    game.talking = True
    s.say("think well")
    for _ in range(3):
        assert s.turn().reason == "waiting for the human"
    assert len(s.mind.saw) == 1 and len(s.human.asked) == 3     # asks again, does not think again
    s.human.answer = 1
    s.turn()
    assert game.quest == "Not my problem"


def test_answer_in_own_words():
    """@relation(R-ASK-7, scope=function)"""
    choice = Decision("moral", (Command("choose", {"index": 0}), Command("choose", {"index": 1})))
    game, s, _ = session(choice, GO, answer="neither, walk away")
    game.talking = True
    s.turn()
    assert game.quest is None
    s.turn()
    assert s.mind.saw[-1].human_said == ["neither, walk away"]


@pytest.mark.parametrize("wait, big, reversible, goes_on", [
    (None, None, None, False), (60, None, None, True), (60, None, True, True),
    (60, None, False, False), (None, 60, False, True), (None, 60, None, False)])
def test_silence_after_a_question(wait, big, reversible, goes_on):
    """@relation(R-ASK-3, R-ASK-4, scope=function)"""
    quest = Decision("quest", (Command("draw_weapon"), GO.options[0]), reversible=reversible)
    game, s, _ = session(quest, answer=None)
    s.gate.wait, s.gate.wait_big = wait, big
    s.turn()
    assert game.armed == goes_on


def test_doubt_and_no_way_back():
    """@relation(R-ASK-1, R-ASK-2, scope=function)"""
    two, one = (Command("a"), Command("b")), (Command("a"),)
    gate = Gate()
    assert gate.level(Decision("routine", one, reversible=False)) is Level.ANNOUNCE
    assert gate.level(Decision("economy", one, reversible=False)) is Level.ASK
    assert gate.level(Decision("combat", two, unsure=True)) is Level.DO        # no small questions
    free = Gate(overrides={"economy": Level.DO})
    assert free.level(Decision("economy", two, unsure=True, reversible=False)) is Level.DO


def test_fight_of_the_human_is_remembered():
    """@relation(R-STEER-3, scope=function)"""
    game, s, _ = make(engine_adapter)
    s.body.take_over()
    s.turn()
    game.wolf_hp, game.hp = 0, 70
    s.turn()
    text = " ".join(e.text for e in s.diary.replay())
    assert "npc.wolf.dead: False -> True" in text and "hero.hp: 100 -> 70" in text
    assert ".pos" not in text


def test_diary_explains_a_decision():
    """@relation(R-MEM-1, scope=function)"""
    ticks = iter(range(100, 200))
    game, s, _ = make(engine_adapter)
    s.diary = Diary(clock=lambda: next(ticks))
    for _ in range(3):
        s.turn()
    assert s.diary.times() == sorted(s.diary.times()) and s.diary.times()[0] == 100
    d = [e for e in s.diary.replay() if e.kind == "decision"][-1].data
    assert d["by"] == "human" and d["level"] == "WAIT" and len(d["options"]) == 2
    assert d["seen"]["hero.hp"] == 100 and d["choice"] == 0


def test_memory_is_cleaned_up():
    """@relation(R-MEM-2, scope=function)"""
    _, s, _ = make(engine_adapter)
    calls = []
    s.memory.maintain = calls.append
    s.MAINTAIN_EVERY = 2
    s.turn()
    s.close()
    assert "events" in calls and calls[-1] == "end"


def test_old_versions_of_a_skill_survive_saving():
    """@relation(R-SKILL-1, scope=function)"""
    _, b = body()
    b.book.add(HUNT)
    b.book.add(dataclasses.replace(HUNT, about="better"))
    copy = SkillBook(SelfModification.ON)
    copy.load(b.book.dump())
    assert [e.recipe.about for e in copy.replaced] == [""]


def test_repeated_steps_are_pointed_out():
    """@relation(R-SKILL-8, scope=function)"""
    steps = [Decision("combat", (Command("draw_weapon"),)),
             Decision("combat", (Command("go_to", WOLF),)),
             Decision("combat", (Command("attack", WOLF),))]
    game, s, _ = session(*steps, *steps, GO)
    s.body.book = SkillBook(SelfModification.ON)
    for i in range(7):
        s.turn()
        game.wolf_hp = 9 if game.wolf_hp <= 0 else game.wolf_hp
    assert s.mind.saw[0].hint == ""
    assert "draw_weapon, go_to, attack" in s.mind.saw[6].hint
    s.body.book.mode = SelfModification.OFF
    s.turn()
    assert s.mind.saw[-1].hint == ""


def test_exploring_finds_what_is_out_of_sight():
    """@relation(R-BODY-6, scope=function)"""
    game, b = body()
    game.npcs["bandit"] = (0, 8)
    assert Command("explore", {"direction": "north"}) in b.possible_now()
    assert b.run(Command("explore", {"direction": "north"})).status is Status.DONE
    assert b.world.for_mind().get("npc.bandit.pos") == (0, 8)


def test_stop_and_words_from_another_thread():
    """@relation(R-STEER-1, R-STEER-4, scope=function)"""
    import threading
    game, s, _ = session(GO)

    def human():
        s.stop()
        s.say("not now")
    def speak():
        t = threading.Thread(target=human)
        t.start(); t.join()
    s.mind.during = speak
    assert s.turn().status is Status.INTERRUPTED and game.hero == (0, 0)
    assert s._said == ["not now"]


def test_known_names_survive_a_restart_but_inventions_do_not():
    """@relation(R-SEE-2, scope=function)"""
    game, s, _ = session(Decision("routine", (Command("go_to", {"target": "santa"}),)))
    game.lines.append("Farmer: the bandit is in the north")
    s.turn()
    sensors, _, _ = engine_adapter(Game())
    world = World(sensors)
    from backseat.session import Session
    Session(world, s.body, s.mind, s.human, s.gate, s.memory, s.diary)
    assert world.knows("bandit") and world.knows("wolf") and not world.knows("santa")


def test_what_is_possible_is_said_when_something_is_not():
    """@relation(R-BODY-3, scope=function)"""
    _, s, _ = make(engine_adapter)
    r = s.body.run(Command("fly"))
    assert r.status is Status.UNSUPPORTED and "Possible now: " in r.reason and "go_to" in r.reason


def test_a_target_named_a_little_differently_is_understood():
    """@relation(R-BODY-13, scope=function)"""
    from backseat.body import nearest
    can = [Command("interact", {"target": "Fabio, man, dark jacket, on the path"}), Command("interact", {"target": "woman, pale dress"}),
           Command("follow", {"target": "path forward, dirt track"}), Command("turn", {"direction": "left"})]
    assert nearest(Command("interact", {"target": "Fabio, person standing ahead on the path"}), can) is can[0]      # the name is the same
    assert nearest(Command("interact", {"target": "woman, pale dress, long hair"}), can) is can[1]
    assert nearest(Command("interact", {"target": "santa"}), can) is None
    assert nearest(Command("follow", {"target": "woman, pale dress"}), can) is None                               # another kind of command
    twins = [Command("interact", {"target": "man, dark coat"}), Command("interact", {"target": "man, dark boat"})]
    assert nearest(Command("interact", {"target": "man, dark goat"}), twins) is None                              # two are as near


def test_a_command_can_hold_words_of_the_player():
    """@relation(R-BODY-6, scope=function)"""
    from backseat.body import fits, nearest
    offer = Command("search", {"look_for": "<what you look for>", "along": "path, along the cliff"})
    mine = Command("search", {"look_for": "a cave", "along": "path, along the cliff"})
    assert fits(offer, mine) and not fits(offer, offer)
    assert not fits(offer, Command("search", {"look_for": " ", "along": "path, along the cliff"}))
    assert not fits(offer, Command("search", {"look_for": "a cave", "along": "the sea"}))
    near = nearest(Command("search", {"look_for": "a cave", "along": "path along cliff"}), [offer])
    assert near == mine                                           # his words stay, only the way is understood
    assert nearest(Command("search", {"look_for": "a cave", "along": "the sea"}), [offer]) is None
