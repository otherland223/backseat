"""What the adapter for Archolos reads from the picture without a model. The pictures are drawn here."""
import pathlib
import sys
import types

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("Xlib")
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "games" / "archolos"))
from adapter import air, dead, health, in_world, log_rows, log_section, window  # noqa: E402


def picture(full=None):
    """A dark night, and the bar at the bottom left when `full` is given."""
    f = np.full((720, 1280, 3), 6, np.uint8)
    if full is not None:
        f[690:711, 16:188] = (75, 85, 90)
        f[693:708, 19:185] = (2, 4, 2)
        f[693:708, 19:19 + round(166 * full)] = (14, 15, 110)
    return f


@pytest.mark.parametrize("full", [1, 0.5, 0.04])
def test_the_health_is_read_from_the_bar(full):
    """@relation(R-SEE-3, scope=function)"""
    assert health(picture(full)) == pytest.approx(full, abs=0.03) and in_world(picture(full)) and not dead(picture(full))


def test_an_empty_bar_is_death_and_no_bar_is_a_conversation():
    """@relation(R-SEE-3, scope=function)"""
    assert dead(picture(0)) and not in_world(picture(0))
    assert health(picture()) is None and not dead(picture()) and not in_world(picture())


@pytest.mark.parametrize("left", [1, 0.4, 0])
def test_under_water_there_is_a_second_bar_with_the_air(left):
    """@relation(R-SEE-3, scope=function)"""
    f = picture(1)
    assert air(f) is None
    f[690:711, 556:728] = (75, 85, 90)
    f[693:708, 559:725] = (2, 4, 2)
    f[693:708, 559:559 + round(166 * left)] = (10, 140, 150)
    assert air(f) == pytest.approx(left, abs=0.03) and in_world(f)


def test_a_bar_that_fades_out_for_a_talk_is_no_death():
    """@relation(R-SEE-3, scope=function)"""
    from adapter import stays_dead

    def says(pictures):
        go = stays_dead(iter(pictures).__next__, lambda s: iter(()))
        with pytest.raises(StopIteration) as end:
            next(go)
        return end.value.value
    assert says([picture(0)] * 4) is True and says([picture(0), picture(0), picture()]) is False and says([picture(0), picture(0.24)]) is False


def test_death_under_water_is_seen_although_blue_shines_through():
    """@relation(R-SEE-3, scope=function)"""
    f = picture(0)
    f[693:708, 60:75] = (60, 45, 20)
    assert dead(f)


def test_an_open_chest_is_seen_and_its_things_are_counted():
    """@relation(R-SEE-3, scope=function)"""
    f = picture(1)
    assert window(f) is None
    for left in (35, 895):
        f[103:523, left:left + 350] = 40
        for i in range(6):
            f[103:523, left + 70 * i - 1:left + 70 * i + 2] = 100
        for i in range(7):
            f[102 + 70 * i:105 + 70 * i, left:left + 350] = 100
    assert window(f) == 0
    f[115:160, 60:75] = 230                              # a bottle in the first place
    f[185:230, 130:150] = 200                            # and something in the second line
    f[115:160, 200:225] = 58                             # a dark bag, hard to see
    assert window(f) == 3 and in_world(f)
    f[103:523, 885:1260] = 90                            # the own things are not always open beside it
    assert window(f) == 3


def test_the_quest_log_shows_which_part_is_open_and_its_entries():
    """@relation(R-MIND-6, scope=function)"""
    f = np.full((720, 1280, 3), 30, np.uint8)
    assert log_section(f) is None and log_rows(f) == []
    for i, y in enumerate((166, 225, 283)):
        f[y - 6:y + 6, 450:520] = (255, 255, 255) if i == 1 else (150, 200, 220)
    for y in (188, 206):
        f[y - 5:y + 5, 570:700] = (150, 200, 220)
    assert log_section(f) == 1 and [round(y / 2) for y in log_rows(f)] == [94, 103]


def test_water_at_both_sides():
    """@relation(R-BODY-7, scope=function)"""
    from adapter import in_water
    night = np.zeros((720, 1280, 3), np.uint8)
    night[:] = (12, 7, 5)
    assert not in_water(night)
    night[400:, 640:] = (45, 14, 8)                 # he walks along the shore
    assert not in_water(night)
    night[400:] = (45, 14, 8)
    assert in_water(night)


def test_a_remark_of_the_reader_is_not_speech():
    """@relation(R-SEE-4, scope=function)"""
    from adapter import spoken
    assert spoken({"speaker": "..Rupert", "text": "I saw some silhouettes."}) == "Rupert: I saw some silhouettes."
    assert spoken({"speaker": "Hero", "text": "[No legible text: the box is cut off.]"}) == "Somebody: ... (not understood)"
    assert "not understood" in spoken({"speaker": "System", "text": "No readable text box is visible in this image. Only a red bar."})
    assert spoken({"speaker": "Hero", "text": "The village is visible from here."}) == "Hero: The village is visible from here."
    assert spoken({"speaker": "Hero", "text": "[laughs] Fine."}) == "Hero: [laughs] Fine."


def test_what_the_game_named_on_the_way_is_a_thing_to_take():
    """@relation(R-SEE-4, scope=function)"""
    from types import SimpleNamespace

    from adapter import Watcher
    from backseat.ports import Observation
    eye = SimpleNamespace(things={}, spotted=("Healing plant", 0.1, 0.4))
    way = {"name": "path ahead", "kind": "way", "floor_x": 640, "floor_y": 420, "sure": True}
    given = [Observation("description", (("place.looks_like", "night"), ("thing.path ahead", {"kind": "way"})), {"path ahead": way}),
             Observation("picture", picture=b"jpeg")]
    facts = dict(Watcher._place(eye, given, 720))
    assert facts["thing.Healing plant"]["steps_away"] <= 2 and "thing.path ahead" in facts and eye.given == given
    assert eye.spotted is None and list(eye.things) == ["Healing plant", "path ahead"]      # only for the next look: then he has moved
    assert "thing.Healing plant" not in dict(Watcher._place(eye, given, 720))


def test_the_open_menu_is_noticed():
    """@relation(R-BODY-10, scope=function)"""
    from adapter import paused
    f = np.zeros((720, 1280, 3), np.uint8)
    assert not paused(f)
    f[14:24, 18:88:2] = (90, 200, 230)                   # the word in gold
    assert paused(f)
    f[:, :] = (90, 200, 230)                              # a sunny wall
    assert not paused(f)


def test_the_quest_log_says_what_is_new():
    """@relation(R-SEE-6, scope=function)"""
    from adapter import quest_news
    told, first = {}, ["We got to the shore.", "Ezekiel is the only one left on the beach."]
    assert quest_news(told, "Frosty Welcome", "open", first) == "quest log, Frosty Welcome (open): " + " ".join(first)
    assert quest_news(told, "Frosty Welcome", "open", ["We got to the shore", "Ezekiel is the only one left on the beach."]) == ""
    text = quest_news(told, "Frosty Welcome", "open", first + ["I decided to go to the cave."])
    assert text.startswith("quest log, Frosty Welcome (open), new since your last look: I decided to go to the cave.")
    assert "Older entries: We got to the shore." in text
    assert "it is done now" in quest_news(told, "Frosty Welcome", "done", [])


def test_a_known_name_beside_the_way_stops_him_only_once():
    """@relation(R-BODY-7, scope=function)"""
    from adapter import worth_a_stop
    passed = {}
    assert worth_a_stop(passed, "Urs' corpse", 0)
    assert not worth_a_stop(passed, "Urs\u2019corpse", 30) and not worth_a_stop(passed, "Urs'corpse", 500)
    assert not worth_a_stop(passed, "-.1", 40)
    assert worth_a_stop(passed, "Healing plant", 50) and worth_a_stop(passed, "Urs' corpse", 700)


def test_a_message_that_the_game_prints_is_news_once():
    """@relation(R-SEE-4, scope=function)"""
    import types

    import adapter as game
    import numpy as np

    class Reader:
        def lines(self, picture, places):
            return ["New entry: Frosty Welcome"]
    dark = np.zeros((720, 1280, 3), np.uint8)
    shown = dark.copy()
    shown[429:441, 32:285:4] = (144, 176, 192)                  # thin strokes, as letters are
    bright = dark.copy()
    bright[400:470, 0:900] = 200                                # a bright thing of the world is no message
    assert game.printed(shown, Reader()) == "New entry: Frosty Welcome"
    assert game.printed(dark, Reader()) == game.printed(bright, Reader()) == game.printed(shown, None) == ""
    eye = types.SimpleNamespace(reader=Reader(), print="", print_at=0.0, new=[], name="screen")
    for f in (shown, shown, dark, shown):
        game.Watcher.notice(eye, f)
    assert [e.text for e in eye.new] == ["The game shows: New entry: Frosty Welcome"]


def test_a_page_of_the_game_is_told_from_the_world():
    """@relation(R-SEE-4, scope=function)"""
    from adapter import page
    f = np.full((720, 1280, 3), 40, np.uint8)
    assert not page(f)
    f[120:600, 400:880] = (165, 192, 212)                       # the paper
    f[150:220:12, 430:840] = 30                                 # its letters
    assert page(f)


def test_bright_leaves_are_nobody_who_speaks():
    """@relation(R-SEE-5, scope=function)"""
    from adapter import speaks, speech

    class Reader:
        def __init__(self, *texts):
            self.texts = texts

        def lines(self, picture, places):
            return list(self.texts) or None
    f = np.zeros((720, 1280, 3), np.uint8)
    f[40:52, 400:700:4] = 200                                   # white letters, or leaves
    assert speech(f) is not None
    assert speaks(f, Reader("Come on, sit down!")) and speaks(f, None) and not speaks(f, Reader())


def test_pale_water_is_water_and_ground_is_not():
    """@relation(R-BODY-7, scope=function)"""
    from adapter import in_water
    f = np.full((720, 1280, 3), 6, np.uint8)
    assert not in_water(f)                                      # dark ground at night
    f[430:] = (46, 43, 34)                                      # the lake, as measured toward morning
    assert in_water(f)
    f[:430] = 60
    assert not in_water(f)                                      # by day bright ground is only ground


def test_a_name_is_never_given_to_somebody_else():
    """@relation(R-BODY-8, scope=function)"""
    from adapter import another, met
    assert another("Lea, woman, light top", "Ezekiel") and not another("Lea, woman, light top", "Lea")
    assert not another("Ezekie1, man".replace("1", "l"), "Ezekiel") and not another("man, dark jacket", "Lea") and not another("Person, far away", "Lea")
    assert met("Lea, woman", "Lea") == "" and "or somebody beside" in met("man, dark gray shirt", "Lea")


def test_who_is_called_by_name_is_known_by_name():
    """@relation(R-BODY-8, scope=function)"""
    import adapter as A
    assert A.same_name("Lea, young woman, light hair, grey top", "Lea") and A.same_name("Ezekiel, figure far ahead", "Ezekie1")
    assert not A.same_name("Lea, young woman", "Ezekiel") and not A.same_name("man, dark clothes", "Darryl") and not A.same_name("Lea", "")


def test_a_named_save_is_never_cleaned_up(tmp_path, monkeypatch):
    """@relation(R-GAME-3, scope=function)"""
    import saves
    monkeypatch.setattr(saves, "ROOT", tmp_path)
    monkeypatch.setattr(saves, "SAVES", tmp_path)
    for name in ("quicksave", "runs/saves/20261230-ezekiel", "runs/saves/camp", *(f"runs/saves/20261231-00000{i}" for i in range(4))):
        (tmp_path / name).mkdir(parents=True)
    saves.keep_old_save(2)
    left = sorted(f.name for f in (tmp_path / "runs/saves").iterdir())
    assert len(left) == 4 and {"20261230-ezekiel", "camp", "20261231-000003"} <= set(left)


def test_the_bag_is_closed_also_when_the_first_keys_do_nothing(monkeypatch):
    """@relation(R-GAME-3, scope=function)"""
    import types

    import bag
    pressed = []
    monkeypatch.setattr(bag, "things_in", lambda f, x: [True] if len(pressed) < 3 else None)      # he drinks for two presses
    keys = types.SimpleNamespace(press=pressed.append)
    b = bag.Bag(lambda: None, keys, lambda s: iter(()), None, None)
    list(b._close())
    assert pressed == ["Tab"] * 3


def test_the_hero_is_nobody_beside_the_way():
    """@relation(R-SEE-4, scope=function)"""
    import adapter as A
    assert not A.worth_a_stop({}, "Marvin", 0.0) and A.worth_a_stop({}, "Rupert", 0.0)


def test_what_was_found_on_a_walk_stays_at_its_place():
    """@relation(R-BODY-6, scope=function)"""
    import math

    import adapter as A
    near = lambda a, b: all(abs(x - y) < 1e-9 for x, y in zip(a, b))
    assert near(A.on_the_walk((0.0, 3.0, 0.0), 1.0, 2.0), (1.0, 5.0))             # he looks straight on
    assert near(A.on_the_walk((2.0, 3.0, math.pi / 2), 1.0, 2.0), (4.0, 2.0))     # he has turned to the right


def test_a_death_is_told_whatever_the_action_says(monkeypatch):
    """@relation(R-BODY-7, R-SEE-7, scope=function)"""
    import itertools
    from concurrent.futures import ThreadPoolExecutor

    import adapter as A
    from backseat.ports import Result, Status
    from backseat.sight.trail import Trail
    hp = iter([0.49] * 3 + [0.3] * 2 + [0.0] * 50)
    now = {"hp": 0.49}
    monkeypatch.setattr(A, "health", lambda f: now["hp"])
    monkeypatch.setattr(A, "dead", lambda f: now["hp"] == 0)
    monkeypatch.setattr(A, "in_world", lambda f: True)
    monkeypatch.setattr(A, "name_over", lambda f, reader: "Young Molerat")

    def run(ends, clock):
        trail = Trail()
        eye = types.SimpleNamespace(feels=lambda now: now, screen=types.SimpleNamespace(frame=lambda: None), reader=True, pool=ThreadPoolExecutor(1), trail=trail)
        trail.sets_out("cave path")

        def steps():
            for _ in range(ends):
                now["hp"] = next(hp)
                yield
            trail.arrived("something new")
            return Result(Status.DONE, "then something new came into view: a building")
        go = A.or_death(steps(), eye, True, clock)
        try:
            while True:
                next(go)
        except StopIteration as end:
            return end.value, dict(trail.facts())
    ticks = itertools.count()
    r, told = run(12, lambda: next(ticks) * 0.3)
    assert r.status is Status.FAILED and "the hero is dead" in r.reason and "last blow was 30%" in r.reason and "Young Molerat" in r.reason
    assert told["trail.where he died"] == "here" and "he died there" in told["trail.ways_taken"][0]
    hp, now["hp"] = iter([0.49] * 50), 0.49
    r, told = run(5, lambda: next(ticks) * 0.3)
    assert r.status is Status.DONE and "trail.where he died" not in told


def test_none_is_no_name():
    """@relation(R-BODY-8, scope=function)"""
    import adapter as A
    assert [A.written(x) for x in ("none", " 'None.' ", "nothing", "", "Nonet", '"Ana"')] == ["", "", "", "", "Nonet", "Ana"]
