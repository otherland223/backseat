from backseat.claude_mind import parse
from backseat.ports import Command

BASE = {"thought": "t", "category": "combat", "options": [{"verb": "hunt", "args": {"target": "wolf"}}],
        "take": {"verb": "hunt", "args": {"target": "wolf"}}, "why": "w", "reversible": "unknown", "unsure": False}


def test_the_hero_does_what_the_player_named():
    """@relation(R-MIND-2, scope=function)"""
    two = [{"verb": "follow", "args": {"target": "way, cave passage ahead"}}, {"verb": "fight", "args": {"target": "Skeleton arm"}}]
    took = lambda verb, **args: (lambda d: d.options[d.choice])(parse({**BASE, "options": two, "take": {"verb": verb, "args": args}}))
    assert took("fight", target="Skeleton arm") == Command("fight", {"target": "Skeleton arm"})
    assert took("follow", target="cave passage ahead") == Command("follow", {"target": "way, cave passage ahead"})
    assert took("read_quests") == Command("read_quests", {})            # not listed: what it takes counts
    assert took("fight", target="wolf") == Command("fight", {"target": "wolf"})


def test_parse_keeps_unknown():
    """@relation(R-MIND-2, scope=function)"""
    d = parse(BASE)
    assert d.choice == 0 and d.reversible is None and d.new_skill is None
    assert d.options == (Command("hunt", {"target": "wolf"}),)


def test_parse_reads_a_skill():
    """@relation(R-MIND-2, R-SKILL-1, scope=function)"""
    skill = {"name": "arm", "about": "", "steps": [{"verb": "draw_weapon", "args": {}}],
             "success": [{"key": "hero.hp", "op": "exists"}]}
    assert parse({**BASE, "new_skill": skill}).new_skill.steps == (Command("draw_weapon"),)


def test_the_mind_gets_each_picture_that_an_encoder_gives():
    """@relation(R-STUDY-8, scope=function)"""
    from backseat.claude_mind import content
    from backseat.ports import Fact, Observation
    from backseat.world import World

    class Words:
        name = "words"
        def read(self): return [Fact("place.looks_like", "a beach", "screen")]
        def events(self): return []

    class More(Words):
        def shown(self): return [Observation("description", (("place.looks_like", "a beach"),)), Observation("picture", picture=b"jpeg"),
                                 Observation("jepa", numbers=(0.5, 0.25))]
    assert World([Words()]).shown() == [] and [o.by for o in World([Words(), More()]).shown()] == ["picture", "jepa"]
    assert content({"seen": {}}, []) == '{\n "seen": {}\n}'
    one, two, text = content({"seen": {}}, [b"jpeg", b"map"])
    assert one["source"]["data"] == "anBlZw==" and two["type"] == "image" and text["text"] == '{\n "seen": {}\n}'


def test_encoders_are_built_by_name_and_work_side_by_side():
    """@relation(R-STUDY-8, scope=function)"""
    import numpy as np
    import pytest

    from backseat.ports import Observation
    from backseat.sight.camera import Camera
    from backseat.sight.encoders import ENCODERS, build

    class Eyes:
        def ask(self, frame, question, schema):
            return {"scene": "a beach at night", "things": [
                {"name": "man, dark coat", "kind": "person", "floor_x": 700, "floor_y": 500, "sure": True},
                {"name": "a bird in the sky", "kind": "animal", "floor_x": 300, "floor_y": 40, "sure": False}]}
    camera = next(v for v in vars(__import__("test_sight")).values() if isinstance(v, Camera))
    words, picture = build(["description", "picture", "description"], eyes=Eyes(), camera=camera)
    frame = np.zeros((720, 1280, 3), np.uint8)
    seen = words.encode(frame)
    assert dict(seen.facts)["place.looks_like"] == "a beach at night" and list(seen.targets) == ["man, dark coat"]
    assert dict(seen.facts)["thing.man, dark coat"]["kind"] == "person" and not seen.picture
    assert picture.encode(frame).picture[:2] == b"\xff\xd8" and not picture.encode(frame).facts
    with pytest.raises(ValueError, match="no encoder is called smell"):
        build(["smell"])

    class Smell:                                          # a new encoder: one class and one line
        name, names_targets, needs_floor = "smell", False, False
        def __init__(self, **parts): pass
        def encode(self, moment): return Observation(self.name, numbers=(1.0,))
    ENCODERS["smell"] = Smell
    try:
        assert build(["smell"])[0].encode(frame).numbers == (1.0,)
    finally:
        del ENCODERS["smell"]


def test_the_recording_keeps_what_the_mind_got(tmp_path):
    """@relation(R-STUDY-1, scope=function)"""
    import json

    from backseat import record
    from backseat.session import Situation
    s = Situation({"hero.health_percent": 41}, [], ["[screen/dialogue] Jorn: Go east."], [], ["go_to"], [Command("turn", {"direction": "left"})],
                  {}, [], "primer", pictures=[b"jpeg", b"map"], numbers={"jepa": (0.5,)})
    record.seen(tmp_path, s)
    record.seen(tmp_path, Situation({}, [], [], [], [], [], {}, [], ""))
    first, second = map(json.loads, (tmp_path / "seen.jsonl").read_text().splitlines())
    assert first["pictures"] == ["seen-0000-0.jpg", "seen-0000-1.jpg"] and (tmp_path / "seen-0000-1.jpg").read_bytes() == b"map"
    assert first["possible_now"][0]["verb"] == "turn" and first["numbers"] == {"jepa": [0.5]}
    assert second["pictures"] == []
