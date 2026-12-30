import tomllib

import pytest

from backseat.setup import Setup

KNOWN = {"player": {"model": str, "neutral": bool}, "encoder": {"names": ["description", "picture"]},
         "memory": {"store": ["none", "notebook"], "recent": int}, "gate": {"wait": (int, float, str)}}
BASE = """about = "for a test"
[player]
model = "small"
neutral = false
[encoder]
names = ["description"]
[memory]
store = "notebook"
recent = 12
[gate]
wait = "always"
"""


def setup(tmp_path, text=BASE):
    (tmp_path / "base.toml").write_text(text)
    return Setup(KNOWN, tmp_path)


def test_a_setup_names_every_value_and_no_other(tmp_path):
    """@relation(R-STUDY-14, scope=function)"""
    assert setup(tmp_path).load("base")["memory"] == {"store": "notebook", "recent": 12}
    with pytest.raises(ValueError, match="does not say memory.recent"):
        setup(tmp_path, BASE.replace("recent = 12\n", "")).load("base")
    with pytest.raises(ValueError, match="has the unknown memory.size"):
        setup(tmp_path, BASE.replace("recent = 12", "recent = 12\nsize = 3")).load("base")
    with pytest.raises(ValueError, match="memory.store is 'cards'. Possible: none, notebook"):
        setup(tmp_path, BASE.replace('"notebook"', '"cards"')).load("base")
    with pytest.raises(ValueError, match="memory.recent is True"):
        setup(tmp_path, BASE.replace("recent = 12", "recent = true")).load("base")
    with pytest.raises(ValueError, match="no setup 'evening'. There are: base"):
        setup(tmp_path).load("evening")


def test_a_run_tells_its_setup_and_what_was_changed(tmp_path):
    """@relation(R-STUDY-14, scope=function)"""
    s = setup(tmp_path)
    values = s.load("base")
    assert Setup.line(s.told("base", values)) == "Setup: base, unchanged"
    for wish in ("encoder.names=description,picture", "memory.recent=30", "player.neutral=true", "gate.wait=45.5"):
        s.change(values, wish)
    told = s.told("base", values)
    assert told["changed"] == {"player.neutral": True, "encoder.names": ["description", "picture"], "memory.recent": 30, "gate.wait": 45.5}
    assert told["values"]["player"]["model"] == "small"
    assert Setup.line(told) == "Setup: base, with player.neutral=True, encoder.names=description,picture, memory.recent=30, gate.wait=45.5"
    for wish in ("memory.store=cards", "encoder.names=smell", "memory.size=3", "recent=3"):
        with pytest.raises(ValueError):
            s.change(values, wish)


def test_the_setups_of_the_repository_name_the_same_values():
    """@relation(R-STUDY-14, scope=function)"""
    import pathlib
    files = sorted((pathlib.Path(__file__).parents[1] / "setups").glob("*.toml"))
    keys = [{f"{p}.{k}" for p, part in tomllib.loads(f.read_text()).items() if p != "about" for k in part} for f in files]
    assert len(files) >= 2 and all(k == keys[0] for k in keys)
