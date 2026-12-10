#!/usr/bin/env bash
# Builds <main>-sources.zip: every local file the main paper reads (per latexmk's .fls), plus .bib/.bst/.bbl.
# Whole-line comments are stripped from .tex/.sty files in the zip, except "% !TEX" magic comments (working tree untouched).
# Runs TeX inside the same image used by DanySK/compile-latex-action, so no local TeX install is needed.
set -euo pipefail
IMAGE="${LATEX_IMAGE:-danysk/compile-latex-action:2.3.1}"
MAIN=paper-2026-agentic-automl-main
ZIP="$MAIN-sources.zip"
docker run --rm --entrypoint bash -v "$PWD:$PWD" -w "$PWD" "$IMAGE" -c \
  "latexmk -pdf -recorder -interaction=nonstopmode -halt-on-error '$MAIN.tex'"
rm -f "$ZIP"
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
{
  sed -n 's/^INPUT //p' "$MAIN.fls" | sed "s|^$PWD/||; s|^\./||" | grep -v '^/' |
    grep -vE '\.(aux|out|spl|toc)$'
  echo bibliography.bib
  echo elsarticle-num.bst
} | sort -u > "$STAGE/files"
while read -r f; do mkdir -p "$STAGE/src/$(dirname "$f")" && cp "$f" "$STAGE/src/$f"; done < "$STAGE/files"
find "$STAGE/src" \( -name '*.tex' -o -name '*.sty' \) -exec perl -ni -e 'print if !/^\s*%/ || /^%\s*!TEX/i' {} +
(cd "$STAGE/src" && zip -X "$OLDPWD/$ZIP" -@ < "$STAGE/files")
test -s "$ZIP"
