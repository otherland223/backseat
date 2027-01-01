from backseat.claude_mind import FORMAT, SCHEMA, form, parse
from backseat.memory import Diary
from backseat.notebook import METHODS, Cards, Logbook, NoteChange, Notebook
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
    text, schema = form(Notebook().room(), Notebook().describe(), METHODS["own"])
    assert "What you note, and how, is up to you." in text and "wishes of the human" in text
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


def write(book, *changes):
    """As the session does it: what was possible is recorded and then observed."""
    said = []
    for c in changes:
        words, data = book.check(c)
        said.append(words)
        if data:
            book.observe(Event("note", words, "ai", data))
    return said


def test_a_store_describes_itself_and_gives_no_advice():
    """@relation(R-MEM-11, scope=function)"""
    for store in (Notebook(), Cards(), Logbook()):
        text = store.describe()
        assert "my_notes" in text and '"how to play"' in text and "limited" in text
        assert not any(advice in text for advice in METHODS.values())
    assert "200 characters" not in Notebook().describe() and "200 characters" in Cards().describe()
    assert "never rewrite" in Logbook().describe() and "replaces it" not in Logbook().describe()
    assert form(Cards().room(), Cards().describe(), "")[0].count("up to you") == 0      # without a method there is no advice at all


def test_cards_are_small_and_show_their_age():
    """@relation(R-MEM-11, scope=function)"""
    cards = Cards()
    said = write(cards, NoteChange(0, "this story", "Jorn goes east to Silbach."), NoteChange(0, "this story", "x" * 201))
    assert "at most 200 characters" in said[1] and len(cards.notes) == 1
    for _ in range(3):
        cards.observe(Event("decision", "turn {}", "ai"))
    write(cards, NoteChange(0, "how to play", "Food heals."))
    assert cards.recall() == ["#2 [how to play] (written 0 turns ago) Food heals.", "#1 [this story] (written 3 turns ago) Jorn goes east to Silbach."]
    write(cards, NoteChange(1, "this story", "Jorn went east. I chose the cave."))
    assert "(written 0 turns ago) Jorn went east" in cards.recall()[1]
    again = Cards()
    again.restore(cards.snapshot())
    assert again.recall() == cards.recall() and Notebook().recall() == []


def test_a_logbook_is_only_added_to():
    """@relation(R-MEM-11, scope=function)"""
    log = Logbook()
    write(log, NoteChange(0, "this story", "Ezekiel stays."), NoteChange(0, "how to play", "Food heals."))
    said = write(log, NoteChange(1, "this story", "Ezekiel comes along."))
    assert "cannot be rewritten" in said[0] and log.notes[1][1] == "Ezekiel stays."
    write(log, NoteChange(1, "this story", ""), NoteChange(0, "this story", "Ezekiel comes along."))
    assert [line.split(") ")[1] for line in log.recall()] == ["Food heals.", "Ezekiel comes along."]      # in the order of time


def test_the_player_rewrites_its_method_only_when_it_may():
    """@relation(R-MEM-12, scope=function)"""
    from dataclasses import replace

    from backseat.session import METHOD_SPACE
    book = Notebook()
    fixed, schema = form(book.room(), book.describe(), "Names first.")
    assert "method" not in schema["properties"] and "belongs to you" not in fixed
    text, schema = form(book.room(), book.describe(), "Names first.", True)
    assert "how you take notes now: Names first." in text and "method" in schema["properties"]
    assert parse({**BASE, "method": " Places first. "}).method == "Places first."
    for may in (False, True):
        _, s, _ = make(engine_adapter, memory=Notebook(), method="Names first.", own_method=may)
        first, saw = s.mind.decide, []

        def decide(situation, first=first, saw=saw):
            saw.append(situation)
            return replace(first(situation), method="Places first." if len(saw) == 1 else "x" * (METHOD_SPACE + 1))
        s.mind.decide = decide
        s.turn(), s.turn()
        assert [x.may_change_method for x in saw] == [may, may]
        assert [x.method for x in saw] == ["Names first.", "Places first." if may else "Names first."]
        told = [e.data for e in s.diary.replay() if e.kind == "method"]
        assert told == ([{"text": "Places first.", "before": "Names first."}] if may else [])   # too long: not taken
