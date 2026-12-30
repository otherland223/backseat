from backseat.claude_mind import parse
from backseat.ports import Command

BASE = {"thought": "t", "category": "combat", "options": [{"verb": "hunt", "args": {"target": "wolf"}}],
        "choice": 7, "why": "w", "reversible": "unknown", "unsure": False}


def test_parse_repairs_a_bad_choice_and_keeps_unknown():
    """@relation(R-MIND-2, scope=function)"""
    d = parse(BASE)
    assert d.choice == 0 and d.reversible is None and d.new_skill is None
    assert d.options == (Command("hunt", {"target": "wolf"}),)


def test_parse_reads_a_skill():
    """@relation(R-MIND-2, R-SKILL-1, scope=function)"""
    skill = {"name": "arm", "about": "", "steps": [{"verb": "draw_weapon", "args": {}}],
             "success": [{"key": "hero.hp", "op": "exists"}]}
    assert parse({**BASE, "new_skill": skill}).new_skill.steps == (Command("draw_weapon"),)
