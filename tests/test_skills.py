import dataclasses

import pytest
from fakegame import Game, engine_adapter, screen_adapter
from test_core import ScriptedHuman

from backseat.body import Body
from backseat.gate import Decision, Gate
from backseat.memory import Diary, DiarySearch
from backseat.ports import Command, Status
from backseat.session import Session
from backseat.skills import Condition, Recipe, SelfModification, SkillBook, Stage
from backseat.world import World

T = {"target": "{target}"}
HUNT = Recipe("hunt", (Command("draw_weapon"), Command("go_to", T), Command("attack", T)),
              success=(Condition("npc.{target}.dead", "is", True),), params=("target",),
              needs=(Condition("npc.{target}.dead", "is", False),),
              stop=(Condition("hero.hp", "below", 40),))
BARE_HANDS = dataclasses.replace(HUNT, steps=HUNT.steps[1:])
WOLF = {"target": "wolf"}
ON, OFF, APPROVE = SelfModification.ON, SelfModification.OFF, SelfModification.APPROVE
ADAPTERS = pytest.mark.parametrize("adapter", [engine_adapter, screen_adapter])


def body(adapter=engine_adapter, book=None):
    game = Game()
    sensors, device, blocks = adapter(game)
    return game, Body(blocks, device, World(sensors), book or SkillBook(ON))


def hunt_again(b, game):
    game.hero, game.hp, game.armed, game.wolf_hp = (0, 0), 100, False, 9
    return b.run(Command("hunt", WOLF))


@ADAPTERS
def test_one_recipe_works_on_both_kinds_of_blocks_and_earns_trust(adapter):
    """@relation(R-SKILL-1, R-SKILL-3, scope=function)"""
    game, b = body(adapter)
    b.book.add(HUNT)
    for _ in range(3):
        assert b.book.entries["hunt"].stage is Stage.TRYING
        assert hunt_again(b, game).status is Status.DONE
    assert b.book.entries["hunt"].stage is Stage.TRUSTED
    assert b.news == ["skill hunt is now trusted"]


def test_bad_skill_stops_itself_and_is_retired_then_improved():
    """@relation(R-SKILL-3, scope=function)"""
    game, b = body()
    b.book.add(BARE_HANDS)
    for _ in range(5):
        result = hunt_again(b, game)
        assert result.status is Status.FAILED and "hero.hp" in result.reason and game.hp == 30
    assert "hunt" not in b.verbs()
    b.book.add(HUNT)
    assert hunt_again(b, game).status is Status.DONE
    assert b.book.replaced[0].record() == "0/5"


def test_success_is_checked_in_the_game():
    """@relation(R-SKILL-2, scope=function)"""
    game, b = body()
    b.book.add(Recipe("boast", (Command("draw_weapon"),), (Condition("npc.wolf.dead", "is", True),)))
    assert "success check failed" in b.run(Command("boast")).reason


def test_recipe_cannot_look_behind_walls():
    """@relation(R-SKILL-5, scope=function)"""
    _, b = body()
    b.book.add(Recipe("spy", (Command("draw_weapon"),), (Condition("npc.bandit.pos", "exists"),)))
    assert b.run(Command("spy")).status is Status.FAILED


def test_recipes_can_use_recipes_but_not_themselves():
    """@relation(R-SKILL-1, scope=function)"""
    game, b = body()
    b.book.add(HUNT)
    outer = Recipe("clear_farm", (Command("hunt", WOLF), Command("go_to", {"target": "farmer"})),
                   (Condition("npc.wolf.dead", "is", True),))
    assert b.book.problem(outer, b.block_verbs()) == ""
    b.book.add(outer)
    assert b.run(Command("clear_farm")).status is Status.DONE
    loop = dataclasses.replace(HUNT, steps=(Command("clear_farm"),))
    assert "call itself" in b.book.problem(loop, b.block_verbs())


def test_bad_proposals_are_refused():
    """@relation(R-SKILL-5, scope=function)"""
    _, b = body()
    def why(**kw):
        return b.book.problem(dataclasses.replace(HUNT, **kw), b.block_verbs())
    assert "action block" in why(name="go_to")
    assert "success" in why(success=())
    assert "unknown step" in why(steps=(Command("fly"),))
    assert "condition" in why(stop=(Condition("hero.hp", "eval"),))


def test_possible_now_uses_only_visible_things():
    """@relation(R-BODY-2, scope=function)"""
    game, b = body()
    b.book.add(HUNT)
    assert Command("hunt", WOLF) in b.possible_now()
    assert Command("hunt", {"target": "farmer"}) not in b.possible_now()
    assert "bandit" not in str(b.possible_now())
    game.wolf_hp = 0
    assert Command("hunt", WOLF) not in b.possible_now()


def test_interruption_is_not_a_failure_of_the_skill():
    """@relation(R-SKILL-3, scope=function)"""
    _, b = body()
    b.book.add(HUNT)
    assert b.run(Command("hunt", WOLF), on_tick=b.take_over).status is Status.INTERRUPTED
    assert b.book.entries["hunt"].outcomes == []


def test_book_survives_saving():
    """@relation(R-SKILL-1, scope=function)"""
    _, b = body()
    b.book.add(HUNT)
    b.book.note("hunt", True)
    copy = SkillBook(ON)
    copy.load(b.book.dump())
    assert copy.entries == b.book.entries


class Learner:
    """Proposes a skill in its first turn, then uses it if it was accepted."""
    def __init__(self):
        self.saw = []

    def decide(self, s):
        self.saw.append(s)
        first = len(self.saw) == 1
        use = Command("hunt", WOLF) if "hunt" in s.verbs else Command("draw_weapon")
        return Decision("combat", (use,), new_skill=HUNT if first else None)


@pytest.mark.parametrize("mode, says_yes, learned", [
    (ON, False, True), (APPROVE, True, True), (APPROVE, False, False), (OFF, True, False)])
def test_self_modification_switch(mode, says_yes, learned):
    """@relation(R-SKILL-4, R-MEM-4, scope=function)"""
    _, b = body(book=SkillBook(mode))
    human = ScriptedHuman()
    human.approve = lambda recipe: says_yes
    mind = Learner()
    s = Session(b.world, b, mind, human, Gate(), DiarySearch(), Diary(), lambda t: None)
    s.turn(); s.turn(); s.turn()
    assert ("hunt" in b.verbs()) is learned
    me = mind.saw[-1].me
    assert me["hero"]["hp"] == (70 if learned else 100)
    assert me["skills"].get("hunt", {}).get("worked") == ("1/1" if learned else None)
    assert any("new skill hunt" in e.text for e in s.diary.replay())


def test_fixed_skills_still_work_and_do_not_change_stage():
    """@relation(R-SKILL-4, scope=function)"""
    game, b = body(book=SkillBook(OFF, starters=(BARE_HANDS,)))
    for _ in range(6):
        hunt_again(b, game)
    assert b.book.entries["hunt"].stage is Stage.TRUSTED
