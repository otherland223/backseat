from backseat.claude_mind import FORMAT, SCHEMA, form, parse
from backseat.memory import Diary
from backseat.notebook import NoteChange, Notebook
from backseat.ports import Event
from test_claude_mind import BASE
from test_core import engine_adapter, make


def written(book, *changes):
    """What a session does: only the diary tells the notebook what is in it."""
    out = []
    for c in changes:
        text, data = book.check(c)
        if data:
            out.append(Event("note", text, "ai", data))
            book.observe(out[-1])
    return out


def test_only_the_player_writes_and_it_can_change_and_delete():
    """@relation(R-MEM-9, scope=function)"""
    book = Notebook()
    book.observe(Event("dialogue", "Jorn: Bring the old man.", "screen"))
    assert book.recall("Jorn") == []                         # the program notes nothing
    events = written(book, NoteChange(0, "this story", "Jorn wants the old man"), NoteChange(0, "how to play", "Chests open with interact"),
                     NoteChange(1, "this story", "Ezekiel is the old man"), NoteChange(2, "how to play", ""))
    assert book.recall() == ["#1 [this story] Ezekiel is the old man"]
    assert events[2].data["before"] == "Jorn wants the old man"      # so that a study sees how a note drifts
    again, copy = Notebook(), Notebook()
    for e in events:
        again.observe(e)
    copy.restore(book.snapshot())
    assert again.recall() == copy.recall() == book.recall() and again.last == copy.last == 2


def test_the_space_is_limited_and_it_is_told():
    """@relation(R-MEM-9, scope=function)"""
    book = Notebook({"this story": 20})
    assert written(book, NoteChange(0, "this story", "x" * 15)) and not written(book, NoteChange(0, "this story", "y" * 6))
    assert "only 5 characters left" in book.check(NoteChange(0, "this story", "y" * 6))[0]
    assert written(book, NoteChange(1, "this story", "z" * 20))          # its own old text makes room
    assert "does not exist" in book.check(NoteChange(9, "this story", "a"))[0] and "no drawer" in book.check(NoteChange(0, "x", "a"))[0]


def test_a_grown_player_brings_no_story():
    """@relation(R-MEM-10, scope=function)"""
    old = Notebook()
    events = written(old, NoteChange(0, "this story", "Ezekiel stays"), NoteChange(0, "how to play", "Barrels cannot be opened"))
    assert [d["text"] for d in Notebook().grown_from(events)] == ["Barrels cannot be opened"]


def test_the_session_writes_what_the_player_wants_noted():
    """@relation(R-MEM-9, R-STUDY-12, scope=function)"""
    book = Notebook()
    _, s, said = make(engine_adapter, memory=book, hints=False)
    first, saw = s.mind.decide, []

    def decide(situation):
        saw.append(situation)
        from dataclasses import replace
        return replace(first(situation), notes=(NoteChange(0, "this story", f"turn {len(saw)}"),))
    s.mind.decide = decide
    s.turn(), s.turn()
    assert saw[0].memories == [] and saw[1].memories == ["#1 [this story] turn 1"] and saw[1].goals == []
    assert "in my notebook: new note [this story]: turn 1" in " ".join(said).lower()
    s.progress.since = 15
    assert s._hint() == ""                                    # the lab gives no hints
    s.hints = True
    assert "getting nowhere" in s._hint()
    assert isinstance(s.diary, Diary) and [e.text for e in s.diary.replay() if e.kind == "note"][-1].endswith("turn 2")


def test_with_a_notebook_there_is_no_second_list_of_goals():
    """@relation(R-MEM-9, scope=function)"""
    assert form(None) == (FORMAT, SCHEMA)
    text, schema = form(Notebook().room())
    assert "goals (optional)" not in text and "my_notes" in text and "goals" not in schema["properties"]
    assert schema["properties"]["notes"]["items"]["properties"]["drawer"]["enum"] == ["how to play", "this story"] and "goals" in SCHEMA["properties"]
    assert parse({**BASE, "notes": [{"id": 0, "drawer": "this story", "text": "a"}]}).notes == (NoteChange(0, "this story", "a"),)


def test_its_own_note_changes_do_not_fill_the_last_events():
    """@relation(R-SEE-6, scope=function)"""
    from backseat.memory import Diary
    from backseat.ports import Event
    d = Diary(":memory:")
    for i in range(4):
        d.add(Event("dialogue", f"line {i}", "screen"))
        d.add(Event("note", f"changed note 1: version {i}", "ai"))
    assert len([x for x in d.recent(4) if "/note]" in x]) == 2
    assert d.recent(4, ("note",)) == [f"[screen/dialogue] line {i}" for i in range(4)]
