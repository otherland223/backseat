"""A choice of the game is shown at once, while the AI still thinks. Text boxes are read without Claude."""
import threading
import time

import pytest
from fakegame import engine_adapter
from test_core import make

from backseat.ports import ModelError
from backseat.terminal import Terminal


def until(what, limit=5):
    end = time.monotonic() + limit
    while not (found := what()):
        assert time.monotonic() < end, "it did not happen"
        time.sleep(0.002)
    return found


@pytest.fixture
def choice():
    """The farmer has asked, the mind thinks until `ready` is set, and the turn runs beside the test."""
    game, s, _ = make(engine_adapter)
    s.turn(), s.turn()                                  # walks there and talks
    s.human, ready, good, wrong = Terminal(show=lambda x: None), threading.Event(), s.mind.decide, []
    s.human.session = s

    def slow(situation):
        ready.wait(5)
        if wrong:
            raise ModelError("nonsense")
        return good(situation)
    s.mind.decide = slow
    done = []

    def turn():
        try:
            done.append(s.turn())
        except ModelError as e:
            done.append(e)
    t = threading.Thread(target=turn)
    t.start()
    until(lambda: s.human.question)
    yield game, s, ready, done, wrong
    ready.set()
    s.human.closed = True
    t.join(5)


def test_the_human_can_answer_before_the_mind_is_ready(choice):
    """@relation(R-ASK-11, scope=function)"""
    game, s, ready, done, _ = choice
    q = s.human.question
    assert q["options"] == ['"I will help"', '"Not my problem"'] and q["own"] == -1
    s.human.hear("1")
    until(lambda: done)
    assert game.quest == "I will help" and not ready.is_set()
    last = [e for e in s.diary.replay() if e.kind == "decision"][-1]
    assert last.data["by"] == "human" and last.data["choice"] == 0
    n = len(s.mind.saw)
    ready.set()
    s.turn()
    assert any("talk done" in x or "Farmer" in x for x in s.mind.saw[n].news + s.mind.saw[-1].news)   # nothing is lost


def test_the_opinion_of_the_ai_comes_later(choice):
    """@relation(R-ASK-11, scope=function)"""
    game, s, ready, done, _ = choice
    ready.set()
    until(lambda: s.human.question["own"] == 1)
    assert s.human.question["why"] == "wolves are dangerous" and not done
    s.human.hear("1")
    until(lambda: done)
    assert game.quest == "I will help"


def test_the_ai_decides_when_the_human_says_so(choice):
    """@relation(R-ASK-11, scope=function)"""
    game, s, ready, done, _ = choice
    s.human.hear("")
    time.sleep(0.05)
    assert not done                                     # it still has to think
    ready.set()
    until(lambda: done)
    assert game.quest == "Not my problem"


def test_the_ai_decides_when_the_time_is_over(choice):
    """@relation(R-ASK-11, R-ASK-4, scope=function)"""
    game, s, ready, done, _ = choice
    s.gate.wait = s.gate.wait_big = 0.01
    time.sleep(0.8)
    assert not done
    ready.set()
    until(lambda: done)
    assert game.quest == "Not my problem"


def test_own_words_and_stop_do_not_wait_for_the_mind(choice):
    """@relation(R-ASK-11, R-STEER-1, scope=function)"""
    game, s, ready, done, _ = choice
    s.human.hear("ask him why")
    until(lambda: done)
    assert game.quest is None and s._said == ["ask him why"] and not ready.is_set()


def test_an_error_of_the_mind_does_not_close_the_question(choice):
    """@relation(R-ASK-11, scope=function)"""
    game, s, ready, done, wrong = choice
    wrong.append(1)
    ready.set()
    time.sleep(0.05)
    assert s.human.question and not done
    s.human.hear("2")
    until(lambda: done)
    assert game.quest == "Not my problem"


def test_an_error_of_the_mind_is_reported_when_it_should_decide(choice):
    """@relation(R-ASK-11, scope=function)"""
    game, s, ready, done, wrong = choice
    wrong.append(1)
    ready.set()
    s.human.hear("")
    until(lambda: done)
    assert isinstance(done[0], ModelError) and game.quest is None and s._news


def test_who_never_wants_to_be_asked_is_not_asked():
    """@relation(R-ASK-11, scope=function)"""
    game, s, _ = make(engine_adapter, preset="watch")
    for _ in range(3):
        s.turn()
    assert game.quest == "Not my problem" and not s.human.asked


def test_lines_of_text_are_read_on_this_computer():
    """@relation(R-SEE-5, scope=function)"""
    np, cv2 = pytest.importorskip("numpy"), pytest.importorskip("cv2")
    pytest.importorskip("rapidocr")
    from backseat.sight.letters import letters, spans
    picture = np.zeros((90, 700, 3), np.uint8)
    for y, text in ((30, "Will we be safe in the cave?"), (70, "Not my problem.")):
        cv2.putText(picture, text, (20, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (230, 230, 230), 1, cv2.LINE_AA)
    places, reader = spans((picture.max(2) > 110).sum(1) > 0), letters()
    assert reader.lines(picture, places) == ["Will we be safe in the cave?", "Not my problem."]
    noise = np.random.default_rng(1).integers(0, 255, picture.shape, np.uint8)
    assert reader.lines(noise, [(5, 25)]) is None       # doubtful, so Claude is asked
    assert reader.line(picture[:5]) == ("", 0.0)


def test_reading_a_line_does_not_change_how_the_next_text_is_found():
    """@relation(R-GAME-3, R-BODY-8, scope=function)"""
    import cv2
    import numpy as np

    from backseat.sight.letters import letters
    reader = letters()
    if reader is None:
        import pytest
        pytest.skip("rapidocr is not installed")
    page = np.zeros((190, 740, 3), np.uint8)
    for i, words in enumerate(("Skeleton arm", "Torn from the dead.", "Edge damage: 5")):
        cv2.putText(page, words, (30, 40 + 55 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (230, 230, 230), 2)
    first = reader.find(page)[0]
    assert len(first) == 3
    reader.line(page[10:55])
    assert reader.find(page)[0] == first
