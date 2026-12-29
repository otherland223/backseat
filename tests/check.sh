#!/bin/bash
# Requirements: R-QUA-3
# The quick checks, without a game: a few seconds. Usage: tests/check.sh
cd "$(dirname "$0")/.."; bad=0; log=$(mktemp); trap 'rm -f "$log"' EXIT
say() { if "${@:2}" > "$log" 2>&1; then echo "ok    $1"; else echo "WRONG $1"; cat "$log"; bad=1; fi; }
scripts() { for f in $(git ls-files '*.sh'); do bash -n "$f" || return 1; done; }
tracked() {      # what the workflows and the start page need is in the repository, and not ignored
  for f in docs/site/{build.sh,index.html,share.png} $(grep -oE '\["[ab][0-9]+"' docs/site/index.html | tr -d '["' | sed 's#.*#docs/site/run/&.webp#'); do git ls-files --error-unmatch "$f" > /dev/null || return 1; done
}
version() {      # the same number in the program, in its lock file and at the top of the list of changes
  v=$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml)
  grep -m1 '^## ' CHANGES.md | grep -q "^## $v, " || { echo "CHANGES.md does not start with $v"; return 1; }
  grep -A1 '^name = "backseat"' uv.lock | grep -q "\"$v\"" || { echo "uv.lock is old: run uv lock"; return 1; }
}
links() {        # every file that a page of the documentation points to exists
  r=0; for p in README.md SECURITY.md docs/*.md docs/requirements/*.md; do
    for l in $(grep -oE '\]\([^)#: ]+' "$p" | cut -c3- | sort -u) $(grep -oE 'src="[^":]+"' "$p" | cut -d'"' -f2 | sort -u); do case $l in ../../actions/*|../../releases|../../security/*|http*) ;; *) [ -e "$(dirname "$p")/$l" ] || { echo "$p: $l does not exist"; r=1; } ;; esac; done; done; return $r
}
table() {        # the table of tests is written by a program and not by hand
  cp docs/requirements/TESTS.md "$log.old"; python3 tests/trace.py write || return 1
  cmp docs/requirements/TESTS.md "$log.old"; r=$?; rm -f "$log.old"; [ $r = 0 ] || echo "TESTS.md was old and is new now: commit it"; return $r
}
pictures() {     # only the drawn village, and the one screenshot of Archolos that was allowed by hand
  [ "$(git ls-files | grep -vE '^docs/site/(share\.png|run/([ab][0-9]+|archolos)\.webp)$' | grep -iE '\.(png|jpe?g|webp|gif|svg|mp4|webm|wav|ogg|mp3)$' | tr '\n' ' ')" = "docs/img/archolos.webp docs/img/how-it-works.svg docs/img/memory.webp docs/img/slider.svg docs/img/watch.webp " ]
}
say "Python: names and syntax" uvx -q ruff@0.15.0 check .
say "shell scripts" scripts
say "version and list of changes" version
say "links in the documentation" links
say "start page is complete" tracked
say "requirements have code and tests" table
say "only pictures that were chosen" pictures
exit $bad
