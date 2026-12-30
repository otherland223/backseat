import pytest

from backseat import record

ALL = dict(program="abc", model="m", settings={"preset": "watch"}, memory="none", skills=[], save_game="test", helped=False)


def test_only_complete_runs_without_help_are_used(tmp_path):
    """@relation(R-STUDY-6, scope=function)"""
    with pytest.raises(ValueError, match="save_game"):
        record.write(tmp_path, **{k: v for k, v in ALL.items() if k != "save_game"})
    with pytest.raises(ValueError, match="program"):
        record.for_study(tmp_path)                       # an old run without a record
    record.write(tmp_path, **ALL)
    assert record.for_study(tmp_path)["skills"] == []
    record.add(tmp_path, helped=True)
    with pytest.raises(ValueError, match="helped"):
        record.for_study(tmp_path)


def test_a_start_that_nobody_knows_is_refused(tmp_path):
    """@relation(R-STUDY-6, scope=function)"""
    for k in ("save_game", "helped"):
        record.write(tmp_path, **ALL | {k: "unknown" if k == "save_game" else None})
        with pytest.raises(ValueError, match=k):
            record.for_study(tmp_path)


def test_a_story_in_parts_keeps_every_record_and_is_no_study(tmp_path):
    """@relation(R-STUDY-6, scope=function)"""
    record.write(tmp_path, **ALL)
    record.go_on(tmp_path, **ALL | {"program": "new"})
    record.go_on(tmp_path, **ALL | {"program": "newer"})
    r = record.json.loads((tmp_path / "run.json").read_text())
    assert [x["program"] for x in r["parts"]] == ["abc", "new"] and r["program"] == "newer"
    with pytest.raises(ValueError, match="parts"):
        record.for_study(tmp_path)


def test_the_version_changes_with_the_code(tmp_path):
    """@relation(R-STUDY-6, scope=function)"""
    (tmp_path / "a.py").write_text("1")
    one = record.program_version(tmp_path)
    assert one == record.program_version(tmp_path)
    (tmp_path / "a.py").write_text("2")
    assert one != record.program_version(tmp_path)


def test_the_cost_of_all_parts_is_counted_and_a_missing_part_is_said(tmp_path):
    """@relation(R-QUA-2, scope=function)"""
    from backseat.record import cost, spent
    assert cost(tmp_path) == (0.0, False)
    entries = dict.fromkeys(record.NEEDED, "x")
    record.write(tmp_path, **entries)
    record.add(tmp_path, usd=spent([{"cost": 0.01}, {"cost": 0.02}]))
    assert cost(tmp_path) == (0.03, True)
    record.go_on(tmp_path, **entries)
    assert cost(tmp_path) == (0.03, False)
    record.add(tmp_path, usd=0.04)
    assert cost(tmp_path) == (0.07, True)
