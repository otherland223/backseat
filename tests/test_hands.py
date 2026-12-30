"""The human takes the controls by pressing a key in the game, and gives them back."""
import pathlib
import sys
import threading
import time

import pytest
from fakegame import engine_adapter
from test_core import make

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "games"))
from hands import GIVE_BACK, Hands, Own  # noqa: E402

from backseat.terminal import Terminal  # noqa: E402


@pytest.fixture
def player():
    _, s, _ = make(engine_adapter, preset="watch")
    s.human, told = Terminal(show=lambda x: None), []
    s.human.session, s.on_controls = s, told.append
    return s, told


def test_own_keys_are_not_the_human():
    """@relation(R-STEER-11, scope=function)"""
    now = [0.0]
    own = Own(lambda: now[0])
    own.press(38, True)
    assert own.is_mine(38) and own.is_mine(38)          # held, so it repeats itself
    assert not own.is_mine(40)
    own.press(38, False)
    assert not own.is_mine(38)                          # released: now it is the human
    own.press(38, True), own.press(38, False)
    assert own.is_mine(38) and not own.is_mine(38)      # heard a moment later, and only once
    own.press(38, True), own.press(38, False)
    now[0] = 3
    assert not own.is_mine(38)


def test_a_key_takes_over_and_another_one_gives_back(player):
    """@relation(R-STEER-1, R-STEER-2, R-STEER-11, scope=function)"""
    s, told = player
    hands = Hands(s, lambda: False)
    for name in ("Alt_L", "Control_L", "Shift_L", "Super_L", "XF86AudioMute"):
        hands.pressed(name)
    assert s.body.owner == "ai" and not s.helped
    hands.pressed("w")
    assert s.body.owner == "human" and s.helped and told == ["human"]
    n = s.decisions
    s.turn(), hands.pressed("w"), s.turn()
    assert s.decisions == n and told == ["human"]
    hands.pressed(GIVE_BACK)
    s.turn()
    assert s.decisions == n + 1 and told == ["human", "ai"]
    assert "only watching" in str(s.mind.saw[-1].news)
    assert "gave the controls back" in str(s.diary.recent(9))


def test_a_line_chosen_in_the_game_is_only_an_answer(player):
    """@relation(R-ASK-10, scope=function)"""
    s, told = player
    hands = Hands(s, lambda: True)
    hands.pressed("Down"), hands.pressed("Return")
    assert s.answering and told == ["answer"]
    s.hand_back("I will help")
    assert s.body.owner == "ai" and "answered in the game: I will help" in str(s.diary.recent(9))
    hands.pressed("Down"), hands.pressed("w")            # more than an answer: now the human plays
    assert not s.answering and s.body.owner == "human" and told[-1] == "human"


def test_taking_over_closes_an_open_question(player):
    """@relation(R-STEER-11, R-ASK-10, scope=function)"""
    s, _ = player
    s.turn(), s.turn()                                  # walks to the farmer and talks, now there is a choice
    s.gate.preset = "director"
    t = threading.Thread(target=s.turn, daemon=True)
    t.start()
    end = time.monotonic() + 5
    while not s.human.question:
        assert time.monotonic() < end
        time.sleep(0.005)
    s.take_over()
    t.join(5)
    assert not t.is_alive() and s.human.question is None and s.body.owner == "human"


def test_my_turn_and_your_turn_by_words(player):
    """@relation(R-STEER-2, R-STEER-11, scope=function)"""
    s, _ = player
    s.human.hear("My turn")
    assert s.body.owner == "human"
    s.human.hear("your turn")
    assert s.body.owner == "ai"
    s.stop(), s.human.hear("my turn"), s.human.hear("go on")
    assert s.body.owner == "ai" and not s.paused


def test_words_written_in_the_game(player):
    """@relation(R-STEER-4, R-TELL-12, scope=function)"""
    s, _ = player
    hands = Hands(s, lambda: False)
    hands.pressed("F2")
    assert hands.reserved(False) == {"all"} and s.waits_for_human
    n = s.decisions
    s.turn()
    assert s.decisions == n                             # it waits while the human writes
    for c in "go  norf":
        hands.pressed("space" if c == " " else c, c)
    hands.pressed("BackSpace"), hands.pressed("t", "t"), hands.pressed("h", "h"), hands.pressed("Return")
    assert s.body.owner == "ai" and not s.writing and "all" not in hands.reserved(False)
    s.turn()
    assert "go  north" in str(s.diary.recent(9))
    hands.pressed("F2"), hands.pressed("x", "x"), hands.pressed("Escape")
    assert hands.text is None and not s.writing and s.body.owner == "ai"


def test_a_number_answers_a_question_and_does_not_take_over(player):
    """@relation(R-ASK-9, R-TELL-12, scope=function)"""
    s, _ = player
    told, in_talk = [], [False]
    hands = Hands(s, lambda: in_talk[0])
    s.human.question, s.human.answer = {"number": 4, "replies": ["yes", "no"]}, lambda n, text: told.append((n, text))
    hands.pressed("2")
    assert told == [(4, "no")] and s.body.owner == "ai"
    assert "2" in hands.reserved(True) and "2" not in hands.reserved(False)
    in_talk[0] = True                                   # there the game itself takes the number
    hands.pressed("1")
    assert told == [(4, "no")] and s.answering
    s.hand_back()
    in_talk[0] = False
    hands.pressed("9")                                  # no such answer
    assert s.body.owner == "human"


def test_boxes_stay_inside_the_picture():
    """@relation(R-TELL-12, scope=function)"""
    from overlay import draw
    long = "Shall the hero go into the dark cave although he has no weapon and nobody knows what lives there? " * 2
    q = {"why": long, "options": ["Go in", long, "Wait"], "own": 0, "left": 12}
    for w, h in ((1280, 720), (1600, 900), (2560, 1440)):
        for view in ({"question": q}, {"question": q, "talk": True}, {"question": q | {"own": -1, "left": None}, "text": long},
                     {"note": long, "thought": long}):
            boxes = draw(view, w, h)
            assert boxes and all(x >= 0 and y >= 0 and x + im.width <= w and y + im.height <= h for x, y, im in boxes)
    assert draw({"note": "", "thought": "", "text": None, "question": None}, 1280, 720) == []
