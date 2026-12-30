"""From each requirement to its tests and its code. Fails when something that is built has no code, or no test and no written manual check.

The links are the markers of StrictDoc, "@relation" with the IDs and a scope. StrictDoc makes the links on the pages from them.
In Python it reads them only in a docstring: of the file (scope=file) or of the function (scope=function). In shell and CSS: a comment
at the start of a line, scope=file. It ignores all others without a word, so this check looks for them.
python3 tests/trace.py               check
python3 tests/trace.py write         check, and write docs/requirements/TESTS.md

@relation(R-QUA-3, scope=file)
"""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "requirements"
MARK = r"@relation\((R-[A-Z]+-\d+(?:, R-[A-Z]+-\d+)*), scope=(\w+)\)"
SCOPES = {ast.Module: "file", ast.FunctionDef: "function"}
IDS = r"R-[A-Z]+-\d+(?:, (?:R-[A-Z]+-)?\d+)*"


def ids(text):
    for m in re.findall(IDS, text):
        for x in m.split(", "):
            group = x.rsplit("-", 1)[0] if "-" in x else group      # noqa: F821
            yield f"{group}-{x.rsplit('-', 1)[-1]}"


def requirements():
    out = {}
    for block in re.split(r"\n(?=\[\[?/?[A-Z_]+\]\]?\n)", (DOCS / "requirements.sdoc").read_text()):
        if block.startswith("[REQUIREMENT]"):
            f = dict(re.findall(r"^(UID|STATUS|RELEASE|TITLE): (.*)$", block, re.M))
            out[f["UID"]] = f | {"PARTLY": "\nPartly built" in block, "tests": [], "manual": [], "code": []}
    return out


def markers(path, text):
    """What StrictDoc sees in a file: the requirements, and the name of the test or function, "" for the whole file."""
    if path.suffix == ".py":
        for node in ast.walk(ast.parse(text)):
            if type(node) in SCOPES:
                for names, scope in re.findall(rf"^\s*{MARK}$", ast.get_docstring(node) or "", re.M):
                    if scope == SCOPES[type(node)]:
                        yield names.split(", "), getattr(node, "name", "")
    else:
        for names, scope in re.findall(rf"^(?:#|//|/\*) {MARK}(?: \*/)?$", text, re.M):
            if scope == "file":
                yield names.split(", "), ""


def files():
    """Each file with markers, what they say, and what is wrong with them."""
    for d in ("src/backseat", "games", "docs", "tests", "tools"):
        for f in sorted((ROOT / d).rglob("*")):
            if f.suffix in (".py", ".js", ".css", ".sh") and "__pycache__" not in f.parts:
                text, name = f.read_text(), str(f.relative_to(ROOT))
                found, written = list(markers(f, text)), len(re.findall(r"@relation\(R-", text))
                wrong = [f"{name}: StrictDoc ignores {written - len(found)} of the markers"] if written != len(found) else []
                if re.search(r"^(?:#|/\*) Requirements: R-|^def test_.*#.*R-[A-Z]+-\d", text, re.M):
                    wrong.append(f"{name} names a requirement in an ordinary comment, and not with @relation")
                if found or wrong:
                    yield name, found, wrong


def without_component():
    """Code that the architecture does not know. A component names its files, or a whole folder with "/" at the end."""
    places = " ".join(re.findall(r"PLACE: >>>\n(.*?)\n<<<", (DOCS / "architecture.sdoc").read_text(), re.S))
    named = {p.rstrip(".,") for p in places.split() if "/" in p}
    for d in ("src/backseat", "games"):
        for f in sorted((ROOT / d).rglob("*.py")):
            path = str(f.relative_to(ROOT))
            if f.name != "__init__.py" and path not in named and not any(p.endswith("/") and path.startswith(p) for p in named):
                yield path


def main(write):
    need, wrong = requirements(), []
    for file, found, mistakes in files():
        wrong += mistakes
        for tags, name in found:
            for r in tags:
                if r not in need:
                    wrong.append(f"{r} in {file} does not exist")
                elif Path(file).name.startswith("test_"):
                    need[r]["tests"].append(f"[{Path(file).name}](../../{file}) {name[5:].replace('_', ' ')}")
                else:
                    need[r]["code"].append(f"[{file.removeprefix('src/backseat/')}](../../{file})")
    for names, what, when, result in re.findall(rf"^\| ({IDS}) \| (.+?) \| (.+?) \| (.+?) \|$", (DOCS / "manual-checks.md").read_text(), re.M):
        for r in ids(names):
            if r in need:
                need[r]["manual"].append(f"{what} {when}: {result}")
            else:
                wrong.append(f"{r} in manual-checks.md does not exist")
    wishes = re.findall(r"^UID: (N-\d+)$", (DOCS / "requirements.sdoc").read_text(), re.M)
    placed = set(re.findall(r"N-\d+", (ROOT / "docs" / "concept.md").read_text()))
    wrong += [f"{n} has no place in docs/concept.md" for n in wishes if n not in placed]
    wrong += [f"{f} is in no component of architecture.sdoc" for f in without_component()]
    built = {r: f for r, f in need.items() if f["STATUS"] != "Draft"}
    wrong += [f"{r} ({f['TITLE']}) has no test and no manual check" for r, f in built.items() if not f["tests"] and not f["manual"]]
    wrong += [f"{r} ({f['TITLE']}) is named in no source file" for r, f in built.items() if not f["code"]]
    auto = sum(bool(f["tests"]) for f in built.values())
    partly = [r for r, f in need.items() if f["STATUS"] == "Draft" and f["PARTLY"]]
    line = f"{len(built)} requirements are built. {auto} have an automated test, {len(built) - auto} only a manual check. {len(partly)} are partly built. {len(need) - len(built) - len(partly)} are not built yet."
    rows = [f"| {r} | {f['TITLE']} | {'<br>'.join(f['code'])} | {'<br>'.join(f['tests']) or 'none'} | {'<br>'.join(f['manual'])} |" for r, f in built.items()]
    page = ("# From each requirement to its code and tests\n\nWritten by `tests/trace.py write`. Do not edit. The requirements are in [requirements.sdoc](requirements.sdoc), the manual checks in [manual-checks.md](manual-checks.md).\n\n"
            + line + "\n\n| Requirement | Title | Code | Automated tests | Manual checks |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n\nPartly built, the text of each requirement says what is missing: " + ", ".join(partly) + ".\n\nNot built yet: " + ", ".join(r for r in need if r not in built and r not in partly) + ".\n")
    if write:
        (DOCS / "TESTS.md").write_text(page)
    elif (DOCS / "TESTS.md").read_text() != page:
        wrong.append("TESTS.md is old: run python3 tests/trace.py write")
    print(line, *wrong, sep="\n")
    return bool(wrong)


sys.exit(main("write" in sys.argv[1:]))
