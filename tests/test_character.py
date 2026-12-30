import pytest
from fakegame import engine_adapter
from test_core import make
from test_repairs import GO, Fixed

import dataclasses

from backseat.character import Change, Character

KIND = Change("kind", "I help people in need", 3, because="the farmer lost his sheep")


def play(change=None, on=True, words=()):
    _, s, said = make(engine_adapter)
    s.character = Character(on=on)
    s.mind = Fixed(dataclasses.replace(GO, character=change))
    for w in words:
        s.say(w)
    s.turn()
    return s


def test_values_develop_from_experience():
    """@relation(R-CHAR-1, scope=function)"""
    s = play(KIND)
    assert s.character.traits["kind"].strength == 1          # grows slowly
    s.turn(); s.turn()
    assert s.character.traits["kind"].strength == 3
    assert s.mind.saw[-1].me["character"]["kind"]["because"] == "the farmer lost his sheep"
    assert any("kind" in e.text for e in s.diary.replay() if e.kind == "character")


def test_no_change_without_a_reason():
    """@relation(R-CHAR-1, scope=function)"""
    assert play(dataclasses.replace(KIND, because=" ")).character.traits == {}


def test_human_changes_values_in_conversation():
    """@relation(R-CHAR-2, scope=function)"""
    wish = dataclasses.replace(KIND, strength=5, for_human=True)
    s = play(wish, words=["be kinder"])
    assert s.character.traits["kind"].strength == 5 and s.character.traits["kind"].by == "human"
    s.mind.decisions = [dataclasses.replace(GO, character=dataclasses.replace(KIND, strength=0))]
    s.turn()
    assert s.character.traits["kind"].strength == 5          # the AI cannot undo it


def test_ai_cannot_pretend_that_the_human_asked():
    """@relation(R-CHAR-2, scope=function)"""
    s = play(dataclasses.replace(KIND, strength=5, for_human=True))
    assert s.character.traits["kind"].strength == 1 and s.character.traits["kind"].by == "ai"


def test_neutral_switch():
    """@relation(R-CHAR-3, scope=function)"""
    s = play(KIND)
    s.character.on = False
    s.turn()
    assert s.mind.saw[-1].me["character"] == {} and "neutral" in s.mind.saw[-1].primer
    assert s.character.traits["kind"].strength == 1          # kept, not used, not changed
    s.character.on = True
    s.turn()
    assert "kind" in s.mind.saw[-1].me["character"] and "neutral" not in s.mind.saw[-1].primer


def test_character_survives_saving():
    """@relation(R-CHAR-1, scope=function)"""
    c = play(KIND).character
    copy = Character()
    copy.load(c.dump())
    assert copy == c


@pytest.mark.parametrize("on", [True, False])
def test_character_never_changes_who_is_asked(on):
    """@relation(R-CHAR-4, scope=function)"""
    _, s, _ = make(engine_adapter)
    s.character = Character(on=on)
    for _ in range(3):
        s.turn()
    assert len(s.human.asked) == 1
