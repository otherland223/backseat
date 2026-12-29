#!/bin/bash
# The web pages: the start page, and the requirements in the folder requirements. Usage: docs/site/build.sh FOLDER   (needs uv)
set -euo pipefail
cd "$(dirname "$0")/../.."; out=$(realpath -m "$1")
docs/requirements/render.sh "$out/requirements" > /dev/null
cp -r docs/site/{index.html,share.png,run} "$out/"
for l in $(grep -oE '(src|href)="[^"#]+"|content="https://[^"]+\.png"|\["[ab][0-9]+"' docs/site/index.html | sed -E 's/^\["(.*)"$/run\/\1.webp/; s/^[a-z]+="//; s/"$//; s#^https://[^/]+\.github\.io/backseat/##' | grep -v '^https:'); do      # every file that the page points to exists
  [ -e "$out/$l" ] || { echo "docs/site/index.html: $l does not exist"; exit 1; }
done
echo "$out/index.html"
