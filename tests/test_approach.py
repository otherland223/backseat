from backseat.ports import Result, Status
from backseat.sight.approach import Spot, approach, pick, selected, sure

DONE = Result(Status.DONE, "there")


def play(spots, walks=(), acts=(), **kw):
    log, spots, walks, acts = [], [Spot(True, 1), *spots], list(walks), list(acts)

    def find():
        log.append("look"); yield
        return spots.pop(0)

    def walk(x, y, passing):
        assert passing == (x == 4)                  # only the doorway below is on the way
        log.append(("walk", x)); yield
        return walks.pop(0) if walks else DONE

    def act(spot):
        log.append(("act", spot.label)); yield
        return acts.pop(0) if acts else DONE

    def search():
        log.append("search"); yield
    run = approach(find, walk, None if kw.get("only_walk") else act, search, 4, kw.get("patience", 4))
    while True:
        try:
            next(run)
        except StopIteration as end:
            return end.value, log


def test_acts_only_when_the_right_one_is_selected():
    """@relation(R-BODY-8, scope=function)"""
    r, log = play([Spot(True, 2, label="Bench"), Spot(True, 3, label="Flora", on_target=True)])
    assert r is DONE and log == ["look", ("walk", 1), "look", ("walk", 2), "look", ("act", "Flora")]


def test_looks_for_a_target_out_of_view_and_goes_on_after_being_stuck():
    """@relation(R-BODY-8, scope=function)"""
    stuck = Result(Status.FAILED, "stuck")
    r, log = play([Spot(False), Spot(True, 5, on_target=True, label="F")], walks=[stuck])
    assert r is DONE and "search" in log


def test_gives_up_with_a_useful_reason():
    """@relation(R-BODY-8, scope=function)"""
    r, log = play([Spot(True, 2, label="Bench")] * 3)
    assert r.status is Status.FAILED and "Bench" in r.reason and not any(x[0] == "act" for x in log)
    r, _ = play([Spot(True, 2, label="Chest", on_target=True, message="Locked")] * 3, acts=[None] * 3)
    assert "Locked" in r.reason


def test_a_long_way_needs_several_looks():
    """@relation(R-BODY-8, scope=function)"""
    part = Result(Status.DONE, "walked a part of the way, look again")
    r, log = play([Spot(True, 2)], walks=[part, DONE], only_walk=True)
    assert r is DONE and log == ["look", ("walk", 1), "look", ("walk", 2)]


def test_a_conversation_on_the_way_ends_the_walk():
    """@relation(R-BODY-8, scope=function)"""
    r, log = play([], walks=[Result(Status.INTERRUPTED, "somebody spoke")])
    assert r.status is Status.INTERRUPTED and len(log) == 2


def test_goes_through_the_doorway_first():
    """@relation(R-BODY-8, scope=function)"""
    r, log = play([Spot(True, 9, first=(4, 0)), Spot(True, 9)], walks=[Result(Status.FAILED, "stuck"), DONE, DONE], only_walk=True)
    assert r is DONE and [x[1] for x in log if x[0] == "walk"] == [1, 4, 9]


def test_the_place_decides_between_similar_ones():
    """@relation(R-BODY-8, scope=function)"""
    near, far = (0.2, 0.3), (-1.4, 0.3)
    assert pick([(far, 9), (near, 6)], expected=(0.1, 0.35)) == 1
    assert pick([(far, 9), (near, 6)], expected=None) == 0          # without a place, the looks
    assert pick([(near, 1)], expected=near) is None                 # something quite different
    assert pick([(far, 9)], expected=near) == 0                     # it walked away


def test_gives_up_sooner_on_decoration():
    """@relation(R-BODY-8, scope=function)"""
    r, log = play([Spot(True, 2, label="Door")] * 3, patience=2)
    assert "selects Door and not the target" in r.reason and log.count("look") == 2
    part = Result(Status.DONE, "walked a part of the way, look again")
    r, log = play([Spot(True, 2), Spot(True, 3, label="Chest", on_target=True)], walks=[part, part], patience=2)
    assert r is DONE                                # a long way is not standing there


def test_remembers_the_looks_only_of_the_certain_one():
    """@relation(R-BODY-8, scope=function)"""
    here = (0.5, 1.0)
    assert sure([((0.6, 1.1), 8), ((-1.5, 2.0), 3)], 0, here)
    assert not sure([((0.6, 1.1), 8), ((0.3, 1.2), 1)], 0, here)    # somebody else stands beside it
    assert not sure([((0.6, 1.1), 5)], 0, here)                     # does not look like it
    assert not sure([((1.6, 1.1), 9)], 0, here)                     # at another place
    assert not sure([((0.6, 1.1), 9)], 0, None)


def test_the_one_straight_ahead_is_selected_though_the_hero_hides_it():
    """@relation(R-BODY-8, scope=function)"""
    ahead, beside = (0.05, 0.6), (0.9, 0.5)
    assert selected(ahead, beside, 5, False)              # another one is seen better, but the target is hidden
    assert selected(ahead, None, 0, False)
    assert not selected(beside, beside, 9, False)         # clearly seen at the side: first turn to it
    assert not selected(beside, None, 0, False)
    assert selected(None, beside, 9, True) and not selected(None, beside, 9, False)
    assert not selected(ahead, (0.45, 0.6), 9, False)     # calculated a little wrong: it stands beside the middle


def test_it_tells_when_the_right_one_was_selected_and_did_not_react():
    """@relation(R-BODY-8, scope=function)"""
    spots = [Spot(True, 1, label="Darryl", on_target=True)] + [Spot(True, 2)] * 3
    steps = iter(spots)

    def find():
        yield
        return next(steps)

    def walk(x, y, passing):
        yield
        return Result(Status.DONE)

    def act(spot):
        yield
        return None
    run = approach(find, walk, act, tries=4, patience=3)
    try:
        while True:
            next(run)
    except StopIteration as end:
        r = end.value
    assert r.status is Status.FAILED and "had selected Darryl, and nothing happened" in r.reason


def test_who_walks_on_was_not_reached_and_the_reason_says_so():
    """@relation(R-BODY-8, scope=function)"""
    r, _ = play([Spot(True, 2, away=True)] * 3, patience=2)
    assert r.status is Status.FAILED and "moved on" in r.reason and "stood at it" not in r.reason
