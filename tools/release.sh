#!/bin/bash
# @relation(R-QUA-3, scope=file)
# Check, commit, push, and for a new version the tag that makes the release on GitHub.
# tools/release.sh "R-MEM-8: what is new, in one line"      first the requirements that it is about, or "Docs:" when it is about none.
# Before: for a new version the number in pyproject.toml, "uv lock", and its text at the top of CHANGES.md. Add --version to make the release.
set -euo pipefail
cd "$(dirname "$0")/.."; tag=v$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml); words=.git/info/private-words      # one pattern a line: what must never be in the repository
[ -n "${1:-}" ] || { sed -n 3,5p "$0"; exit 1; }
ids=${1%%:*}      # what stands before the first colon
if [ "$ids" != Docs ]; then
  [[ "$1" =~ ^R-[A-Z]+-[0-9]+(,\ R-[A-Z]+-[0-9]+)*:\ . ]] || { echo "the text must begin with requirements, for example \"R-MEM-8: ...\", or with \"Docs: \""; exit 1; }
  for r in ${ids//,/}; do grep -qx "UID: $r" docs/requirements/requirements.sdoc || { echo "$r is not in the requirements"; exit 1; }; done
fi
[ "$(git branch --show-current)" = main ] || { echo "not on main"; exit 1; }
if git ls-remote --exit-code -q origin main > /dev/null; then git fetch -q origin main --tags; git merge-base --is-ancestor origin/main HEAD || { echo "GitHub has newer changes: git pull first"; exit 1; }; fi
[ -s "$words" ] || { echo "$words is missing: one pattern a line"; exit 1; }
git add -A
all=$(paste -sd'|' "$words")
# the address of the repository and of its pages may have the name of the account
if git grep --cached -nIiE "$all" | sed -E 's#(github\.com|github/v/release)/[a-z0-9]+/backseat##g; s#https://[a-z0-9]+\.github\.io/backseat/##g' | grep -iE "$all"; then echo "PRIVATE WORDS, nothing was sent"; exit 1; fi
if { echo "$1"; git diff --cached --name-only; git log --format=%B%an%ae%cn%ce -p origin/main..HEAD 2>/dev/null; } | sed -E 's#(github\.com|github/v/release)/[a-z0-9]+/backseat##g; s#https://[a-z0-9]+\.github\.io/backseat/##g; s#[0-9]+\+[a-z0-9]+@users\.noreply\.github\.com##g' | grep -niE "$all"; then echo "PRIVATE WORDS in the text, a file name or a commit that was not sent yet"; exit 1; fi
pages=$(mktemp -d); trap 'rm -rf "$pages"' EXIT
docs/requirements/render.sh "$pages" > "$pages.log" 2>&1 & building=$!      # GitHub builds them too, and a mistake would stop the release
uv run -q pytest -q & testing=$!      # at the same time, all three must pass
tests/check.sh
wait $testing
wait $building || { cat "$pages.log"; rm -f "$pages.log"; echo "the requirements pages cannot be built"; exit 1; }
rm -f "$pages.log"
git add -A; git diff --cached --quiet || git commit -qm "$1"
git push -q -u origin main
if [ "${2:-}" = --version ]; then git tag -a "$tag" -m "$1"; git push -q origin "$tag"; echo "$tag: GitHub tests it and makes the release"; fi
git log -1 --format='%h %an %s'; git status -sb | head -3
