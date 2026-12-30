"""The examples in the documentation run, so they cannot get old."""
import io
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).parents[1]


def test_the_examples_of_the_guide_run():
    """@relation(R-GAME-1, R-MEM-2, R-MIND-2, scope=function)"""
    blocks = re.findall(r"```python\n(.*?)```", (ROOT / "docs" / "extend.md").read_text(), re.S)
    assert len(blocks) == 4
    names = {}
    for code in blocks:
        exec(compile(code, "extend.md", "exec"), names)
    seen = names["world"].for_mind().as_dict()
    assert seen == {"door.open": True}                   # and nothing about the treasure

    from backseat.ports import Event
    memory = names["LastPeople"]()
    memory.observe(Event("dialogue", "Farmer: hello"))
    copy = names["LastPeople"]()
    copy.restore(memory.snapshot())
    assert copy.recall("the farmer is here") == ["Farmer said: hello"] and copy.show()[0]["items"][0]["note"] == "Farmer"


def test_the_demo_can_be_won_without_a_model(monkeypatch, tmp_path):
    """@relation(R-GAME-1, scope=function)"""
    pytest.importorskip("cv2")
    monkeypatch.syspath_prepend(str(ROOT / "examples"))
    import village
    monkeypatch.setattr(village, "ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["village.py", "--mind", "rules", "--turns", "60"])
    monkeypatch.setattr("sys.stdin", io.StringIO())      # nobody types
    end = village.main()
    assert end["paid"] and end["kills"] == 5
    from backseat.watch.server import trials
    assert trials(tmp_path / "runs") == [] and len(trials(tmp_path / "runs/demo")) == 1      # never beside the picture of another game
